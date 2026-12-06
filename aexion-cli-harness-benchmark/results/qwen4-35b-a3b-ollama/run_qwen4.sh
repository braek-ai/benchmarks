#!/bin/bash
# qwen4:latest (Qwen4 35B-A3B) on Ollama: the 14-task suite with AEXION-CLI, opencode and pi, each in
# its interactive interface, with the same settings as the Flash-Next run: 64K context and a
# 16,384-token reply cap for all three, 300 s per Python task and 900 s per web app.
# A private Ollama server (one request at a time) and the usage proxy record tokens per harness.
# NOTE: AEXION-CLI's run from this script used its saved `explain` style and is invalid
# (_invalid-aexion-explain-style/); AEXION-CLI's result comes from run_aexion_code_128k.sh.
set -o pipefail
cd "$(dirname "$0")/../.."   # the benchmark root
export PATH=$HOME/.local/bin:/opt/homebrew/bin:$PATH
M=qwen4:latest
CTX=65536
OUT=results/qwen4-35b-a3b-ollama
WS=$HOME/bench-qwen4-ws
mkdir -p "$OUT" "$WS"

if strata launch --status 2>/dev/null | grep -q ready; then
  echo "Strata is serving a model; stop it first." >&2; exit 1
fi

# Private Ollama server and the usage proxy in front of it.
if ! curl -sf http://127.0.0.1:11500/api/version >/dev/null; then
  OLLAMA_HOST=127.0.0.1:11500 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_KEEP_ALIVE=-1 \
  OLLAMA_CONTEXT_LENGTH=$CTX nohup /opt/homebrew/opt/ollama/bin/ollama serve > "$WS/ollama.log" 2>&1 &
  for i in $(seq 1 30); do curl -sf http://127.0.0.1:11500/api/version >/dev/null && break; sleep 1; done
fi
if ! curl -sf http://127.0.0.1:11435/api/version >/dev/null; then
  nohup python3 tools/usage_proxy.py --listen 127.0.0.1:11435 --upstream http://127.0.0.1:11500 \
    --log "$OUT/usage.jsonl" --label-file "$WS/label.txt" > "$WS/proxy.log" 2>&1 &
  sleep 2
fi

# opencode and pi read private config dirs pointing at the proxy (64K context, 16,384-token replies);
# the user's own configs are not read or changed.
python3 - "$WS/_config" "$M" "$CTX" <<'PY'
import json, sys, pathlib
cfg, model, ctx = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
proxy, out_cap = "http://127.0.0.1:11435", 16384
oc = cfg / "xdg" / "opencode"; oc.mkdir(parents=True, exist_ok=True)
(oc / "opencode.json").write_text(json.dumps({
    "$schema": "https://opencode.ai/config.json", "share": "disabled", "autoupdate": False,
    "model": f"benchollama/{model}",
    "providers": {"benchollama": {
        "package": "@opencode/ai/providers/openai-compatible", "name": "Ollama via usage proxy",
        "settings": {"baseURL": f"{proxy}/v1", "apiKey": "ollama"},
        "models": {model: {"name": model, "type": "chat",
                           "capabilities": {"tools": True, "input": ["text"], "output": ["text"], "reasoning": {"supported": True}},
                           "compatibility": {"reasoningField": "reasoning"},
                           "limit": {"context": ctx, "input": ctx - out_cap, "output": out_cap}}}}}}, indent=2))
pi = cfg / "pi"; pi.mkdir(parents=True, exist_ok=True)
(pi / "models.json").write_text(json.dumps({"providers": {"benchollama": {
    "baseUrl": f"{proxy}/v1", "api": "openai-completions", "apiKey": "ollama",
    "compat": {"supportsDeveloperRole": False, "supportsReasoningEffort": False},
    "models": [{"id": model, "name": model, "reasoning": True, "input": ["text"], "contextWindow": ctx, "maxTokens": out_cap,
                "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0}}]}}}, indent=2))
(pi / "settings.json").write_text(json.dumps({"defaultProvider": "benchollama", "defaultModel": model}, indent=2))
PY
export XDG_CONFIG_HOME=$WS/_config/xdg PI_CODING_AGENT_DIR=$WS/_config/pi PI_SKIP_VERSION_CHECK=1

export BENCH_MODEL=$M BENCH_API_BASE=http://127.0.0.1:11435/v1 BENCH_API_KEY=ollama
export BENCH_TASK_TIMEOUT=300 BENCH_HTML_TASK_TIMEOUT=900 BENCH_TOTAL_TIMEOUT=36000
export AXION_PROVIDER=ollama OLLAMA_API_URL=http://127.0.0.1:11435
export BENCH_AEXION_ARGS="--dangerously-skip-approvals" BENCH_AEXION_REPL_SETUP="/model {model};/context $CTX"
export BENCH_OPENCODE_TUI=1 BENCH_OPENCODE_ARGS="--standalone --auto --prompt {prompt} {workspace}"
export BENCH_PI_TUI=1 BENCH_PI_ARGS="--provider benchollama --model $M --session-dir {session_dir} {prompt}"

# Load the model at the full context and record versions.
echo "" > "$WS/label.txt"
curl -s http://127.0.0.1:11435/api/generate -d "{\"model\":\"$M\",\"prompt\":\"hi\",\"stream\":false,\"options\":{\"num_ctx\":$CTX,\"num_predict\":1}}" >/dev/null
OLLAMA_HOST=127.0.0.1:11500 ollama ps
echo "versions: $(axion --version | head -1) | opencode $(opencode --version) | pi $(pi --version) | ollama $(curl -s http://127.0.0.1:11500/api/version)"
python3 runner.py --self-test || exit 1

for h in aexion-cli opencode pi; do
  echo "$h" > "$WS/label.txt"
  BENCH_ROOT=$WS/$h BENCH_LOCAL_LOGS=$PWD/$OUT/logs python3 runner.py --only $h
  cp "$WS/$h/results.json" "$OUT/results_$h.json"
  cp "$(ls -t "$WS/$h"/reports/report_*.md | head -1)" "$OUT/report_$h.md"
  mkdir -p "$OUT/apps/$h"
  for t in T11_KANBAN_BOARD T12_MARKDOWN_EDITOR T13_POMODORO_HABIT T14_INVOICE_GENERATOR; do
    find "$WS/$h/$h/$t" -name '*.html' -not -path '*/.git/*' 2>/dev/null | while read -r f; do
      cp "$f" "$OUT/apps/$h/${t}.html"; done
  done
done
echo "" > "$WS/label.txt"

# One results.json for the three harnesses.
python3 - "$OUT" <<'PY'
import json, sys, pathlib
out = pathlib.Path(sys.argv[1])
merged = {"meta": {}, "skipped": [], "results": []}
for h in ("aexion-cli", "opencode", "pi"):
    p = out / f"results_{h}.json"
    if p.exists():
        d = json.loads(p.read_text())
        merged["meta"][h] = d.get("meta")
        merged["skipped"] += d.get("skipped", [])
        merged["results"] += d.get("results", [])
(out / "results.json").write_text(json.dumps(merged, indent=2))
print("merged", len(merged["results"]), "records")
PY
echo "DONE"
