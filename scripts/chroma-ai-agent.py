#!/usr/bin/env python3
"""Omarchy Chroma AI Stylist agent (v2).

Interactive loop: plan -> ask -> dry-run -> apply. Prefers an installed
OpenCode CLI, delegating only after explicit informed consent because
OpenCode's configured provider may be remote. Otherwise uses a verified
local OpenAI-compatible endpoint on loopback (Ollama, LM Studio, or another
local server).
"""
import difflib
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_FILE = os.path.join(SCRIPT_DIR, "ai-stylist-prompt.md")
DETECT = os.path.join(SCRIPT_DIR, "detect-local-ai.sh")
PALETTE = os.path.join(SCRIPT_DIR, "palette.bash")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
MAX_CHILD_OUTPUT = 64 * 1024
# The Stylist reads OpenCode's NDJSON events, which can be larger than a plain
# command's output but still must be bounded.
OPENCODE_OUTPUT_CAP = 512 * 1024

# Characters that only a shell would interpret. Chroma runs proposed commands
# as argv, never through a shell, so these are refused rather than mangled.
SHELL_META = re.compile(r"[|&;<>()`$*?\[\]{}~\\\n]")
ALLOWED_KINDS = ("theme", "config", "plugin", "snippet")
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_PROPOSAL_FILES = 12
MAX_PROPOSAL_BYTES = 64 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a local server's redirect to a remote endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Ignore proxy environment variables and refuse redirects on every AI request.
LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def env_float(name, fallback, minimum=1.0, maximum=3600.0):
    raw = os.environ.get(name, "").strip()
    if not raw:
        return fallback
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{name} must be a number of seconds.") from None
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum:g} and {maximum:g} seconds.")
    return value


def model_timeout():
    return env_float("CHROMA_AI_TIMEOUT", 120.0)


def command_timeout():
    return env_float("CHROMA_AI_TIMEOUT", 60.0)


def json_mode_enabled():
    return os.environ.get("CHROMA_AI_JSON", "").strip().lower() in ("1", "true", "yes", "on")


def preferred_model():
    return os.environ.get("CHROMA_AI_MODEL", "").strip()


def run_argv(argv, timeout=60.0, extra_env=None, cap=MAX_CHILD_OUTPUT):
    """Run one argv list without a shell, bounded by a timeout and an output cap.

    Returns (exit_code, stdout, stderr). The combined stdout+stderr is limited
    to `cap`, and the whole process group is killed on timeout or overflow.
    """
    env = os.environ.copy()
    env.pop("BASH_ENV", None)
    env.pop("ENV", None)
    env.update(extra_env or {})
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=env, start_new_session=True)
    streams = {process.stdout: bytearray(), process.stderr: bytearray()}
    try:
        deadline = time.monotonic() + timeout
        total = 0
        with selectors.DefaultSelector() as selector:
            for stream in streams:
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise RuntimeError(f"Command timed out after {timeout:g}s.")
                for key, _ in selector.select(remaining):
                    chunk = os.read(key.fd, 16384)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    if total + len(chunk) > cap:
                        raise RuntimeError(
                            f"Command output exceeded the {cap // 1024} KiB limit.")
                    streams[key.fileobj].extend(chunk)
                    total += len(chunk)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError(f"Command timed out after {timeout:g}s.")
        try:
            code = process.wait(timeout=remaining)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(f"Command timed out after {timeout:g}s.") from error
        return (code, bytes(streams[process.stdout]).decode("utf-8", errors="replace"),
                bytes(streams[process.stderr]).decode("utf-8", errors="replace"))
    except Exception:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
        raise
    finally:
        for stream in streams:
            stream.close()


def is_loopback_url(url):
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return False
    return (parsed.scheme in ("http", "https")
            and parsed.hostname in LOCAL_HOSTS
            and parsed.username is None
            and parsed.password is None)


def runtime_preference():
    preference = os.environ.get("CHROMA_AI_RUNTIME", "").strip().lower()
    if preference == "auto":
        return ""
    if preference not in ("", "local", "opencode"):
        raise ValueError(
            f"Invalid CHROMA_AI_RUNTIME value: {preference!r}. "
            "Use 'auto', 'local', or 'opencode' (or leave it unset)."
        )
    return preference


def detect_local_runtime():
    try:
        out = subprocess.check_output([DETECT], stderr=subprocess.DEVNULL, text=True)
        return out.strip()
    except subprocess.CalledProcessError:
        return ""


