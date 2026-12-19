#!/usr/bin/env python3
"""Omarchy Chroma AI Stylist agent (v2).

Interactive loop: plan -> ask -> dry-run -> apply, using a verified local
OpenAI-compatible endpoint on loopback (Ollama, LM Studio, or another local
server). Cloud-capable CLI agents are never invoked by this helper.
"""
import json
import os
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


def detect_runtime():
    try:
        out = subprocess.check_output([DETECT], stderr=subprocess.DEVNULL, text=True)
        return out.strip()
    except subprocess.CalledProcessError:
        return ""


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

    runtime = detect_runtime()
    if not runtime:
        print("No local AI runtime found.\n")
        print("Start Ollama (https://ollama.com) or LM Studio (https://lmstudio.ai) with a model,")
        print("or configure a local OpenAI-compatible server on 127.0.0.1:8080.")
        print("\nOllama example:")
        print("  ollama pull qwen2.5-coder:7b")
        print("  ollama serve")
        sys.exit(1)

    if not request:
        try:
            request = input("Your styling request (or 'done' to finish): ").strip()
        except EOFError:
            request = ""
        if request.lower() in ("", "done", "exit", "quit"):
            print("No styling request provided.")
            sys.exit(2)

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
        print("The Chroma Stylist only uses verified loopback AI endpoints.")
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
