"""Offline tests for AI Stylist runtime detection, OpenCode consent and startup."""
import builtins
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
from types import SimpleNamespace
import unittest
import urllib.error
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
AGENT_PATH = ROOT / "scripts/chroma-ai-agent.py"
DETECT = ROOT / "scripts/detect-local-ai.sh"
loader = importlib.machinery.SourceFileLoader("chroma_ai_agent", str(AGENT_PATH))
spec = importlib.util.spec_from_loader(loader.name, loader)
agent = importlib.util.module_from_spec(spec)
loader.exec_module(agent)


class DetectTests(unittest.TestCase):
    def fake_bin(self, files):
        temp = tempfile.TemporaryDirectory(prefix="chroma-detect-")
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        for name, content in files.items():
            path = directory / name
            path.write_text(content, encoding="utf-8")
            path.chmod(0o755)
        env = os.environ.copy()
        env["PATH"] = f"{directory}:{env['PATH']}"
        return env

    def fake_curl(self, responses):
        lines = ["#!/usr/bin/env bash", '[[ ${1-} == --noproxy && ${2-} == "*" ]] || exit 8',
                 'url="${@: -1}"']
        for needle, body in responses.items():
            lines.append(f"if [[ $url == http://127.0.0.1:{needle}/* ]]; then printf '%s' '{body}'; exit 0; fi")
        lines.append("exit 7")
        return self.fake_bin({"curl": "\n".join(lines) + "\n"})

    def run_detect(self, env):
        return subprocess.run([str(DETECT)], env=env, capture_output=True,
                              text=True, timeout=10)

    def test_detector_syntax(self):
        result = subprocess.run(["bash", "-n", str(DETECT)], capture_output=True,
                                text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_detects_only_loopback_runtimes_in_order(self):
        models = {
            "11434": '{"models":[{"name":"qwen2.5-coder:7b"}]}',
            "1234": '{"data":[{"id":"local-model"}]}',
            "8080": '{"data":[{"id":"local-model"}]}',
        }
        result = self.run_detect(self.fake_curl(models))
        self.assertEqual((result.returncode, result.stdout), (0, "ollama\n"))

        result = self.run_detect(self.fake_curl({"1234": models["1234"]}))
        self.assertEqual((result.returncode, result.stdout), (0, "lmstudio\n"))

        result = self.run_detect(self.fake_curl({"8080": models["8080"]}))
        self.assertEqual((result.returncode, result.stdout),
                         (0, "openai-compatible:http://127.0.0.1:8080\n"))

        result = self.run_detect(self.fake_curl({}))
        self.assertEqual((result.returncode, result.stdout), (1, ""))

    def test_model_list_must_be_valid_json_with_a_model(self):
        for body in ('{"id":1}', '{"data":[]}', '{"data":[{"id":42}]}',
                     '{"data":[{"id":""}]}', '{not json}'):
            with self.subTest(body=body):
                result = self.run_detect(self.fake_curl({"8080": body}))
                self.assertEqual((result.returncode, result.stdout), (1, ""))

    def test_local_detector_ignores_cli_agents(self):
        stub = "#!/usr/bin/env bash\nexit 0\n"
        env = self.fake_bin({
            "opencode": stub, "codex": stub, "claude": stub,
            "antigravity": stub, "omp": stub,
            "curl": "#!/usr/bin/env bash\nexit 7\n",
        })
        result = self.run_detect(env)
        self.assertEqual((result.returncode, result.stdout), (1, ""))


class RuntimeSelectionTests(unittest.TestCase):
    def test_prefers_opencode_when_installed(self):
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": ""}, clear=False), \
                patch.object(agent.shutil, "which", return_value="/usr/bin/opencode"), \
                patch.object(agent, "detect_local_runtime") as local:
            self.assertEqual(agent.detect_runtime(), "opencode")
            local.assert_not_called()

    def test_falls_back_to_local_when_opencode_missing(self):
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": ""}, clear=False), \
                patch.object(agent.shutil, "which", return_value=None), \
                patch.object(agent, "detect_local_runtime", return_value="ollama") as local:
            self.assertEqual(agent.detect_runtime(), "ollama")
            local.assert_called_once()

    def test_local_override_skips_opencode(self):
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": "local"}, clear=False), \
                patch.object(agent.shutil, "which", return_value="/usr/bin/opencode") as which, \
                patch.object(agent, "detect_local_runtime", return_value="lmstudio") as local:
            self.assertEqual(agent.detect_runtime(), "lmstudio")
            which.assert_not_called()
            local.assert_called_once()

    def test_opencode_override_requires_installed_cli(self):
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": "opencode"}, clear=False), \
                patch.object(agent.shutil, "which", return_value=None), \
                patch.object(agent, "detect_local_runtime") as local:
            self.assertEqual(agent.detect_runtime(), "")
            local.assert_not_called()

    def test_opencode_override_uses_installed_cli(self):
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": "opencode"}, clear=False), \
                patch.object(agent.shutil, "which", return_value="/usr/bin/opencode"), \
                patch.object(agent, "detect_local_runtime") as local:
            self.assertEqual(agent.detect_runtime(), "opencode")
            local.assert_not_called()

    def test_auto_and_unset_values_use_default_preference(self):
        for value in ("", "auto", " AUTO "):
            with self.subTest(value=value), \
                    patch.dict(os.environ, {"CHROMA_AI_RUNTIME": value}, clear=False), \
                    patch.object(agent.shutil, "which", return_value="/usr/bin/opencode"), \
                    patch.object(agent, "detect_local_runtime") as local:
                self.assertEqual(agent.detect_runtime(), "opencode")
                local.assert_not_called()

    def test_invalid_runtime_override_is_rejected(self):
        for value in ("ollama", "codex", "cloud", "remote"):
            with self.subTest(value=value), \
                    patch.dict(os.environ, {"CHROMA_AI_RUNTIME": value}, clear=False), \
                    patch.object(agent.shutil, "which") as which, \
                    patch.object(agent, "detect_local_runtime") as local:
                with self.assertRaisesRegex(ValueError, "Invalid CHROMA_AI_RUNTIME"):
                    agent.detect_runtime()
                which.assert_not_called()
                local.assert_not_called()


class AgentTests(unittest.TestCase):
    def start_server(self, handler):
        server = HTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()

        def stop():
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.addCleanup(stop)
        return f"http://127.0.0.1:{server.server_port}"

    def run_main(self, argv, runtime):
        output = io.StringIO()
        with patch.object(agent.sys, "argv", argv), \
                patch.object(agent, "detect_runtime", return_value=runtime), \
                patch("sys.stdout", output):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        return raised.exception.code, output.getvalue()

    def test_loopback_url_validation(self):
        for url in ("http://127.0.0.1:11434", "http://localhost:11434",
                    "http://[::1]:11434", "https://127.0.0.1:8443"):
            self.assertTrue(agent.is_loopback_url(url), url)
        for url in ("http://example.com", "https://api.openai.com",
                    "http://10.0.0.1:11434", "http://user@127.0.0.1:11434",
                    "ftp://127.0.0.1", "not-a-url"):
            self.assertFalse(agent.is_loopback_url(url), url)

    def test_call_openai_refuses_non_loopback_endpoint(self):
        with self.assertRaisesRegex(ValueError, "non-loopback"):
            agent.call_openai("http://example.com", [])

    def test_proxy_env_cannot_intercept_a_local_prompt(self):
        received = []

        class Proxy(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_error(502)

            def log_message(self, *_args):
                pass

        class Runtime(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                body = b'{"choices":[{"message":{"content":"local response"}}]}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        proxy = self.start_server(Proxy)
        runtime = self.start_server(Runtime)
        with patch.dict(os.environ, {"http_proxy": proxy, "HTTP_PROXY": proxy,
                                     "no_proxy": "", "NO_PROXY": ""}):
            result = agent.call_openai(runtime, [{"role": "user", "content": "SECRET PROMPT"}])
        self.assertEqual(result, "local response")
        self.assertEqual(received, [])

    def test_local_runtime_cannot_redirect_the_prompt(self):
        redirected = []

        class Destination(BaseHTTPRequestHandler):
            def do_POST(self):
                redirected.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_error(502)

            def log_message(self, *_args):
                pass

        destination = self.start_server(Destination)

        class Runtime(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(307)
                self.send_header("Location", destination + "/capture")
                self.end_headers()

            def log_message(self, *_args):
                pass

        runtime = self.start_server(Runtime)
        with self.assertRaises(urllib.error.HTTPError) as raised:
            agent.call_openai(runtime, [{"role": "user", "content": "SECRET PROMPT"}])
        self.assertEqual(raised.exception.code, 307)
        raised.exception.close()
        self.assertEqual(redirected, [])

    def test_eof_at_command_confirmation_does_not_execute(self):
        with patch.object(builtins, "input", side_effect=EOFError), \
             patch.object(agent.subprocess, "run") as run, \
             patch("sys.stdout", io.StringIO()) as output:
            agent.run_commands(["echo safe"])
        run.assert_not_called()
        self.assertIn("Skipped", output.getvalue())

    def test_cloud_cli_runtimes_are_rejected_without_delegation(self):
        for runtime in ("codex", "claude", "antigravity", "ohmyposh"):
            with patch.object(agent.subprocess, "run") as run, \
                    patch.object(agent.subprocess, "check_output") as check:
                code, output = self.run_main(
                    ["chroma-ai-agent.py", "make a warm theme"], runtime)
            self.assertEqual(code, 1)
            self.assertIn("Unsupported runtime", output)
            run.assert_not_called()
            check.assert_not_called()

    def test_opencode_requires_explicit_consent(self):
        for answer in ("", "n", "no", "later"):
            with self.subTest(answer=answer):
                output = io.StringIO()
                with patch.object(agent.sys, "argv",
                                  ["chroma-ai-agent.py", "make a warm theme"]), \
                        patch.object(agent, "detect_runtime", return_value="opencode"), \
                        patch.object(builtins, "input", return_value=answer) as prompt, \
                        patch.object(agent.subprocess, "run") as run, \
                        patch("sys.stdout", output):
                    with self.assertRaises(SystemExit) as raised:
                        agent.main()
                self.assertEqual(raised.exception.code, 1)
                prompt.assert_called_once_with(
                    "Send this request through OpenCode? [y/N] ")
                run.assert_not_called()
                text = output.getvalue()
                self.assertIn("OpenCode is a CLI agent", text)
                self.assertIn("remote or cloud model provider", text)
                self.assertIn("If you continue, Chroma will send this request through OpenCode.", text)
                self.assertIn("Cancelled. No request was sent to OpenCode.", text)

    def test_opencode_requires_explicit_consent_on_eof(self):
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "make a warm theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(builtins, "input", side_effect=EOFError), \
                patch.object(agent.subprocess, "run") as run, \
                patch("sys.stdout", io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 1)
        run.assert_not_called()

    def test_opencode_delegates_to_plan_agent_after_consent(self):
        output = io.StringIO()
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "make a warm theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(builtins, "input", return_value=" y ") as prompt, \
                patch.object(agent.subprocess, "run",
                             return_value=SimpleNamespace(returncode=0)) as run, \
                patch("sys.stdout", output):
            agent.main()
        prompt.assert_called_once()
        run.assert_called_once()
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[:5], ["opencode", "run", "--agent", "plan", "--"])
        self.assertEqual(len(cmd), 6)
        message = cmd[5]
        self.assertIn("Never request, print, or echo API keys", message)
        self.assertIn("User request: make a warm theme", message)
        self.assertEqual(run.call_args.kwargs, {})
        self.assertIn("runtime: opencode", output.getvalue())

    def test_opencode_nonzero_exit_is_propagated(self):
        output = io.StringIO()
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "make a warm theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(builtins, "input", return_value="yes"), \
                patch.object(agent.subprocess, "run",
                             return_value=SimpleNamespace(returncode=7)), \
                patch("sys.stdout", output):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 7)
        self.assertIn("OpenCode exited with status 7", output.getvalue())

    def test_opencode_spawn_failure_is_reported(self):
        output = io.StringIO()
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "make a warm theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(builtins, "input", return_value="y"), \
                patch.object(agent.subprocess, "run",
                             side_effect=FileNotFoundError("opencode")), \
                patch("sys.stdout", output):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 1)
        self.assertIn("Could not start OpenCode", output.getvalue())

    def test_find_opencode_session_matches_title(self):
        result = SimpleNamespace(returncode=0, stdout=json.dumps([
            {"id": "ses_other", "title": "Other"},
            {"id": "ses_match", "title": "Chroma AI Stylist test"},
            {"id": 42, "title": "Chroma AI Stylist test"},
        ]))
        with patch.object(agent.subprocess, "run", return_value=result) as run:
            self.assertEqual(agent.find_opencode_session("Chroma AI Stylist test"), "ses_match")
        run.assert_called_once_with(
            ["opencode", "session", "list", "--format", "json", "--max-count", "20"],
            capture_output=True, text=True, timeout=15,
        )

    def test_find_opencode_session_handles_failures(self):
        results = [
            SimpleNamespace(returncode=1, stdout="[]"),
            SimpleNamespace(returncode=0, stdout="{not json"),
            SimpleNamespace(returncode=0, stdout='{"id":"x"}'),
        ]
        for result in results:
            with self.subTest(result=result), \
                    patch.object(agent.subprocess, "run", return_value=result):
                self.assertEqual(agent.find_opencode_session("missing"), "")
        for error in (OSError("no opencode"), subprocess.TimeoutExpired("opencode", 15)):
            with self.subTest(error=error), \
                    patch.object(agent.subprocess, "run", side_effect=error):
                self.assertEqual(agent.find_opencode_session("missing"), "")

    def test_opencode_interactive_continues_after_consent(self):
        output = io.StringIO()
        answers = iter(["warm sunset theme", "y", "- make it darker", "done"])
        with patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--interactive"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(agent, "new_session_title", return_value="Chroma AI Stylist test"), \
                patch.object(agent, "find_opencode_session", return_value="ses_abc") as find, \
                patch.object(builtins, "input", side_effect=lambda _prompt: next(answers)) as prompt, \
                patch.object(agent.subprocess, "run",
                             return_value=SimpleNamespace(returncode=0)) as run, \
                patch("sys.stdout", output):
            agent.main()
        self.assertEqual(prompt.call_count, 4)
        self.assertEqual(run.call_count, 2)
        find.assert_called_once_with("Chroma AI Stylist test")
        first = run.call_args_list[0].args[0]
        second = run.call_args_list[1].args[0]
        self.assertEqual(first[:7], ["opencode", "run", "--agent", "plan",
                                     "--title", "Chroma AI Stylist test", "--"])
        self.assertEqual(len(first), 8)
        self.assertIn("User request: warm sunset theme", first[7])
        self.assertEqual(second, ["opencode", "run", "--agent", "plan",
                                  "--session", "ses_abc", "--", "- make it darker"])

    def test_opencode_interactive_uses_initial_request_from_argv(self):
        output = io.StringIO()
        answers = iter(["y", "done"])
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "--interactive", "warm sunset theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(agent, "new_session_title", return_value="Chroma AI Stylist argv"), \
                patch.object(agent, "find_opencode_session", return_value="ses_argv"), \
                patch.object(builtins, "input", side_effect=lambda _prompt: next(answers)) as prompt, \
                patch.object(agent.subprocess, "run",
                             return_value=SimpleNamespace(returncode=0)) as run, \
                patch("sys.stdout", output):
            agent.main()
        self.assertEqual(prompt.call_count, 2)
        self.assertEqual(prompt.call_args_list[0].args[0],
                         "Send this session's requests through OpenCode? [y/N] ")
        run.assert_called_once()
        first = run.call_args.args[0]
        self.assertIn("User request: warm sunset theme", first[-1])

    def test_opencode_interactive_without_session_id_skips_followups(self):
        output = io.StringIO()
        answers = iter(["warm theme", "y", "must not be sent"])
        with patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--interactive"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(agent, "new_session_title", return_value="Chroma AI Stylist missing"), \
                patch.object(agent, "find_opencode_session", return_value=""), \
                patch.object(builtins, "input", side_effect=lambda _prompt: next(answers)) as prompt, \
                patch.object(agent.subprocess, "run",
                             return_value=SimpleNamespace(returncode=0)) as run, \
                patch("sys.stdout", output):
            agent.main()
        self.assertEqual(prompt.call_count, 2)
        run.assert_called_once()
        self.assertIn("Could not determine this Stylist session ID", output.getvalue())

    def test_opencode_interactive_decline_does_not_prompt_again(self):
        with patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--interactive"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(builtins, "input",
                             side_effect=["warm theme", "n"]) as prompt, \
                patch.object(agent, "find_opencode_session") as find, \
                patch.object(agent.subprocess, "run") as run, \
                patch("sys.stdout", io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(prompt.call_count, 2)
        find.assert_not_called()
        run.assert_not_called()

    def test_non_loopback_openai_endpoint_is_refused(self):
        code, output = self.run_main(
            ["chroma-ai-agent.py", "make a warm theme"],
            "openai-compatible:http://example.com")
        self.assertEqual(code, 1)
        self.assertIn("Refusing non-loopback AI endpoint", output)

    def test_interactive_without_runtime_does_not_ask_for_request(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": ""}, clear=False), \
                patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--interactive"]), \
                patch.object(builtins, "input", return_value="warm sunset theme") as prompt, \
                patch.object(agent, "detect_runtime", return_value=""), \
                patch("sys.stdout", output):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 1)
        prompt.assert_not_called()
        self.assertIn("No AI runtime found", output.getvalue())

    def test_invalid_runtime_override_exits_with_error(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": "ollama"}, clear=False), \
                patch.object(agent.sys, "argv",
                             ["chroma-ai-agent.py", "make a warm theme"]), \
                patch.object(agent, "detect_runtime") as detect, \
                patch.object(agent.subprocess, "run") as run, \
                patch("sys.stdout", output):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 2)
        detect.assert_not_called()
        run.assert_not_called()
        self.assertIn("Invalid CHROMA_AI_RUNTIME", output.getvalue())

    def test_no_runtime_message_for_forced_opencode(self):
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": "opencode"}, clear=False):
            code, output = self.run_main(
                ["chroma-ai-agent.py", "make a warm theme"], "")
        self.assertEqual(code, 1)
        self.assertIn("CHROMA_AI_RUNTIME=opencode is set", output)
        self.assertNotIn("ollama pull", output)

    def test_no_runtime_message_for_forced_local(self):
        with patch.dict(os.environ, {"CHROMA_AI_RUNTIME": "local"}, clear=False):
            code, output = self.run_main(
                ["chroma-ai-agent.py", "make a warm theme"], "")
        self.assertEqual(code, 1)
        self.assertIn("No local AI runtime found (CHROMA_AI_RUNTIME=local).", output)
        self.assertIn("ollama pull", output)

    def test_interactive_with_runtime_prompts(self):
        output = io.StringIO()
        with patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--interactive"]), \
                 patch.object(builtins, "input", return_value="warm sunset theme") as prompt, \
                 patch.object(agent, "detect_runtime", return_value="ollama"), \
                 patch.object(agent, "pick_ollama_model", return_value=None), \
                 patch("sys.stdout", output):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 1)
        prompt.assert_called_once()
        self.assertIn("Your styling request", prompt.call_args.args[0])
        self.assertIn("No Ollama model available", output.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