def detect_runtime():
    preference = runtime_preference()
    if preference == "opencode":
        return "opencode" if shutil.which("opencode") else ""
    if preference == "local":
        return detect_local_runtime()
    if shutil.which("opencode"):
        return "opencode"
    return detect_local_runtime()


def load_prompt():
    try:
        with open(PROMPT_FILE) as f:
            return f.read()
    except FileNotFoundError:
        return "You are the Omarchy Chroma AI Stylist."


def call_openai(base_url, messages, model="local"):
    if not is_loopback_url(base_url):
        raise ValueError("Refusing non-loopback AI endpoint: " + base_url)
    url = base_url.rstrip("/") + "/v1/chat/completions"
    data = {"model": model, "messages": messages, "temperature": 0.2}
    if json_mode_enabled():
        data["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "chroma_proposal",
                                                   "schema": proposal_schema()}}
    req = urllib.request.Request(
        url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with LOCAL_OPENER.open(req, timeout=model_timeout()) as r:
        obj = json.load(r)
    return obj["choices"][0]["message"]["content"]


def pick_ollama_model():
    try:
        with LOCAL_OPENER.open("http://127.0.0.1:11434/api/tags", timeout=5) as r:
            obj = json.load(r)
        models = [m.get("name") for m in obj.get("models", []) if m.get("name")]
        # Prefer coder models
        for pref in ["qwen2.5-coder", "deepseek-coder", "codellama", "llama3.2", "nemotron"]:
            for m in models:
                if pref in m:
                    return m
        return models[0] if models else None
    except Exception:
        return None


def pick_lmstudio_model():
    try:
        with LOCAL_OPENER.open("http://127.0.0.1:1234/v1/models", timeout=5) as r:
            obj = json.load(r)
        models = [m.get("id") for m in obj.get("data", []) if m.get("id")]
        return models[0] if models else None
    except Exception:
        return None


def call_ollama(messages, model):
    url = "http://127.0.0.1:11434/api/chat"
    data = {"model": model, "messages": messages, "stream": False, "options": {"temperature": 0.2}}
    if json_mode_enabled():
        data["format"] = proposal_schema()
    req = urllib.request.Request(
        url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with LOCAL_OPENER.open(req, timeout=model_timeout()) as r:
        obj = json.load(r)
    return obj["message"]["content"]


def call_lmstudio(messages, model):
    url = "http://127.0.0.1:1234/v1/chat/completions"
    data = {"model": model, "messages": messages, "temperature": 0.2}
    if json_mode_enabled():
        data["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "chroma_proposal",
                                                   "schema": proposal_schema()}}
    req = urllib.request.Request(
        url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with LOCAL_OPENER.open(req, timeout=model_timeout()) as r:
        obj = json.load(r)
    return obj["choices"][0]["message"]["content"]


def list_local_models(runtime):
    """List the models a verified loopback runtime currently offers."""
    if runtime == "ollama":
        with LOCAL_OPENER.open("http://127.0.0.1:11434/api/tags", timeout=5) as r:
            return [m.get("name") for m in json.load(r).get("models", []) if m.get("name")]
    if runtime == "lmstudio":
        with LOCAL_OPENER.open("http://127.0.0.1:1234/v1/models", timeout=5) as r:
            return [m.get("id") for m in json.load(r).get("data", []) if m.get("id")]
    if runtime.startswith("openai-compatible:"):
        base_url = runtime.split(":", 1)[1]
        if not is_loopback_url(base_url):
            raise ValueError("Refusing non-loopback AI endpoint: " + base_url)
        with LOCAL_OPENER.open(base_url.rstrip("/") + "/v1/models", timeout=5) as r:
            return [m.get("id") for m in json.load(r).get("data", []) if m.get("id")]
    raise ValueError(f"Unsupported runtime: {runtime}")


def run_commands(commands):
    """Show the proposed commands, then run each one as argv (never a shell)."""
    print("\n--- Proposed commands (dry run; nothing has run yet) ---")
    for command in commands:
        print("  " + command)
    try:
        answer = input("\nRun these commands? [y/N] ").strip().lower()
    except EOFError:
        answer = ""
    if answer != "y":
        print("Skipped.")
        return
    for payload in commands:
        if SHELL_META.search(payload):
            print(f"Skipped (needs a shell; run it yourself): {payload}")
            continue
        try:
            argv = shlex.split(payload)
        except ValueError as error:
            print(f"Skipped (could not parse): {payload}\n  {error}")
            continue
        if not argv:
            continue
        print(f"$ {shlex.join(argv)}")
        try:
            code, output, error_text = run_argv(argv, timeout=command_timeout())
        except (RuntimeError, OSError) as error:
            print(f"  {error}")
            break
        for stream in (output, error_text):
            if stream.strip():
                print(stream.rstrip())
        if code:
            print(f"  exited with status {code}")
            break


def extract_commands(text):
    """Extract commands from a COMMANDS: block in the response."""
    commands = []
    in_cmds = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("COMMANDS:"):
            in_cmds = True
            continue
        if in_cmds:
            if not stripped:
                in_cmds = False
                continue
            if stripped.startswith("- "):
                commands.append(stripped[2:].strip())
            else:
                in_cmds = False
    return commands


# --- Structured file proposals --------------------------------------------
# A local or OpenCode model may answer with a fenced JSON object describing
# whole files. Chroma validates every path and size, shows a diff, keeps a
# backup and only then writes anything after an explicit `y`.

def proposal_schema():
    return {
        "type": "object",
        "properties": {
            "kind": {"type": "string", "enum": list(ALLOWED_KINDS)},
            "summary": {"type": "string"},
            "files": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["path", "content"],
                },
            },
        },
        "required": ["kind", "files"],
    }


