#!/usr/bin/env bash
# Works on Linux/macOS and on Windows via Git Bash. On Windows you can also just run:
#   python runner.py --self-test
#   python runner.py
set -eo pipefail
cd "$(dirname "$0")"

# Pick a real interpreter (on Windows "python3" is often the Microsoft Store stub)
PY=python3
if ! "$PY" -c "import sys" >/dev/null 2>&1; then PY=python; fi

API_BASE="${BENCH_API_BASE:-http://localhost:8000/v1}"

echo "================================================================="
echo " Coding-agent harness benchmark"
echo "================================================================="

# 1. The judge has no third-party dependencies (stdlib + git only). Nothing to install.

# 2. Validate the judge before spending GPU time
"$PY" runner.py --self-test

# 3. Check the model server
if ! curl -s "$API_BASE/models" > /dev/null; then
    echo "[!] No model endpoint at $API_BASE"
    echo "    vLLM:   vllm serve Qwen/Qwen2.5-Coder-32B-Instruct --gpu-memory-utilization 0.90 --max-model-len 16384 --port 8000"
    echo "    Ollama: ollama serve   then   export BENCH_API_BASE=http://localhost:11434/v1 BENCH_MODEL=qwen2.5-coder:32b"
    exit 1
fi
echo "[+] Model endpoint responding at $API_BASE"

# 4. Run the suite (pass extra args through, e.g. --only aexion-cli)
"$PY" runner.py "$@"
