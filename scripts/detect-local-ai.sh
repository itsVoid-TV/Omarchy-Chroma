#!/usr/bin/env bash
# Detect a locally running AI runtime for the Omarchy Chroma Stylist.
# Only loopback HTTP endpoints are detected. Cloud-capable CLI agents
# (OpenCode, Codex, Claude Code, Antigravity) are intentionally not treated
# as local runtimes. Only the three loopback APIs below are checked.
# Prints the first available runtime on stdout and exits 0, or exits 1 if none.
# Output format: ollama | lmstudio | openai-compatible:http://127.0.0.1:8080
set -euo pipefail

has_local_model() {
  local url=$1 key=$2 body
  body=$(curl --noproxy '*' -fsS --max-time 2 --max-filesize 65536 "$url" 2>/dev/null) || return 1
  python3 -c 'import json, sys
try:
    models = json.load(sys.stdin).get(sys.argv[1], [])
    valid = isinstance(models, list) and any(isinstance(model, dict) and isinstance(model.get(sys.argv[2]), str) and model[sys.argv[2]] for model in models)
except (ValueError, AttributeError):
    valid = False
sys.exit(0 if valid else 1)' "${key%%:*}" "${key#*:}" <<<"$body"
}

# Ollama - local API with at least one model
if has_local_model "http://127.0.0.1:11434/api/tags" 'models:name'; then
  printf 'ollama\n'
  exit 0
fi

# LM Studio - local OpenAI-compatible API with at least one model
if has_local_model "http://127.0.0.1:1234/v1/models" 'data:id'; then
  printf 'lmstudio\n'
  exit 0
fi

# Generic OpenAI-compatible endpoint on loopback
if has_local_model "http://127.0.0.1:8080/v1/models" 'data:id'; then
  printf 'openai-compatible:http://127.0.0.1:8080\n'
  exit 0
fi

exit 1