def extract_proposal(text):
    """Return the first fenced JSON object that carries a `files` list."""
    for match in re.finditer(r"```(?:json)?[ \t]*\r?\n(.*?)```", text, re.S):
        candidate = match.group(1).strip()
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("files"), list):
            return data
    # Structured mode answers with a bare JSON object.
    stripped = text.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            data = json.loads(stripped)
        except ValueError:
            return None
        if isinstance(data, dict) and isinstance(data.get("files"), list):
            return data
    return None


def resolve_target(path):
    """Resolve a proposal path, refusing anything outside the user's home."""
    if not isinstance(path, str) or not path.strip():
        return None
    try:
        candidate = Path(os.path.expanduser(path.strip()))
    except (OSError, ValueError):
        return None
    if not candidate.is_absolute():
        return None
    if candidate.is_symlink():
        return None
    try:
        resolved = candidate.resolve(strict=False)
    except (OSError, RuntimeError):
        return None
    home = Path.home().resolve()
    if resolved == home or home not in resolved.parents:
        return None
    return resolved


def theme_contrast(content):
    """Run the deterministic Bash contrast engine over a proposed colors.toml.

    Returns a small report dict, or None when the engine is unavailable.
    """
    palette = Path(PALETTE)
    if not palette.is_file():
        return None
    with tempfile.TemporaryDirectory(prefix="chroma-proposal-") as tmp:
        file = Path(tmp) / "colors.toml"
        file.write_text(content, encoding="utf-8")
        try:
            code, output, _stderr = run_argv(["bash", str(palette), str(palette.parent.parent)],
                                             timeout=20.0, extra_env={"CHROMA_THEME_FILE": str(file)})
        except (RuntimeError, OSError):
            return None
    if code:
        return None
    values = output.split("\0")
    if len(values) < 8:
        return None
    return {"source": values[0], "name": values[1], "mode": values[2],
            "background": values[3], "minimum": values[4], "worst": values[5],
            "error": values[6]}


def read_theme_color(content, keys):
    """Return the first #rrggbb value for one of `keys` in a colors.toml body."""
    for line in content.splitlines():
        key, separator, value = line.partition("=")
        if not separator:
            continue
        if key.strip().lower() not in keys:
            continue
        value = value.split("#", 1)[-1].strip().strip("\"'")
        if HEX_COLOR.match("#" + value):
            return "#" + value.lower()
    return ""


