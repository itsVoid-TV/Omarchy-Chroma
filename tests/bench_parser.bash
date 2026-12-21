#!/usr/bin/env bash
# Parser benchmark. Not a correctness test: it measures classify_line on
# representative buffers so a regression in the tokenizer or span handling is
# visible. Set CHROMA_BENCH_MAX_MS to fail when the total exceeds that budget.
set -uo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
# shellcheck disable=SC1091 # resolved from the repository root
source "$root/config/defaults.bash"
# shellcheck disable=SC1091
source "$root/lib/parser.bash"

now_ms() {
  local value
  value=$(date +%s%N)
  printf '%s' $((value / 1000000))
}

# 1. One long argument: exercises the plain-word fast path.
long_arg='echo '
for ((i = 0; i < 400; i++)); do
  long_arg+='argument-segment-1234567890 '
done

# 2. Many short commands: exercises span ordering and insertion.
commands=''
for ((i = 0; i < 20; i++)); do
  commands+='sudo pacman -Syu firefox && git push --force origin main && docker rm -f box && '
done

# 3. A multi-line heredoc: exercises the heredoc suppression pass.
heredoc=$'cat <<EOF\n'
for ((i = 0; i < 20; i++)); do
  heredoc+=$'rm -rf /tmp/danger\n'
done
heredoc+='EOF'

measure() {
  local label=$1 text=$2 iterations=$3 i start_done start elapsed
  start=$(now_ms)
  for ((i = 0; i < iterations; i++)); do
    chromarchy::classify_line "$text"
  done
  start_done=$(now_ms)
  elapsed=$((start_done - start))
  printf '%-16s %5d buffers  %6d ms  (%d spans last)\n' \
    "$label" "$iterations" "$elapsed" "${#CHROMA_SPAN_START[@]}"
  bench_total=$((bench_total + elapsed))
}

iterations=${CHROMA_BENCH_ITERATIONS:-50}
bench_total=0
printf 'parser benchmark (%d iterations each, bash %s)\n' "$iterations" "${BASH_VERSION%%(*}"
measure 'long-argument' "$long_arg" "$iterations"
measure 'many-commands' "$commands" "$iterations"
measure 'heredoc-body' "$heredoc" "$iterations"
printf 'total: %d ms\n' "$bench_total"

if [[ ${CHROMA_BENCH_MAX_MS:-} ]]; then
  if ((bench_total > CHROMA_BENCH_MAX_MS)); then
    printf 'error: parser benchmark %d ms exceeds the %d ms budget\n' \
      "$bench_total" "$CHROMA_BENCH_MAX_MS" >&2
    exit 1
  fi
  printf 'ok - within the %d ms budget\n' "$CHROMA_BENCH_MAX_MS"
fi
