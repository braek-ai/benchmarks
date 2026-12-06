#!/bin/bash
# AEXION-CLI only, all 14 tasks, qwen4:latest on the private Ollama server, with two changes from
# run_qwen4.sh: AEXION's conversation style is set to `code` (temperature 0.2 in agent mode; the
# original runs used the saved `explain` style, temperature 0.5) and its context to 128K, with the
# Ollama server also set to 131,072. Everything else is unchanged: AEXION's interactive REPL,
# --dangerously-skip-approvals, 300 s per Python task, 900 s per web app, the benchmark's own prompts.
# Assumes the usage proxy (:11435) from run_qwen4.sh is running.
set -o pipefail
cd "$(dirname "$0")/../.."   # the benchmark root
export PATH=$HOME/.local/bin:/opt/homebrew/bin:$PATH
M=qwen4:latest
CTX=131072
OUT=results/qwen4-35b-a3b-ollama/aexion-code-128k
RUN=aexion-cli-code128k
WS=$HOME/bench-qwen4-ws
mkdir -p "$OUT"

# Private Ollama server at 128K (restarted if it is running with another context length).
if ! curl -s http://127.0.0.1:11500/api/ps | grep -q "\"context_length\":$CTX"; then
  P=$(lsof -nP -iTCP:11500 -sTCP:LISTEN -t); [ -n "$P" ] && kill $P && sleep 5
  OLLAMA_HOST=127.0.0.1:11500 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_KEEP_ALIVE=-1 \
  OLLAMA_CONTEXT_LENGTH=$CTX nohup /opt/homebrew/opt/ollama/bin/ollama serve > "$WS/ollama-128k.log" 2>&1 &
  for i in $(seq 1 30); do curl -sf http://127.0.0.1:11500/api/version >/dev/null && break; sleep 1; done
  curl -s http://127.0.0.1:11500/api/generate -d "{\"model\":\"$M\",\"prompt\":\"hi\",\"stream\":false,\"options\":{\"num_ctx\":$CTX,\"num_predict\":1}}" >/dev/null
fi
curl -sf http://127.0.0.1:11435/api/version >/dev/null || { echo "usage proxy :11435 is not running" >&2; exit 1; }

export BENCH_MODEL=$M BENCH_API_BASE=http://127.0.0.1:11435/v1 BENCH_API_KEY=ollama
export BENCH_TASK_TIMEOUT=300 BENCH_HTML_TASK_TIMEOUT=900 BENCH_TOTAL_TIMEOUT=36000
export AXION_PROVIDER=ollama OLLAMA_API_URL=http://127.0.0.1:11435
export BENCH_AEXION_ARGS="--dangerously-skip-approvals" BENCH_AEXION_REPL_SETUP="/model {model};/context $CTX;/style code"

OLLAMA_HOST=127.0.0.1:11500 ollama ps
echo "versions: $(axion --version | head -1) | ollama $(curl -s http://127.0.0.1:11500/api/version)"
python3 runner.py --self-test || exit 1

echo "$RUN" > "$WS/label.txt"
BENCH_ROOT=$WS/$RUN BENCH_LOCAL_LOGS=$PWD/$OUT/logs python3 runner.py --only aexion-cli
echo "" > "$WS/label.txt"

cp "$WS/$RUN/results.json" "$OUT/results.json"
cp "$(ls -t "$WS/$RUN"/reports/report_*.md | head -1)" "$OUT/report.md"
mkdir -p "$OUT/apps"
for t in T11_KANBAN_BOARD T12_MARKDOWN_EDITOR T13_POMODORO_HABIT T14_INVOICE_GENERATOR; do
  find "$WS/$RUN/aexion-cli/$t" -name '*.html' -not -path '*/.git/*' 2>/dev/null | while read -r f; do
    cp "$f" "$OUT/apps/${t}.html"; done
done
grep "\"$RUN\"" results/qwen4-35b-a3b-ollama/usage.jsonl > "$OUT/usage.jsonl"
echo "DONE"
