"""Offline bridge/lifecycle tests. All writes use disposable XDG fixtures."""
import fcntl
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch, MagicMock

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "scripts/chroma-control"
loader = importlib.machinery.SourceFileLoader("chroma_control", str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
bridge = importlib.util.module_from_spec(spec)
loader.exec_module(bridge)


class PluginTests(unittest.TestCase):
    def setUp(self):
        self.fixture = tempfile.TemporaryDirectory(prefix="chroma-test spaces '")
        self.addCleanup(self.fixture.cleanup)
        self.base = Path(self.fixture.name)
        self.env = os.environ.copy()
        self.env.update({"XDG_DATA_HOME": str(self.base / "data"),
                         "XDG_CONFIG_HOME": str(self.base / "config"),
                         "XDG_STATE_HOME": str(self.base / "state"),
                         "XDG_CACHE_HOME": str(self.base / "cache"),
                         "CHROMA_BASHRC": str(self.base / "bashrc"),
                         "CHROMA_INSTALL_BLESH": "0",
                         "CHROMA_THEME_FILE": str(ROOT / "tests/fixtures/vantablack/colors.toml")})
        self.bashrc = self.base / "bashrc"
        self.bashrc.write_text("# unrelated user setup\n", encoding="utf-8")
        self.ble = self.base / "data/blesh/ble.sh"
        self.ble.parent.mkdir(parents=True)
        self.ble.write_text("# Presence fixture, not a real ble.sh engine.\n", encoding="utf-8")
        self.settings = self.base / "config/omarchy-chroma"
        self.install = self.base / "data/omarchy-chroma"

    def call(self, *args, ok=True):
        completed = subprocess.run(["python3", str(HELPER), *args], env=self.env,
                                   capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.stderr, "")
        result = json.loads(completed.stdout)
        self.assertEqual(result["ok"], ok, result)
        self.assertEqual(completed.returncode, 0 if ok else 1, result)
        return result

    def files(self):
        return {str(p.relative_to(self.base)): p.read_bytes()
                for p in self.base.rglob("*") if p.is_file()}

    def test_manifest(self):
        manifest = json.loads((ROOT / "manifest.json").read_text())
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertEqual(manifest["id"], bridge.PLUGIN_ID)
        self.assertEqual(manifest["kinds"], ["bar-widget"])
        for path in manifest["entryPoints"].values():
            self.assertNotIn("..", path)
            self.assertTrue((ROOT / path).is_file())
        self.assertIn("CHROMA_VERSION=" + manifest["version"], (ROOT / "chromarchy.bash").read_text())

    def test_read_only_actions(self):
        before = self.files()
        self.call("status")
        self.call("inspect")
        self.call("legend")
        self.assertEqual(before, self.files())
        self.assertFalse(self.settings.exists())

    def test_installer_launch_never_passes_consent_or_shell_text(self):
        launcher = "/usr/bin/omarchy-launch-terminal"
        process = MagicMock()
        process.wait.side_effect = subprocess.TimeoutExpired([launcher], 0.25)
        with patch.object(bridge.shutil, "which", return_value=launcher), \
                patch.object(bridge.subprocess, "Popen", return_value=process) as spawn, \
                patch.dict(os.environ, {"BASH_ENV": "/do-not-source", "ENV": "/do-not-source"}):
            self.assertIn("terminal", bridge.open_installer())
        argv = spawn.call_args.args[0]
        self.assertEqual(argv, [launcher, bridge.sys.executable, str(ROOT / "scripts/chroma-installer"), "--hold"])
        self.assertNotIn("--yes", argv)
        self.assertNotIn("BASH_ENV", spawn.call_args.kwargs["env"])
        self.assertNotIn("ENV", spawn.call_args.kwargs["env"])
        self.assertTrue(spawn.call_args.kwargs["start_new_session"])

    def test_ai_launcher_uses_interactive_agent_without_shell_env(self):
        launcher = "/usr/bin/omarchy-launch-terminal"
        process = MagicMock()
        process.wait.side_effect = subprocess.TimeoutExpired([launcher], 0.25)
        with patch.object(bridge.shutil, "which", return_value=launcher), \
                patch.object(bridge.subprocess, "Popen", return_value=process) as spawn, \
                patch.dict(os.environ, {"BASH_ENV": "/do-not-source", "ENV": "/do-not-source"}):
            self.assertIn("terminal", bridge.open_ai_stylist())
        argv = spawn.call_args.args[0]
        self.assertEqual(argv, [launcher, bridge.sys.executable,
                                str(ROOT / "scripts/chroma-ai-agent.py"), "--interactive"])
        self.assertNotIn("BASH_ENV", spawn.call_args.kwargs["env"])
        self.assertNotIn("ENV", spawn.call_args.kwargs["env"])
        self.assertTrue(spawn.call_args.kwargs["start_new_session"])

    def test_backend_routes_ai_through_helper(self):
        backend = (ROOT / "Backend.qml").read_text(encoding="utf-8")
        self.assertNotIn('["python3", aiScript]', backend)
        self.assertNotIn('scripts/chroma-ai"', backend)
        self.assertIn('var argv = ["python3", root.helper, name]', backend)
        self.assertIn('["status", "installer", "ai"]', backend)

    def test_installer_launcher_fallback_and_failure(self):
        with patch.object(bridge.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "No terminal launcher"):
                bridge.open_installer()
        process = MagicMock()
        process.wait.return_value = 1
        with patch.object(bridge.shutil, "which", side_effect=[None, "/usr/bin/xdg-terminal-exec"]), \
                patch.object(bridge.subprocess, "Popen", return_value=process) as spawn:
            with self.assertRaisesRegex(RuntimeError, "could not open"):
                bridge.open_installer()
        self.assertEqual(spawn.call_args.args[0][0], "/usr/bin/xdg-terminal-exec")

    @unittest.skipUnless(os.environ.get("CHROMA_BLESH_PATH"), "pinned ble.sh not available")
    def test_doctor_with_real_engine(self):
        source = Path(os.environ["CHROMA_BLESH_PATH"]).resolve()
        self.assertTrue(source.is_file())
        shutil.copytree(source.parent, self.ble.parent, dirs_exist_ok=True)
        (self.base / "cache").mkdir()
        self.call("setup", "--confirm")
        result = self.call("doctor")
        self.assertEqual(result["message"], "Diagnostic passed.")
        self.assertIn("semantic layer     ready", result["output"])
        self.assertNotIn("CHROMA_DOCTOR_RESULT", result["output"])
        self.assertTrue(result["data"]["enabled"])

    def test_terminal_escape_cleanup(self):
        self.assertEqual(bridge.clean("\x1b]0;title\x07\x1b7\x1b(B\x1b[31mready\x1b[0m\x1b8"), "ready")

    def test_every_mutation_requires_confirmation(self):
        before = self.files()
        for action in ("setup", "enable", "disable", "reload", "uninstall"):
            self.call(action, ok=False)
        self.assertEqual(before, self.files())

    def test_setup_backup_and_idempotent_update(self):
        original = self.bashrc.read_bytes()
        result = self.call("setup", "--confirm")
        self.assertTrue(result["data"]["enabled"])
        self.assertFalse(result["data"]["updateAvailable"])
        backups = list((self.base / "state/omarchy-chroma/backups").glob("*.bak"))
        self.assertEqual(backups[0].read_bytes(), original)
        self.assertIn(str(backups[0]), result["output"])
        custom = self.settings / "config.bash"
        custom.write_text("CHROMA_MIN_CONTRAST=6\n", encoding="utf-8")
        self.call("setup", "--confirm")
        self.assertEqual(custom.read_text(), "CHROMA_MIN_CONTRAST=6\n")
        self.assertEqual(self.bashrc.read_text().count(bridge.START), 1)

    def test_disable_enable_and_silent_loader(self):
        self.call("setup", "--confirm")
        disabled = self.call("disable", "--confirm")
        self.assertEqual(disabled["data"]["state"], "disabled")
        result = subprocess.run(["bash", "--noprofile", "--norc", "-ic",
                                 'source "$XDG_DATA_HOME/omarchy-chroma/chromarchy.bash"; '
                                 'if declare -F chroma >/dev/null; then exit 1; fi; printf plain'],
                                env=self.env, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "plain")
        self.call("setup", "--confirm")
        self.assertTrue((self.settings / "disabled").exists())
        enabled = self.call("enable", "--confirm")
        self.assertTrue(enabled["data"]["enabled"])

    def test_backups_preserve_bytes_for_setup_update_and_removal(self):
        # A backup must be restorable even when .bashrc is not UTF-8, uses
        # CRLF or has no final newline. Exercise the public mutation path.
        original = b"# caf\xe9\r\nexport TEST=1\r\n# final \xff"
        self.bashrc.write_bytes(original)
        folder = self.base / "state/omarchy-chroma/backups"
        for action in ("setup", "setup", "uninstall"):
            before = self.bashrc.read_bytes()
            existing = set(folder.glob("*.bak"))
            self.call(action, "--confirm")
            created = set(folder.glob("*.bak")) - existing
            self.assertEqual(len(created), 1)
            backup = created.pop()
            self.assertEqual(backup.read_bytes(), before)
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)

    def test_backup_of_symlinked_bashrc_preserves_target_bytes(self):
        original = b"# caf\xe9\r\n"
        target = self.base / "real bashrc"
        target.write_bytes(original)
        self.bashrc.unlink()
        self.bashrc.symlink_to(target)
        self.call("setup", "--confirm")
        self.assertTrue(self.bashrc.is_symlink())
        backups = list((self.base / "state/omarchy-chroma/backups").glob("*.bak"))
        self.assertEqual(backups[0].read_bytes(), original)

    def test_uninstall_preserves_config_and_dependency(self):
        self.call("setup", "--confirm")
        result = self.call("uninstall", "--confirm")
        self.assertFalse(result["data"]["installed"])
        self.assertEqual(self.bashrc.read_text(), "# unrelated user setup\n\n")
        self.assertTrue((self.settings / "config.bash").exists())
        self.assertTrue(self.ble.exists())

    def test_symlinked_bashrc_is_preserved(self):
        target = self.base / "real bashrc"
        self.bashrc.rename(target)
        self.bashrc.symlink_to(target)
        self.call("setup", "--confirm")
        self.assertTrue(self.bashrc.is_symlink())
        self.call("uninstall", "--confirm")
        self.assertTrue(self.bashrc.is_symlink())
        self.assertIn("unrelated", target.read_text())

    def test_malformed_loader_is_not_overwritten(self):
        self.bashrc.write_text(bridge.START + "\n# keep me\n", encoding="utf-8")
        before = self.bashrc.read_bytes()
        self.call("setup", "--confirm", ok=False)
        self.assertEqual(self.bashrc.read_bytes(), before)
        self.assertFalse(self.install.exists())

    def test_no_user_startup_execution(self):
        marker = self.base / "SHOULD_NOT_EXIST"
        hook = self.base / "startup-hook"
        hook.write_text('touch "' + str(marker) + '"\n', encoding="utf-8")
        self.env["BASH_ENV"] = str(hook)
        self.bashrc.write_text(hook.read_text(), encoding="utf-8")
        self.call("inspect")
        self.call("setup", "--confirm")
        self.assertFalse(marker.exists())

    def test_palette_dark_light_custom_and_missing(self):
        self.call("setup", "--confirm")
        for theme in ("vantablack", "white"):
            self.env["CHROMA_THEME_FILE"] = str(ROOT / f"tests/fixtures/{theme}/colors.toml")
            result = self.call("legend")["data"]
            self.assertGreaterEqual(float(result["palette"]["worst"]), 5.5)
            self.assertEqual(len(result["legend"]), 13)
        (self.settings / "config.bash").write_text("CHROMA_STYLES[danger]='fg=#888888,bold'\n", encoding="utf-8")
        result = self.call("inspect")["data"]
        danger = next(row for row in result["legend"] if row["category"] == "danger")
        self.assertEqual(danger["color"], "#888888")
        self.assertEqual(danger["ratio"], "unknown")
        self.env["CHROMA_THEME_FILE"] = str(self.base / "missing-palette")
        self.assertIn("no readable", self.call("inspect")["data"]["paletteError"])

    def test_config_output_and_errors_do_not_break_json(self):
        self.call("setup", "--confirm")
        config = self.settings / "config.bash"
        config.write_text("printf 'noise\\n'\nCHROMA_MIN_CONTRAST=invalid\n", encoding="utf-8")
        self.assertIn("not numeric", self.call("inspect")["data"]["palette"]["warnings"])
        config.write_text("return 1\n", encoding="utf-8")
        self.assertIn("failed", self.call("inspect")["data"]["paletteError"])

    def test_update_is_detected(self):
        self.call("setup", "--confirm")
        path = self.install / "lib/layer.bash"
        path.write_text(path.read_text() + "\n# older code\n", encoding="utf-8")
        self.assertTrue(self.call("status")["data"]["updateAvailable"])

    def test_missing_ai_scripts_report_an_update_not_a_broken_install(self):
        # A 0.5.x installation predates the bundled Stylist scripts: it must
        # still count as installed, with an update offered.
        self.call("setup", "--confirm")
        for name in ("chroma-ai-agent.py", "chroma-ai", "detect-local-ai.sh",
                     "ai-stylist-prompt.md"):
            (self.install / "scripts" / name).unlink()
        result = self.call("status")["data"]
        self.assertTrue(result["installed"])
        self.assertTrue(result["enabled"])
        self.assertTrue(result["updateAvailable"])

    def test_reload_does_not_touch_bashrc(self):
        self.call("setup", "--confirm")
        original = self.bashrc.read_bytes()
        self.call("reload", "--confirm")
        token = self.base / "state/omarchy-chroma/reload"
        self.assertTrue(token.read_text().strip().isdigit())
        self.assertEqual(self.bashrc.read_bytes(), original)
        self.env["CHROMA_TEST_ROOT"] = str(ROOT)
        result = subprocess.run(["bash", "--noprofile", "--norc", "-c",
                                 'source "$CHROMA_TEST_ROOT/config/defaults.bash"; '
                                 'source "$CHROMA_TEST_ROOT/lib/theme.bash"; '
                                 'chromarchy::theme_apply; chromarchy::theme_refresh; '
                                 'printf "%s" "$CHROMA_RELOAD_TOKEN"'],
                                env=self.env, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.stdout, token.read_text().strip())

    def test_concurrent_mutation_is_rejected(self):
        directory = self.base / "state/omarchy-chroma"
        directory.mkdir(parents=True)
        with (directory / "control.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.call("setup", "--confirm", ok=False)
            self.assertIn("Another Chroma action", result["message"])
        self.assertFalse(self.install.exists())

    def test_doctor_reports_missing_or_broken_engine(self):
        self.call("doctor", ok=False)
        self.call("setup", "--confirm")
        result = self.call("doctor", ok=False)
        self.assertIn("Diagnostic found", result["message"])

    def test_fifo_config_and_symlink_state_are_refused(self):
        self.settings.mkdir(parents=True)
        os.mkfifo(self.settings / "config.bash")
        self.assertIn("regular file", self.call("inspect")["data"]["paletteError"])
        directory = self.base / "state"
        directory.mkdir()
        (directory / "omarchy-chroma").symlink_to(self.base)
        self.call("setup", "--confirm", ok=False)
        self.assertFalse(self.install.exists())

    def test_hint_dismiss_and_lesson_progress_state(self):
        status = self.call("status")["data"]
        self.assertEqual(status["dismissedHints"], [])
        self.assertEqual(status["completedLessons"], [])

        # Dismissing a hint is local UI state: no --confirm, no Bash change.
        bashrc_before = self.bashrc.read_bytes()
        self.call("dismiss", "--key", "bash-not-installed")
        self.assertEqual(self.call("status")["data"]["dismissedHints"], ["bash-not-installed"])
        self.call("dismiss", "--key", "bash-not-installed")
        self.assertEqual(self.call("status")["data"]["dismissedHints"], ["bash-not-installed"])
        self.assertEqual(self.bashrc.read_bytes(), bashrc_before)
        self.assertFalse(self.install.exists())

        # Unknown, traversal or oversized keys are refused and never written.
        for bad in ("../evil", "UPPER", "", "x" * 60, "a b"):
            result = self.call("dismiss", "--key", bad, ok=False)
            self.assertIn("Unknown Chroma hint key", result["message"])
        self.assertEqual(self.call("status")["data"]["dismissedHints"], ["bash-not-installed"])

        # Lesson progress toggles and can be reset.
        self.call("lesson", "--lesson", "L03")
        self.assertEqual(self.call("status")["data"]["completedLessons"], ["L03"])
        self.call("lesson", "--lesson", "L01")
        self.assertEqual(self.call("status")["data"]["completedLessons"], ["L03", "L01"])
        self.call("lesson", "--lesson", "L03")
        self.assertEqual(self.call("status")["data"]["completedLessons"], ["L01"])
        self.assertIn("Unknown Chroma lesson id",
                      self.call("lesson", "--lesson", "L999999", ok=False)["message"])
        self.call("progress")
        self.assertEqual(self.call("status")["data"]["completedLessons"], [])
        self.assertEqual(self.call("status")["data"]["dismissedHints"], ["bash-not-installed"])

    def test_ui_state_survives_corrupt_or_wrong_version_files(self):
        state = self.base / "state/omarchy-chroma"
        state.mkdir(parents=True, exist_ok=True)
        (state / "hints.json").write_text("{not json", encoding="utf-8")
        (state / "library.json").write_text('{"schemaVersion": 2, "completed": ["L01"]}',
                                            encoding="utf-8")
        status = self.call("status")["data"]
        self.assertEqual(status["dismissedHints"], [])
        self.assertEqual(status["completedLessons"], [])
        # A later write repairs the file with the current schema.
        self.call("dismiss", "--key", "low-contrast")
        self.assertEqual(self.call("status")["data"]["dismissedHints"], ["low-contrast"])
        self.assertEqual(json.loads((state / "hints.json").read_text())["schemaVersion"], 1)
        self.assertEqual(list(state.glob(".chroma-*")), [])

    def test_timeout_stops_helpers(self):
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            bridge.run(["sleep", "3"], timeout=0.02)

    def test_noisy_config_is_stopped_before_timeout(self):
        self.call("setup", "--confirm")
        config = self.settings / "config.bash"
        config.write_text("while :; do printf '%01024d' 0; done\n", encoding="utf-8")
        start = time.monotonic()
        result = self.call("inspect")["data"]
        self.assertIn("output exceeded the 64 KiB limit", result["paletteError"])
        self.assertLess(time.monotonic() - start, 5)

    def test_stderr_flood_is_bounded_and_normal_output_is_preserved(self):
        code, stdout, stderr = bridge.run(["bash", "-c", "printf ready; printf warning >&2"])
        self.assertEqual((code, stdout, stderr), (0, b"ready", b"warning"))
        with self.assertRaisesRegex(RuntimeError, "output exceeded the 64 KiB limit"):
            bridge.run(["python3", "-c",
                        "import os; os.write(2, b'x' * 1000000)"], timeout=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
