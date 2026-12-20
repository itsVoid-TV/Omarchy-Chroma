#!/usr/bin/env python3
"""Omarchy Chroma AI Stylist agent (v2).

Interactive loop: plan -> ask -> dry-run -> apply. Prefers an installed
OpenCode CLI, delegating only after explicit informed consent because
OpenCode's configured provider may be remote. Otherwise uses a verified
local OpenAI-compatible endpoint on loopback (Ollama, LM Studio, or another
local server).
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_FILE = os.path.join(SCRIPT_DIR, "ai-stylist-prompt.md")
DETECT = os.path.join(SCRIPT_DIR, "detect-local-ai.sh")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a local server's redirect to a remote endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Ignore proxy environment variables and refuse redirects on every AI request.
LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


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
    req = urllib.request.Request(
        url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with LOCAL_OPENER.open(req, timeout=120) as r:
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
    req = urllib.request.Request(
        url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with LOCAL_OPENER.open(req, timeout=120) as r:
        obj = json.load(r)
    return obj["message"]["content"]


def call_lmstudio(messages, model):
    url = "http://127.0.0.1:1234/v1/chat/completions"
    data = {"model": model, "messages": messages, "temperature": 0.2}
    req = urllib.request.Request(
        url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with LOCAL_OPENER.open(req, timeout=120) as r:
        obj = json.load(r)
    return obj["choices"][0]["message"]["content"]


def run_commands(commands):
    print("\n--- Proposed commands (dry run) ---")
    for c in commands:
        print("  " + c)
    try:
        ans = input("\nApply these? [y/N] ").strip().lower()
    except EOFError:
        ans = ""
    if ans != "y":
        print("Skipped.")
        return
    for c in commands:
        print(f"$ {c}")
        subprocess.run(c, shell=True)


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


def find_opencode_session(title):
    try:
        result = subprocess.run(
            ["opencode", "session", "list", "--format", "json", "--max-count", "20"],
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if getattr(result, "returncode", 0):
        return ""
    try:
        sessions = json.loads(getattr(result, "stdout", "") or "[]")
    except ValueError:
        return ""
    if not isinstance(sessions, list):
        return ""
    for session in sessions:
        if (isinstance(session, dict) and session.get("title") == title
                and isinstance(session.get("id"), str)):
            return session["id"]
    return ""


def run_opencode(options, message):
    command = ["opencode", "run", "--agent", "plan", *options, "--", message]
    try:
        result = subprocess.run(command)
    except OSError as error:
        print(f"Could not start OpenCode: {error}")
        sys.exit(1)
    code = getattr(result, "returncode", 0)
    if code:
        print(f"OpenCode exited with status {code}.")
        sys.exit(code)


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


def main():
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(2)

    interactive = sys.argv[1] == "--interactive"
    args = sys.argv[2:] if interactive else sys.argv[1:]
    request = " ".join(args).strip()
    if not request and not interactive:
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
        run_opencode(first_options, load_prompt() + "\n\nUser request: " + request)
        session_id = find_opencode_session(session_title) if session_title else ""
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
            run_opencode(["--session", session_id], user_input)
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
            if api_type == "ollama":
                model = pick_ollama_model()
                if not model:
                    print("No Ollama model available. Pull one first: ollama pull qwen2.5-coder:7b")
                    sys.exit(1)
                reply = call_ollama(messages, model)
            elif api_type == "lmstudio":
                model = pick_lmstudio_model()
                if not model:
                    print("No LM Studio model loaded. Load a model in LM Studio first.")
                    sys.exit(1)
                reply = call_lmstudio(messages, model)
            else:
                # Generic OpenAI-compatible endpoint (already verified as loopback)
                try:
                    with LOCAL_OPENER.open(base_url.rstrip("/") + "/v1/models", timeout=5) as r:
                        obj = json.load(r)
                    model = obj["data"][0]["id"] if obj.get("data") else "local"
                except Exception:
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
        except Exception as e:
            print(f"Unexpected error: {e}")
            sys.exit(1)

        print("\n" + reply + "\n")
        messages.append({"role": "assistant", "content": reply})

        # Extract proposed commands if present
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
