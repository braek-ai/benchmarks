# Agent Harness Benchmark Suite

Compares coding-agent CLIs (**aexion-cli**, **aider**, **opencode**, **copilot-cli**, **pi**)
on 6 small, automatically judged coding tasks, ideally all driven by the same local model
(default `Qwen/Qwen2.5-Coder-32B-Instruct` served by vLLM on `:8000`).

Runs on Windows, Linux and macOS. Requires Python 3.10+ and git. No pip packages needed.

## Quick start
```bash
python runner.py --self-test               # 1. prove the judge is valid (no model needed)
vllm serve Qwen/Qwen2.5-Coder-32B-Instruct --port 8000 --max-model-len 16384   # 2. model server
python runner.py                           # 3. run every harness found on PATH
python runner.py --only aexion-cli --tasks T01_OFF_BY_ONE   # subset
```
Linux/macOS/Git Bash: `./run_benchmark.sh` runs steps 1 and 3 and checks the endpoint.

## Configuration (environment variables, no file edits needed)
| Var | Default |
|---|---|
| `BENCH_API_BASE` | `http://localhost:8000/v1` (Ollama: `http://localhost:11434/v1`) |
| `BENCH_MODEL` | `Qwen/Qwen2.5-Coder-32B-Instruct` |
| `BENCH_TASK_TIMEOUT` / `BENCH_TOTAL_TIMEOUT` | `90` / `3600` seconds |
| `BENCH_ROOT` | `<system temp>/harness_benchmark_workspace` |
| `BENCH_AEXION_ARGS`, `BENCH_AIDER_ARGS`, ... | override a harness's argv; `{prompt}` is substituted |

## How judging works
For each (harness, task):
1. A fresh workspace is created with the task's starting files and committed to git.
2. The agent CLI runs in that folder with the prompt (stdin closed, hard timeout, the whole process tree is killed on timeout).
3. **Tamper check:** protected `test_*.py` files are compared with the originals. If any
   changed, the run is marked `TAMPERED` (a fail) and the original is restored.
4. **Syntax check:** every `.py` file must parse.
5. **Verification:** the task's test script runs with the harness's own Python interpreter
   (15 s limit). **PASS = exit code 0 AND `PASS` on stdout.**
6. **Model check:** if the agent's output shows it called a model other than `BENCH_MODEL`,
   the result is flagged `*WRONG_MODEL` and the report warns that the comparison is invalid.

The judge is fully deterministic: no LLM grades anything. `--self-test` checks every task
both ways: the unfixed starting files must FAIL and the built-in reference solution must PASS.

## Output
- `results.json`: run metadata, skipped harnesses, and one record per run (status, time, exit code, changed files, models seen, error)
- `reports/report_<timestamp>.md`: summary table, per-task matrix, failures, caveats
- `reports/logs/<harness>/<task>.log`: full agent stdout/stderr and verifier output

## Caveats
- An agent must use the local endpoint for the comparison to be fair. aexion-cli by default
  uses its own configured (cloud) model; point it at the local server before trusting results.
- The argv/env for the other harnesses has not been verified against each tool's `--help`.
- `github-copilot-cli what-the-shell` only suggests shell commands and can't edit files. Expect ~0%.
