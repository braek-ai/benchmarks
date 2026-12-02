#!/bin/bash
# AEXION-only rerun in interactive mode: drive the REPL in a pseudo-terminal (/model, /context 64k, the task, /exit).
# One-shot `aexion -a` ignores /context and budgets ~16K of input for qwen3 models, so it can't match opencode/pi at 64K.
set -o pipefail
cd ~/aexion-cli-harness-benchmark
export PATH=$HOME/.local/bin:/opt/homebrew/bin:$PATH
M=qwen3.8-flash-next-iq3_s
OUT=results/strata-aexion-interactive
mkdir -p $OUT
export BENCH_API_BASE=http://127.0.0.1:8080/v1 BENCH_MODEL=$M
export BENCH_API_KEY=$(strata launch --show-key)
export BENCH_TASK_TIMEOUT=300 BENCH_HTML_TASK_TIMEOUT=900 BENCH_TOTAL_TIMEOUT=25200
export BENCH_ROOT=$HOME/bench-strata-aexion-repl-ws BENCH_LOCAL_LOGS=$PWD/$OUT/logs
export BENCH_AEXION_ARGS="--dangerously-skip-approvals"
export BENCH_AEXION_REPL_SETUP="/model {model};/context 64k"
echo "versions: $(axion --version | head -1) | $(strata --version | cut -d'(' -f1)"
python3 runner.py --self-test || exit 1
python3 runner.py --only aexion-cli
rc=$?
cp "$BENCH_ROOT/results.json" "$OUT/results.json"
cp "$(ls -t "$BENCH_ROOT"/reports/report_*.md | head -1)" "$OUT/report.md"
mkdir -p "$OUT/html_apps_generated/aexion-cli"
for t in T11_KANBAN_BOARD T12_MARKDOWN_EDITOR T13_POMODORO_HABIT T14_INVOICE_GENERATOR; do
  find "$BENCH_ROOT/aexion-cli/$t" -name '*.html' -not -path '*/.git/*' 2>/dev/null | while read -r f; do
    cp "$f" "$OUT/html_apps_generated/aexion-cli/${t}_aexion-cli_${M}.html"; done
done
echo "GATHERED rc=$rc"
