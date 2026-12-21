"""A streaming dependency response must not exhaust installer scratch space."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
import unittest


ROOT = Path(__file__).resolve().parent.parent
LIMIT = 8 * 1024 * 1024


class OversizedResponse(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        # Deliberately omit Content-Length: old curl cannot preflight this size.
        self.end_headers()
        chunk = b"x" * 65536
        try:
            for _ in range(512):
                self.wfile.write(chunk)
                self.wfile.flush()
                time.sleep(0.0002)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *_args):
        pass


class ArchiveResponse(BaseHTTPRequestHandler):
    payload = b""

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.payload)))
        self.end_headers()
        self.wfile.write(self.payload)

    def log_message(self, *_args):
        pass


class DependencyDownloadTests(unittest.TestCase):
    def _patched_installer(self, base, url, sha256):
        text = (ROOT / "install.sh").read_text()
        text, url_hits = re.subn(r"readonly BLESH_URL='[^']*'",
                                 f"readonly BLESH_URL='{url}'", text)
        text, sha_hits = re.subn(r"readonly BLESH_SHA256='[0-9a-f]*'",
                                 f"readonly BLESH_SHA256='{sha256}'", text)
        self.assertEqual((url_hits, sha_hits), (1, 1))
        patched = base / "install.sh"
        patched.write_text(text)
        return patched

    def test_verified_archive_is_installed_without_executing_it(self):
        with tempfile.TemporaryDirectory(prefix="chroma extract ") as directory:
            base = Path(directory)
            home = base / "home"
            home.mkdir()
            sentinel = base / "SENTINEL"
            staged = base / "payload" / "blesh"
            (staged / "lib").mkdir(parents=True)
            (staged / "ble.sh").write_text(
                "#!/usr/bin/env bash\n"
                f"touch {sentinel}\n"          # only runs if the download is executed
                "# a pinned nightly stand-in\n"
            )
            (staged / "lib" / "init.sh").write_text("# ble.sh library\n")
            archive = base / "blessh.tar.xz"
            with tarfile.open(archive, "w:xz") as tar:
                tar.add(staged, arcname="blesh")

            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            server = ThreadingHTTPServer(("127.0.0.1", 0), ArchiveResponse)
            ArchiveResponse.payload = archive.read_bytes()
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/blessh.tar.xz"
                installer = self._patched_installer(base, url, digest)
                # A previous build must survive until the replacement is activated.
                data_home = base / "data"
                (data_home / "blesh").mkdir(parents=True)
                (data_home / "blesh" / "old-marker").write_text("old\n")
                bashrc = home / ".bashrc"
                bashrc.write_text("# existing shell\n")
                env = dict(os.environ, HOME=str(home),
                           XDG_DATA_HOME=str(data_home),
                           XDG_CONFIG_HOME=str(base / "config"),
                           NO_PROXY="127.0.0.1")
                for name in ("CHROMA_INSTALL_BLESH", "BASH_ENV", "ENV"):
                    env.pop(name, None)
                result = subprocess.run(["bash", str(installer), "--source", str(ROOT)],
                                        env=env, capture_output=True, text=True, timeout=30)
            finally:
                server.shutdown()
                thread.join(timeout=2)
                server.server_close()

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(sentinel.exists(),
                             "the downloaded ble.sh script was executed")
            self.assertTrue((data_home / "blesh" / "ble.sh").is_file())
            self.assertTrue((data_home / "blesh" / "lib" / "init.sh").is_file())
            self.assertFalse((data_home / "blesh" / "old-marker").exists())
            self.assertEqual(list(data_home.glob(".blesh-backup.*")), [])
            self.assertTrue((data_home / "omarchy-chroma" / "chromarchy.bash").is_file())

    def test_checksum_mismatch_leaves_no_ble_build(self):
        with tempfile.TemporaryDirectory(prefix="chroma mismatch ") as directory:
            base = Path(directory)
            home = base / "home"
            home.mkdir()
            archive = base / "blessh.tar.xz"
            staged = base / "payload" / "blesh"
            staged.mkdir(parents=True)
            (staged / "ble.sh").write_text("# ble.sh\n")
            with tarfile.open(archive, "w:xz") as tar:
                tar.add(staged, arcname="blesh")
            server = ThreadingHTTPServer(("127.0.0.1", 0), ArchiveResponse)
            ArchiveResponse.payload = archive.read_bytes()
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/blessh.tar.xz"
                installer = self._patched_installer(base, url, "0" * 64)
                data_home = base / "data"
                (home / ".bashrc").write_text("# existing shell\n")
                env = dict(os.environ, HOME=str(home),
                           XDG_DATA_HOME=str(data_home),
                           XDG_CONFIG_HOME=str(base / "config"),
                           NO_PROXY="127.0.0.1")
                env.pop("CHROMA_INSTALL_BLESH", None)
                result = subprocess.run(["bash", str(installer), "--source", str(ROOT)],
                                        env=env, capture_output=True, text=True, timeout=30)
            finally:
                server.shutdown()
                thread.join(timeout=2)
                server.server_close()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("checksum verification failed", result.stderr)
            self.assertFalse((data_home / "blesh").exists())

    def test_unbounded_response_is_stopped_before_checksum_or_activation(self):
        for ignore_curl_limit in (False, True):
            with self.subTest(older_curl=ignore_curl_limit):
                with tempfile.TemporaryDirectory(prefix="chroma download ") as directory:
                    base = Path(directory)
                    home = base / "home"
                    scratch = base / "tmp"
                    shim_dir = base / "bin"
                    home.mkdir()
                    scratch.mkdir()
                    shim_dir.mkdir()
                    bashrc = home / ".bashrc"
                    bashrc.write_text("# keep my original shell\n")

                    curl_shim = shim_dir / "curl"
                    curl_shim.write_text(
                        '#!/usr/bin/env python3\n'
                        'import os, sys\n'
                        'argv = sys.argv[1:]\n'
                        'url = next(i for i, arg in enumerate(argv) if arg.startswith('
                        '"https://github.com/akinomyoga/ble.sh/releases/download/"))\n'
                        'argv[url] = os.environ["CHROMA_TEST_URL"]\n'
                        'if os.environ.get("CHROMA_TEST_OLD_CURL") == "1":\n'
                        '    option = argv.index("--max-filesize")\n'
                        '    del argv[option:option + 2]\n'
                        'os.execv(os.environ["CHROMA_REAL_CURL"], '
                        '[os.environ["CHROMA_REAL_CURL"], *argv])\n'
                    )
                    curl_shim.chmod(0o755)
                    server = ThreadingHTTPServer(("127.0.0.1", 0), OversizedResponse)
                    thread = threading.Thread(target=server.serve_forever, daemon=True)
                    thread.start()
                    try:
                        env = dict(os.environ, HOME=str(home),
                                   XDG_DATA_HOME=str(base / "data"),
                                   XDG_CONFIG_HOME=str(base / "config"),
                                   TMPDIR=str(scratch),
                                   PATH=str(shim_dir) + os.pathsep + os.environ["PATH"],
                                   CHROMA_REAL_CURL=shutil.which("curl"),
                                   CHROMA_TEST_URL=f"http://127.0.0.1:{server.server_port}/large",
                                   CHROMA_TEST_OLD_CURL="1" if ignore_curl_limit else "0",
                                   NO_PROXY="127.0.0.1")
                        env.pop("CHROMA_INSTALL_BLESH", None)
                        env.pop("BASH_ENV", None)
                        env.pop("ENV", None)
                        result = subprocess.run(
                            ["bash", str(ROOT / "install.sh"), "--source", str(ROOT)],
                            env=env, capture_output=True, text=True, timeout=15)
                    finally:
                        server.shutdown()
                        thread.join(timeout=2)
                        server.server_close()

                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertIn("8 MiB limit", result.stderr)
                    self.assertNotIn("checksum verification failed", result.stderr)
                    self.assertEqual(bashrc.read_text(), "# keep my original shell\n")
                    self.assertFalse((base / "data/omarchy-chroma").exists())
                    self.assertEqual(list(scratch.iterdir()), [])
                    self.assertEqual(list((base / "data").iterdir()), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