def relative_luminance(hex_color):
    channels = []
    for index in (1, 3, 5):
        value = int(hex_color[index:index + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(first, second):
    a, b = relative_luminance(first), relative_luminance(second)
    high, low = max(a, b), min(a, b)
    return (high + 0.05) / (low + 0.05)


def validate_proposal(proposal, minimum=5.5):
    """Validate a proposal. Returns (files, errors, warnings).

    `files` is a list of (Path, content) pairs safe to write.
    """
    errors = []
    warnings = []
    files = []
    if not isinstance(proposal, dict):
        return [], ["The proposal must be a JSON object."], []
    kind = proposal.get("kind")
    if kind not in ALLOWED_KINDS:
        errors.append("kind must be one of: " + ", ".join(ALLOWED_KINDS))
    entries = proposal.get("files")
    if not isinstance(entries, list) or not entries:
        errors.append("files must be a non-empty array.")
        return [], errors, warnings
    if len(entries) > MAX_PROPOSAL_FILES:
        errors.append(f"At most {MAX_PROPOSAL_FILES} files are allowed.")
    for entry in entries:
        if not isinstance(entry, dict):
            errors.append("Every file entry must be an object with path and content.")
            continue
        path = entry.get("path")
        content = entry.get("content")
        if not isinstance(content, str):
            errors.append(f"Missing text content for {path!r}.")
            continue
        if len(content.encode("utf-8")) > MAX_PROPOSAL_BYTES:
            errors.append(f"{path} is larger than 64 KiB.")
            continue
        target = resolve_target(path)
        if target is None:
            errors.append(f"Refusing a path outside your home directory: {path!r}")
            continue
        files.append((target, content))
    if kind == "theme" and not errors:
        colors = [content for target, content in files if target.name == "colors.toml"]
        if not colors:
            errors.append("A theme proposal needs a colors.toml file.")
        else:
            for content in colors:
                if not read_theme_color(content, ("background", "bg", "color0")):
                    errors.append("colors.toml background must be a #rrggbb hex color.")
                    break
                report = theme_contrast(content)
                if report is None:
                    warnings.append("Could not verify the contrast of the proposed theme.")
                elif report["error"]:
                    warnings.append("Theme engine warning: " + report["error"])
                # The Bash engine lifts faint colors at render time; the raw
                # pair here is what the user wrote, so report it honestly.
                background = read_theme_color(content, ("background", "bg", "color0"))
                foreground = read_theme_color(content, ("foreground", "fg", "color7"))
                if background and foreground:
                    ratio = contrast_ratio(background, foreground)
                    if ratio < minimum:
                        warnings.append(
                            f"Raw foreground/background contrast is {ratio:.2f}:1, below the "
                            f"{minimum:g}:1 target; Chroma will lift it at render time.")
    return files, errors, warnings


def format_diff(target, content):
    try:
        old = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        old = ""
    return "".join(difflib.unified_diff(old.splitlines(True), content.splitlines(True),
                                        fromfile=str(target), tofile=str(target), n=2))


def apply_proposal(files):
    """Show a diff, keep a backup, then write files after an explicit `y`."""
    print("\n--- Proposed file changes (dry run; nothing has been written) ---")
    for target, content in files:
        print(f"\n{target}:")
        diff = format_diff(target, content)
        print(diff.rstrip() if diff else "(new file)")
    try:
        answer = input("\nWrite these files? [y/N] ").strip().lower()
    except EOFError:
        answer = ""
    if answer != "y":
        print("Skipped. Nothing was written.")
        return
    runtime = Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local/state"))
    backup_dir = runtime / "omarchy-chroma" / "backups" / f"proposal-{time.time_ns()}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    home = Path.home().resolve()
    # Every target gets a backup that mirrors its path under $HOME, so
    # same-named files in different directories can never clobber each other.
    seen = set()
    for target, content in files:
        try:
            if target.is_symlink():
                print(f"Refused: {target} is a symlink.")
                continue
            if target not in seen and target.is_file():
                try:
                    relative = target.relative_to(home)
                except ValueError:
                    relative = Path(target.name)
                destination = backup_dir / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, destination)
            seen.add(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            print(f"Wrote {target}")
        except OSError as error:
            print(f"Could not write {target}: {error}")
    print(f"Backups: {backup_dir}")


def handle_proposal(proposal):
    """Validate and, after confirmation, apply a structured proposal."""
    files, errors, warnings = validate_proposal(proposal)
    for warning in warnings:
        print("Warning: " + warning)
    if errors:
        print("\nThe proposed changes were rejected:")
        for error in errors:
            print("  - " + error)
        print("Nothing was written.")
        return
    apply_proposal(files)


def confirm_opencode_delegation(interactive):
    print("OpenCode is a CLI agent. Depending on its configuration, OpenCode may send")
    print("Chroma's system prompt and your requests to a remote or cloud model provider.")
    if interactive:
        print("If you continue, follow-up messages in this Stylist session will also be sent")
        print("through OpenCode until you exit.")
        prompt = "Send this session's requests through OpenCode? [y/N] "
    else:
        print("If you continue, Chroma will send this request through OpenCode.")
        prompt = "Send this request through OpenCode? [y/N] "
    try:
        answer = input(prompt).strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes")


def new_session_title():
    return "Chroma AI Stylist " + secrets.token_hex(4)


def parse_opencode_events(stdout):
    """Parse `opencode run --format json` NDJSON into (session_id, text, error).

    Every event carries the session ID, so the Stylist session is identified
    from the run itself instead of a follow-up session list lookup.
    """
    session_id = ""
    parts = []
    error = ""
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if isinstance(event.get("sessionID"), str) and event["sessionID"]:
            session_id = event["sessionID"]
        kind = event.get("type")
        part = event.get("part")
        if kind == "text" and isinstance(part, dict) and isinstance(part.get("text"), str):
            parts.append(part["text"])
        elif kind == "error":
            detail = event.get("error")
            if isinstance(detail, dict) and isinstance(detail.get("message"), str):
                error = detail["message"]
            elif isinstance(detail, str):
                error = detail
    return session_id, "".join(parts), error


def opencode_timeout():
    return env_float("CHROMA_AI_TIMEOUT", 600.0)


def run_opencode(options, message):
    """Delegate one request to OpenCode in JSON mode.

    Returns (session_id, exit_code, error). Output is bounded, the whole
    process group is killed on timeout, and the reply text is printed for the
    user to review; Chroma never executes what OpenCode returns.
    """
    command = ["opencode", "run", "--agent", "plan", "--format", "json", *options, "--", message]
    try:
        code, stdout, _stderr = run_argv(command, timeout=opencode_timeout(), cap=OPENCODE_OUTPUT_CAP)
    except OSError as error:
        print(f"Could not start OpenCode: {error}")
        return "", 1, str(error)
    except RuntimeError as error:
        print(f"OpenCode did not finish: {error} Nothing was applied.")
        return "", 1, str(error)
    session_id, text, error = parse_opencode_events(stdout)
    if text:
        print(text)
    elif not session_id and stdout.strip():
        # An OpenCode build without JSON event output: show the raw reply.
        print(stdout.rstrip())
    if error:
        print(f"OpenCode reported an error: {error}")
    return session_id, code, error


def print_no_runtime(preference):
    if preference == "opencode":
        print("CHROMA_AI_RUNTIME=opencode is set, but no `opencode` executable was found on PATH.\n")
        print("Install/configure OpenCode (https://opencode.ai), or unset CHROMA_AI_RUNTIME")
        print("to use a local runtime.")
        return
    if preference == "local":
        print("No local AI runtime found (CHROMA_AI_RUNTIME=local).\n")
        print("Start Ollama (https://ollama.com) or LM Studio (https://lmstudio.ai) with a model,")
        print("or run an OpenAI-compatible server on 127.0.0.1:8080.")
    else:
        print("No AI runtime found.\n")
        print("Install OpenCode (https://opencode.ai) and configure a model, or start a")
        print("local runtime: Ollama (https://ollama.com), LM Studio (https://lmstudio.ai),")
        print("or an OpenAI-compatible server on 127.0.0.1:8080.")
    print("\nLocal Ollama example:")
    print("  ollama pull qwen2.5-coder:7b")
    print("  ollama serve")


def print_usage():
    print("Usage: chroma-ai \"your styling request\"")
    print("       chroma-ai --interactive [\"initial request\"]")
    print("       chroma-ai --models")
    print("")
    print("Environment: CHROMA_AI_RUNTIME (auto|local|opencode), CHROMA_AI_MODEL,")
    print("CHROMA_AI_TIMEOUT (seconds), CHROMA_AI_JSON=1 for structured proposals.")


def main():
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(2)

    interactive = sys.argv[1] == "--interactive"
    list_models = sys.argv[1] == "--models"
    args = sys.argv[2:] if (interactive or list_models) else sys.argv[1:]
    request = " ".join(args).strip()
    if not request and not interactive and not list_models:
        print_usage()
        sys.exit(2)

    try:
        preference = runtime_preference()
        runtime = detect_runtime()
    except ValueError as error:
        print(error)
        sys.exit(2)
    if not runtime:
        print_no_runtime(preference)
        sys.exit(1)

    if list_models:
        if runtime == "opencode":
            print("opencode is available; model selection is OpenCode's own configuration.")
            return
        try:
            models = list_local_models(runtime)
        except (ValueError, OSError, urllib.error.URLError) as error:
            print(f"Could not list models for {runtime}: {error}")
            sys.exit(1)
        if not models:
            print(f"No models are available from {runtime}.")
            sys.exit(1)
        for name in models:
            print(name)
        return

    if not request:
        try:
            request = input("Your styling request (or 'done' to finish): ").strip()
        except EOFError:
            request = ""
        if request.lower() in ("", "done", "exit", "quit"):
            print("No styling request provided.")
            sys.exit(2)

    if runtime == "opencode":
        print("Omarchy Chroma AI Stylist — runtime: opencode")
        print(f"Request: {request}\n")
        if not confirm_opencode_delegation(interactive):
            print("Cancelled. No request was sent to OpenCode.")
            print("Use a local runtime (Ollama, LM Studio, or a loopback OpenAI-compatible")
            print("server) for local-only processing, or set CHROMA_AI_RUNTIME=local.")
            sys.exit(1)
        session_title = new_session_title() if interactive else ""
        first_options = ["--title", session_title] if session_title else []
        session_id, code, _error = run_opencode(first_options, load_prompt() + "\n\nUser request: " + request)
        if code:
            print(f"OpenCode exited with status {code}.")
            sys.exit(code)
        while interactive:
            if not session_id:
                print("Could not determine this Stylist session ID; not sending follow-up messages.")
                break
            try:
                user_input = input("You (or 'done' to finish): ").strip()
            except EOFError:
                break
            if user_input.lower() in ("done", "exit", "quit", ""):
                break
            _sid, code, _error = run_opencode(["--session", session_id], user_input)
            if code:
                print(f"OpenCode exited with status {code}.")
                break
        return

    if runtime == "ollama":
        base_url = "http://127.0.0.1:11434"
        api_type = "ollama"
    elif runtime == "lmstudio":
        base_url = "http://127.0.0.1:1234"
        api_type = "lmstudio"
    elif runtime.startswith("openai-compatible:"):
        base_url = runtime.split(":", 1)[1]
        api_type = "openai"
        if not is_loopback_url(base_url):
            print(f"Refusing non-loopback AI endpoint: {base_url}")
            sys.exit(1)
    else:
        print(f"Unsupported runtime: {runtime}")
        print("The Chroma Stylist only uses OpenCode or verified loopback AI endpoints.")
        sys.exit(1)

    print(f"Omarchy Chroma AI Stylist — runtime: {runtime}")
    print(f"Request: {request}\n")

    system = load_prompt()
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": request}
    ]

    while True:
        try:
            chosen = preferred_model()
            if api_type == "ollama":
                model = chosen or pick_ollama_model()
                if not model:
                    print("No Ollama model available. Pull one first: ollama pull qwen2.5-coder:7b")
                    sys.exit(1)
                reply = call_ollama(messages, model)
            elif api_type == "lmstudio":
                model = chosen or pick_lmstudio_model()
                if not model:
                    print("No LM Studio model loaded. Load a model in LM Studio first.")
                    sys.exit(1)
                reply = call_lmstudio(messages, model)
            else:
                # Generic OpenAI-compatible endpoint (already verified as loopback)
                model = chosen or "local"
                if not chosen:
                    try:
                        model = list_local_models(runtime)[0]
                    except (ValueError, OSError, urllib.error.URLError, IndexError):
                        model = "local"
                reply = call_openai(base_url, messages, model)
        except urllib.error.HTTPError as e:
            print(f"API error ({e.code}): {e.reason}")
            if e.code == 404:
                print("Check that the endpoint is correct and the model exists.")
            sys.exit(1)
        except urllib.error.URLError as e:
            print(f"Connection error: {e.reason}")
            print(f"Is the server running at {base_url}?")
            sys.exit(1)
        except ValueError as error:
            print(error)
            sys.exit(2)
        except Exception as e:
            print(f"Unexpected error: {e}")
            sys.exit(1)

        print("\n" + reply + "\n")
        messages.append({"role": "assistant", "content": reply})

        # Structured file proposals win over a plain command list. Nothing is
        # written without an explicit `y` in front of a diff.
        proposal = extract_proposal(reply)
        if proposal is not None:
            handle_proposal(proposal)
        else:
            commands = extract_commands(reply)
            if commands:
                run_commands(commands)

        if not interactive:
            break

        try:
            user_input = input("You (or 'done' to finish): ").strip()
        except EOFError:
            break
        if user_input.lower() in ("done", "exit", "quit", ""):
            break
        messages.append({"role": "user", "content": user_input})


if __name__ == "__main__":
    main()
