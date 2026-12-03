#!/bin/bash
# opencode + pi rerun in interactive mode: each runs its full-screen UI in a pseudo-terminal with the
# task as the first message; the harness's own session store says when the task is finished.
set -o pipefail
cd "$(dirname "$0")/../../.."   # the benchmark root
export PATH=$HOME/.local/bin:/opt/homebrew/bin:$PATH
M=qwen3.8-flash-next-iq3_s
OUT=results/qwen3.8-flash-next-strata/opencode-pi-interactive
mkdir -p $OUT
export BENCH_API_BASE=http://127.0.0.1:8080/v1 BENCH_MODEL=$M
export BENCH_API_KEY=$(strata launch --show-key)
export BENCH_TASK_TIMEOUT=300 BENCH_HTML_TASK_TIMEOUT=900 BENCH_TOTAL_TIMEOUT=25200
export BENCH_ROOT=$HOME/bench-strata-oc-pi-tui-ws BENCH_LOCAL_LOGS=$PWD/$OUT/logs
export BENCH_OPENCODE_TUI=1 BENCH_OPENCODE_ARGS="--standalone --auto --prompt {prompt} {workspace}"
# opencode interactive mode has no --model flag; it uses "model" in opencode.json. --standalone runs a private server in the
# UI process, so stopping the UI at the time limit stops the agent (the shared background service would keep it running).
export BENCH_PI_TUI=1 BENCH_PI_ARGS="--provider strata --model $M --session-dir {session_dir} {prompt}"
export PI_SKIP_VERSION_CHECK=1
echo "versions: opencode $(opencode --version) | pi $(pi --version) | $(strata --version | cut -d'(' -f1)"
python3 runner.py --self-test || exit 1
python3 runner.py --only opencode,pi
rc=$?
cp "$BENCH_ROOT/results.json" "$OUT/results.json"
cp "$(ls -t "$BENCH_ROOT"/reports/report_*.md | head -1)" "$OUT/report.md"
for h in opencode pi; do
  mkdir -p "$OUT/apps/$h"
  for t in T11_KANBAN_BOARD T12_MARKDOWN_EDITOR T13_POMODORO_HABIT T14_INVOICE_GENERATOR; do
    find "$BENCH_ROOT/$h/$t" -name '*.html' -not -path '*/.git/*' 2>/dev/null | while read -r f; do
      cp "$f" "$OUT/apps/$h/${t}.html"; done
  done
done
echo "GATHERED rc=$rc"
