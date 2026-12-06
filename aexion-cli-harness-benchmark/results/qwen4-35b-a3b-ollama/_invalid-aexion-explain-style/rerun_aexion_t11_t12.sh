#!/bin/bash
# Rerun of AEXION-CLI's two failed tasks (T11 Kanban board, T12 Markdown editor) from the Qwen4 run,
# with exactly the settings of run_qwen4.sh: same server, model, 64K context, 16,384-token reply cap,
# 900 s per web app, AEXION in its interactive REPL. Assumes the private Ollama server (:11500) and
# the usage proxy (:11435) from run_qwen4.sh are still running. Output goes to rerun-aexion/ so the
# original results stay as they were.
# CTX=131072 ./rerun_aexion_t11_t12.sh runs the same two tasks with AEXION's context set to 128K
# (output in rerun-aexion-128k/); nothing else changes.
set -o pipefail
cd "$(dirname "$0")/../.."   # the benchmark root
export PATH=$HOME/.local/bin:/opt/homebrew/bin:$PATH
M=qwen4:latest
CTX=${CTX:-65536}
SUF=$([ "$CTX" = 65536 ] || echo "-$((CTX/1024))k")
OUT=results/qwen4-35b-a3b-ollama/rerun-aexion$SUF
RUN=aexion-cli-rerun$SUF
WS=$HOME/bench-qwen4-ws
TASKS=T11_KANBAN_BOARD,T12_MARKDOWN_EDITOR
mkdir -p "$OUT"

curl -sf http://127.0.0.1:11500/api/version >/dev/null || { echo "Ollama :11500 is not running" >&2; exit 1; }
curl -sf http://127.0.0.1:11435/api/version >/dev/null || { echo "usage proxy :11435 is not running" >&2; exit 1; }

export BENCH_MODEL=$M BENCH_API_BASE=http://127.0.0.1:11435/v1 BENCH_API_KEY=ollama
export BENCH_TASK_TIMEOUT=300 BENCH_HTML_TASK_TIMEOUT=900 BENCH_TOTAL_TIMEOUT=36000
export AXION_PROVIDER=ollama OLLAMA_API_URL=http://127.0.0.1:11435
export BENCH_AEXION_ARGS="--dangerously-skip-approvals" BENCH_AEXION_REPL_SETUP="/model {model};/context $CTX"

OLLAMA_HOST=127.0.0.1:11500 ollama ps
echo "versions: $(axion --version | head -1) | ollama $(curl -s http://127.0.0.1:11500/api/version)"

echo "$RUN" > "$WS/label.txt"
BENCH_ROOT=$WS/$RUN BENCH_LOCAL_LOGS=$PWD/$OUT/logs python3 runner.py --only aexion-cli --tasks $TASKS
echo "" > "$WS/label.txt"

cp "$WS/$RUN/results.json" "$OUT/results.json"
cp "$(ls -t "$WS/$RUN"/reports/report_*.md | head -1)" "$OUT/report.md"
mkdir -p "$OUT/apps"
for t in ${TASKS//,/ }; do
  find "$WS/$RUN/aexion-cli/$t" -name '*.html' -not -path '*/.git/*' 2>/dev/null | while read -r f; do
    cp "$f" "$OUT/apps/${t}.html"; done
done
echo "DONE"
