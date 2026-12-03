#!/bin/bash
# Benchmark aexion-cli, opencode and pi against a Strata server (Qwen3.8-Flash-Next IQ3_S) on this Mac,
# then gather results.json, the report, the logs and the generated HTML apps into this folder.
#
# Run from the benchmark root, kept awake:
#   R=results/qwen3.8-flash-next-strata/one-shot-superseded
#   nohup caffeinate -dimsu $R/run_strata.sh > $R/bench_run.log 2>&1 &
# Needs: `strata launch --preset "IQ3_S 64K"` serving on :8080, and opencode / pi set up with
#        `strata connect opencode --write` and `strata connect pi --write`.
set -o pipefail
cd "$(dirname "$0")/../../.."   # the benchmark root
export PATH=$HOME/.local/bin:/opt/homebrew/bin:$PATH

M=qwen3.8-flash-next-iq3_s
OUT=results/qwen3.8-flash-next-strata/one-shot-superseded
export BENCH_API_BASE=http://127.0.0.1:8080/v1 BENCH_MODEL=$M
export BENCH_API_KEY=$(strata launch --show-key)          # Strata shared on the LAN needs a key on every route
export BENCH_TASK_TIMEOUT=300                              # Python tasks: same limit as the earlier Ollama run
export BENCH_HTML_TASK_TIMEOUT=900                         # HTML app tasks write one large file
export BENCH_TOTAL_TIMEOUT=25200
export BENCH_ROOT=$HOME/bench-strata-ws BENCH_LOCAL_LOGS=$PWD/$OUT/logs
export BENCH_AEXION_ARGS="-a {prompt} --dangerously-skip-approvals -m $M"
export BENCH_OPENCODE_ARGS="run --model strata/$M {prompt}"
export BENCH_PI_ARGS="--provider strata --model $M --print {prompt}"
export PI_SKIP_VERSION_CHECK=1

echo "versions: $(axion --version | head -1) | opencode $(opencode --version) | pi $(pi --version) | $(strata --version | cut -d'(' -f1)"
python3 runner.py --self-test || exit 1
python3 runner.py --only aexion-cli,opencode,pi
rc=$?

# Gather: results.json, the newest report, and each harness's HTML app (T11-T14).
cp "$BENCH_ROOT/results.json" "$OUT/results.json"
cp "$(ls -t "$BENCH_ROOT"/reports/report_*.md | head -1)" "$OUT/report.md"
for h in aexion-cli opencode pi; do
  mkdir -p "$OUT/apps/$h"
  for t in T11_KANBAN_BOARD T12_MARKDOWN_EDITOR T13_POMODORO_HABIT T14_INVOICE_GENERATOR; do
    find "$BENCH_ROOT/$h/$t" -name '*.html' -not -path '*/.git/*' 2>/dev/null | while read -r f; do
      cp "$f" "$OUT/apps/$h/${t}.html"
    done
  done
done
echo "GATHERED rc=$rc"
