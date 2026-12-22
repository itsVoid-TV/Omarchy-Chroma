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
             patch.object(agent, "run_argv") as run, \
             patch("sys.stdout", io.StringIO()) as output:
            agent.run_commands(["echo safe"])
        run.assert_not_called()
        self.assertIn("Skipped", output.getvalue())

    def test_commands_run_as_argv_and_never_through_a_shell(self):
        calls = []

        def fake_run(argv, timeout=None, **kwargs):
            calls.append((argv, timeout))
            return 0, "ok\n", ""

        with patch.object(builtins, "input", return_value="y"), \
             patch.object(agent, "run_argv", side_effect=fake_run), \
             patch("sys.stdout", io.StringIO()) as output:
            agent.run_commands(["git status", "rm -rf '/tmp/with space'", "a | b", "x > y",
                                "echo $HOME", "backtick`id`", ""])
        # Only the two argv-safe commands ever reach run_argv.
        self.assertEqual([argv for argv, _ in calls],
                         [["git", "status"], ["rm", "-rf", "/tmp/with space"]])
        self.assertIn("needs a shell", output.getvalue())
        self.assertNotIn("$ rm -rf /tmp/with space", output.getvalue().replace("'/tmp/with space'", ""))

    def test_command_output_is_bounded_and_reported(self):
        with patch.object(builtins, "input", return_value="y"), \
             patch.object(agent, "run_argv",
                          side_effect=RuntimeError("Command output exceeded the 64 KiB limit.")), \
             patch("sys.stdout", io.StringIO()) as output:
            agent.run_commands(["slow-command"])
        self.assertIn("64 KiB limit", output.getvalue())

        with patch.object(builtins, "input", return_value="y"), \
             patch.object(agent, "run_argv",
                          side_effect=RuntimeError("Command timed out after 60s.")), \
             patch("sys.stdout", io.StringIO()) as output:
            agent.run_commands(["slow-command"])
        self.assertIn("timed out", output.getvalue())

    def test_run_argv_is_bounded_and_group_killed(self):
        code, stdout, stderr = agent.run_argv(["bash", "-c", "printf out; printf err >&2"])
        self.assertEqual((code, stdout, stderr), (0, "out", "err"))
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            agent.run_argv(["sleep", "5"], timeout=0.05)
        with self.assertRaisesRegex(RuntimeError, "limit"):
            agent.run_argv(["bash", "-c", "for i in $(seq 1 20000); do printf 'x%.0s' {1..8}; done"],
                           timeout=10, cap=1024)

    def test_environment_options_are_validated(self):
        with patch.dict(os.environ, {"CHROMA_AI_TIMEOUT": "0"}, clear=False):
            with self.assertRaisesRegex(ValueError, "between"):
                agent.model_timeout()
        with patch.dict(os.environ, {"CHROMA_AI_TIMEOUT": "nope"}, clear=False):
            with self.assertRaisesRegex(ValueError, "number of seconds"):
                agent.command_timeout()
        with patch.dict(os.environ, {"CHROMA_AI_TIMEOUT": "30"}, clear=False):
            self.assertEqual(agent.model_timeout(), 30.0)
        with patch.dict(os.environ, {"CHROMA_AI_MODEL": "qwen2.5-coder:7b"}, clear=False):
            self.assertEqual(agent.preferred_model(), "qwen2.5-coder:7b")
        with patch.dict(os.environ, {"CHROMA_AI_JSON": "1"}, clear=False):
            self.assertTrue(agent.json_mode_enabled())
        with patch.dict(os.environ, {"CHROMA_AI_JSON": "0"}, clear=False):
            self.assertFalse(agent.json_mode_enabled())

    def test_json_mode_sends_the_proposal_schema(self):
        received = {}

        class Runtime(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers["Content-Length"])
                received["body"] = json.loads(self.rfile.read(length))
                body = b'{"choices":[{"message":{"content":"{}"}}]}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        runtime = self.start_server(Runtime)
        with patch.dict(os.environ, {"CHROMA_AI_JSON": "1"}, clear=False):
            agent.call_openai(runtime, [{"role": "user", "content": "theme please"}], "m")
        schema = received["body"]["response_format"]["json_schema"]
        self.assertEqual(schema["schema"]["properties"]["kind"]["enum"],
                         ["theme", "config", "plugin", "snippet"])
        self.assertIn("files", schema["schema"]["required"])

    def test_opencode_event_parsing_extracts_session_text_and_errors(self):
        stdout = "\n".join([
            "not json",
            json.dumps({"type": "step_start", "sessionID": "ses_abc", "part": {}}),
            json.dumps({"type": "text", "sessionID": "ses_abc",
                        "part": {"text": "Hello "}}),
            json.dumps({"type": "text", "sessionID": "ses_abc",
                        "part": {"text": "world"}}),
            json.dumps({"type": "reasoning", "sessionID": "ses_abc",
                        "part": {"text": "thinking"}}),
            json.dumps({"type": "error", "sessionID": "ses_abc",
                        "error": {"message": "model unavailable"}}),
        ])
        session_id, text, error = agent.parse_opencode_events(stdout)
        self.assertEqual(session_id, "ses_abc")
        self.assertEqual(text, "Hello world")     # reasoning is not shown as text
        self.assertEqual(error, "model unavailable")
        self.assertEqual(agent.parse_opencode_events(""), ("", "", ""))

    def test_run_opencode_returns_session_and_prints_text(self):
        stdout = json.dumps({"type": "text", "sessionID": "ses_9",
                             "part": {"text": "done"}}) + "\n"
        with patch.object(agent, "run_argv", return_value=(0, stdout, "")) as run, \
                patch("sys.stdout", io.StringIO()) as output:
            session_id, code, error = agent.run_opencode([], "hi")
            command = run.call_args.args[0]
        self.assertEqual((session_id, code, error), ("ses_9", 0, ""))
        self.assertIn("done", output.getvalue())
        self.assertIn("--format", command)
        self.assertNotIn("--auto", command)

    def test_run_opencode_timeout_is_reported(self):
        with patch.object(agent, "run_argv",
                          side_effect=RuntimeError("Command timed out after 600s.")), \
                patch("sys.stdout", io.StringIO()) as output:
            session_id, code, error = agent.run_opencode([], "hi")
        self.assertEqual((session_id, code), ("", 1))
        self.assertIn("did not finish", output.getvalue())
        self.assertIn("Nothing was applied", output.getvalue())

    def test_run_opencode_falls_back_to_raw_output_without_json_events(self):
        with patch.object(agent, "run_argv", return_value=(0, "plain reply\n", "")), \
                patch("sys.stdout", io.StringIO()) as output:
            session_id, code, error = agent.run_opencode([], "hi")
        self.assertEqual((session_id, code, error), ("", 0, ""))
        self.assertIn("plain reply", output.getvalue())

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
        events = json.dumps({"type": "text", "sessionID": "ses_1",
                             "part": {"text": "Here is a plan."}}) + "\n"
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "make a warm theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(builtins, "input", return_value=" y ") as prompt, \
                patch.object(agent, "run_argv", return_value=(0, events, "")) as run, \
                patch("sys.stdout", output):
            agent.main()
        prompt.assert_called_once()
        run.assert_called_once()
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[:7], ["opencode", "run", "--agent", "plan",
                                   "--format", "json", "--"])
        message = cmd[-1]
        self.assertIn("Never request, print, or echo API keys", message)
        self.assertIn("User request: make a warm theme", message)
        self.assertNotIn("--auto", cmd)
        self.assertEqual(run.call_args.kwargs["cap"], agent.OPENCODE_OUTPUT_CAP)
        self.assertIn("Here is a plan.", output.getvalue())
        self.assertIn("runtime: opencode", output.getvalue())

    def test_opencode_nonzero_exit_is_propagated(self):
        output = io.StringIO()
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "make a warm theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(builtins, "input", return_value="yes"), \
                patch.object(agent, "run_argv", return_value=(7, "", "boom")), \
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
                patch.object(agent, "run_argv",
                             side_effect=FileNotFoundError("opencode")), \
                patch("sys.stdout", output):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 1)
        self.assertIn("Could not start OpenCode", output.getvalue())

    def test_opencode_interactive_continues_after_consent(self):
        output = io.StringIO()
        first = (0, json.dumps({"type": "text", "sessionID": "ses_abc",
                                "part": {"text": "first"}}) + "\n", "")
        second = (0, json.dumps({"type": "text", "sessionID": "ses_abc",
                                 "part": {"text": "second"}}) + "\n", "")
        answers = iter(["warm sunset theme", "y", "- make it darker", "done"])
        with patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--interactive"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(agent, "new_session_title", return_value="Chroma AI Stylist test"), \
                patch.object(builtins, "input", side_effect=lambda _prompt: next(answers)) as prompt, \
                patch.object(agent, "run_argv", side_effect=[first, second]) as run, \
                patch("sys.stdout", output):
            agent.main()
        self.assertEqual(prompt.call_count, 4)
        self.assertEqual(run.call_count, 2)
        first_cmd = run.call_args_list[0].args[0]
        second_cmd = run.call_args_list[1].args[0]
        self.assertEqual(first_cmd[:9], ["opencode", "run", "--agent", "plan", "--format", "json",
                                         "--title", "Chroma AI Stylist test", "--"])
        self.assertIn("User request: warm sunset theme", first_cmd[-1])
        # The session ID comes from the run's own events, not a title lookup.
        self.assertEqual(second_cmd, ["opencode", "run", "--agent", "plan", "--format", "json",
                                      "--session", "ses_abc", "--", "- make it darker"])
        self.assertIn("second", output.getvalue())

    def test_opencode_interactive_uses_initial_request_from_argv(self):
        output = io.StringIO()
        first = (0, json.dumps({"type": "text", "sessionID": "ses_argv",
                                "part": {"text": "ok"}}) + "\n", "")
        answers = iter(["y", "done"])
        with patch.object(agent.sys, "argv",
                          ["chroma-ai-agent.py", "--interactive", "warm sunset theme"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(agent, "new_session_title", return_value="Chroma AI Stylist argv"), \
                patch.object(builtins, "input", side_effect=lambda _prompt: next(answers)) as prompt, \
                patch.object(agent, "run_argv", return_value=first) as run, \
                patch("sys.stdout", output):
            agent.main()
        self.assertEqual(prompt.call_count, 2)
        self.assertEqual(prompt.call_args_list[0].args[0],
                         "Send this session's requests through OpenCode? [y/N] ")
        run.assert_called_once()
        first_cmd = run.call_args.args[0]
        self.assertIn("User request: warm sunset theme", first_cmd[-1])

    def test_opencode_interactive_without_session_id_skips_followups(self):
        output = io.StringIO()
        no_session = (0, json.dumps({"type": "text", "part": {"text": "no id"}}) + "\n", "")
        answers = iter(["warm theme", "y", "must not be sent"])
        with patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--interactive"]), \
                patch.object(agent, "detect_runtime", return_value="opencode"), \
                patch.object(agent, "new_session_title", return_value="Chroma AI Stylist missing"), \
                patch.object(builtins, "input", side_effect=lambda _prompt: next(answers)) as prompt, \
                patch.object(agent, "run_argv", return_value=no_session) as run, \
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
                patch.object(agent, "run_argv") as run, \
                patch("sys.stdout", io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                agent.main()
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(prompt.call_count, 2)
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


class ProposalTests(unittest.TestCase):
    """Structured file proposals: parsing, validation, diff, backup and apply."""

    GOOD_THEME = ("background = \"#101010\"\nforeground = \"#e0e0e0\"\n"
                  "color1 = \"#ff5555\"\nmode = \"dark\"\n")

    def setUp(self):
        self.fixture = tempfile.TemporaryDirectory(prefix="chroma proposal ")
        self.addCleanup(self.fixture.cleanup)
        self.base = Path(self.fixture.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.env = patch.dict(os.environ, {
            "HOME": str(self.home),
            "XDG_STATE_HOME": str(self.base / "state"),
        }, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        os.environ.pop("CHROMA_THEME_FILE", None)

    def test_extract_proposal_fenced_and_bare(self):
        fenced = "Sure!\n\n```json\n" + json.dumps(
            {"kind": "config", "files": [{"path": "~/.config/x", "content": "a"}]}) + "\n```\n"
        self.assertEqual(agent.extract_proposal(fenced)["kind"], "config")
        bare = json.dumps({"kind": "snippet", "files": [{"path": "~/x", "content": "y"}]})
        self.assertEqual(agent.extract_proposal(bare)["kind"], "snippet")
        self.assertIsNone(agent.extract_proposal("no proposal here"))
        self.assertIsNone(agent.extract_proposal("```json\n{not json}\n```"))

    def test_validate_refuses_escapes_and_bad_shapes(self):
        def check(proposal):
            return agent.validate_proposal(proposal)[1]

        self.assertTrue(check({"kind": "theme", "files": [
            {"path": "/usr/share/omarchy/colors.toml", "content": self.GOOD_THEME}]}))
        self.assertTrue(check({"kind": "config", "files": [
            {"path": "relative/path", "content": "x"}]}))
        self.assertTrue(check({"kind": "config", "files": [
            {"path": "~/.config/x", "content": "a" * (64 * 1024 + 1)}]}))
        self.assertTrue(check({"kind": "config", "files": [
            {"path": "~/.config/x", "content": 5}]}))
        self.assertTrue(check({"kind": "nonsense", "files": [
            {"path": "~/.config/x", "content": "a"}]}))
        self.assertTrue(check({"kind": "config", "files": []}))
        self.assertTrue(check({"kind": "theme", "files": [
            {"path": "~/.config/omarchy/themes/x/theme.name", "content": "x\n"}]}))
        self.assertTrue(check({"kind": "theme", "files": [
            {"path": "~/.config/omarchy/themes/x/colors.toml",
             "content": "background = \"red\"\n"}]}))
        too_many = {"kind": "config", "files": [
            {"path": f"~/.config/x{i}", "content": "a"} for i in range(13)]}
        self.assertTrue(check(too_many))

    def test_validate_accepts_a_good_theme_and_warns_on_low_contrast(self):
        files, errors, warnings = agent.validate_proposal(
            {"kind": "theme", "files": [
                {"path": "~/.config/omarchy/themes/x/colors.toml", "content": self.GOOD_THEME}]})
        self.assertEqual(errors, [])
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0][0], (self.home / ".config/omarchy/themes/x/colors.toml"))
        self.assertEqual(warnings, [])

        low = "background = \"#000000\"\nforeground = \"#000000\"\n"
        _files, errors, warnings = agent.validate_proposal(
            {"kind": "theme", "files": [
                {"path": "~/.config/omarchy/themes/x/colors.toml", "content": low}]})
        self.assertEqual(errors, [])
        self.assertTrue(any("contrast" in w.lower() for w in warnings), warnings)

    def test_validate_refuses_a_symlink_target(self):
        outside = self.base / "outside"
        outside.write_text("original\n")
        (self.home / "link").symlink_to(outside)
        errors = agent.validate_proposal(
            {"kind": "config", "files": [{"path": "~/link", "content": "hijack"}]})[1]
        self.assertTrue(errors)
        self.assertEqual(outside.read_text(), "original\n")

    def test_apply_proposal_writes_with_backup_only_after_yes(self):
        target = self.home / ".config/omarchy-chroma/config.bash"
        target.parent.mkdir(parents=True)
        target.write_text("old\n")
        files = [(target, "new\n")]

        with patch.object(builtins, "input", return_value="n"), \
                patch("sys.stdout", io.StringIO()) as output:
            agent.apply_proposal(files)
        self.assertEqual(target.read_text(), "old\n")
        self.assertIn("Nothing was written", output.getvalue())

        with patch.object(builtins, "input", return_value="y"), \
                patch("sys.stdout", io.StringIO()) as output:
            agent.apply_proposal(files)
        self.assertEqual(target.read_text(), "new\n")
        backups = list((self.base / "state/omarchy-chroma/backups").glob("proposal-*"))
        self.assertEqual(len(backups), 1)
        saved = backups[0] / target.relative_to(self.home)
        self.assertEqual(saved.read_text(), "old\n")
        self.assertIn("-old", output.getvalue())
        self.assertIn("+new", output.getvalue())

    def test_apply_proposal_backs_up_same_named_files_separately(self):
        first = self.home / "a/colors.toml"
        second = self.home / "b/colors.toml"
        first.parent.mkdir(parents=True)
        second.parent.mkdir(parents=True)
        first.write_text("A\n")
        second.write_text("B\n")
        with patch.object(builtins, "input", return_value="y"), \
                patch("sys.stdout", io.StringIO()):
            agent.apply_proposal([(first, "new-a\n"), (second, "new-b\n")])
        self.assertEqual(first.read_text(), "new-a\n")
        self.assertEqual(second.read_text(), "new-b\n")
        backup_dir = next((self.base / "state/omarchy-chroma/backups").glob("proposal-*"))
        self.assertEqual((backup_dir / "a/colors.toml").read_text(), "A\n")
        self.assertEqual((backup_dir / "b/colors.toml").read_text(), "B\n")

    def test_apply_proposal_creates_new_files(self):
        target = self.home / ".config/omarchy/themes/new/theme.name"
        with patch.object(builtins, "input", return_value="y"), \
                patch("sys.stdout", io.StringIO()) as output:
            agent.apply_proposal([(target, "new-theme\n")])
        self.assertEqual(target.read_text(), "new-theme\n")
        self.assertIn("+new-theme", output.getvalue())

    def test_handle_proposal_rejects_without_writing(self):
        with patch.object(builtins, "input") as prompt, \
                patch("sys.stdout", io.StringIO()) as output:
            agent.handle_proposal({"kind": "config", "files": [
                {"path": "/etc/passwd", "content": "x"}]})
        prompt.assert_not_called()
        self.assertIn("rejected", output.getvalue())
        self.assertIn("Nothing was written", output.getvalue())

    def test_eof_at_proposal_confirmation_does_not_write(self):
        target = self.home / ".config/x"
        with patch.object(builtins, "input", side_effect=EOFError), \
                patch("sys.stdout", io.StringIO()):
            agent.apply_proposal([(target, "content\n")])
        self.assertFalse(target.exists())

    def test_list_local_models_and_models_flag(self):
        class Runtime(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"data": [{"id": "local-model"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Runtime)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01},
                                  daemon=True)
        thread.start()

        def stop():
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.addCleanup(stop)
        runtime = f"openai-compatible:http://127.0.0.1:{server.server_port}"
        self.assertEqual(agent.list_local_models(runtime), ["local-model"])
        with self.assertRaisesRegex(ValueError, "Unsupported runtime"):
            agent.list_local_models("ollama-lookalike")

        output = io.StringIO()
        with patch.object(agent.sys, "argv", ["chroma-ai-agent.py", "--models"]), \
                patch.object(agent, "detect_runtime", return_value=runtime), \
                patch("sys.stdout", output):
            agent.main()
        self.assertEqual(output.getvalue().strip(), "local-model")


if __name__ == "__main__":
    unittest.main(verbosity=2)
