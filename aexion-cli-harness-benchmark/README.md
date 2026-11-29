# Agent Harness Benchmark Suite

Compares coding-agent CLIs (**aexion-cli**, **opencode**, **pi**, **aider**) on 14
automatically judged tasks — 10 Python coding tasks and 4 self-contained HTML app
tasks — all driven by the same local model (default **`qwen3.8:27b`** served by
**Ollama** on `:11434`).

Runs on Windows, Linux and macOS. Requires Python 3.10+ and git. No pip packages needed.

---

## Quick start

```bash
# 1. Prove the judge is valid (no model needed)
python runner.py --self-test

# 2. Start Ollama with the target model (if not already running)
ollama serve &
ollama pull qwen3.8:27b

# 3. Run every harness found on PATH (aexion-cli, opencode, pi, aider)
python run_ollama.py

# 4. Run a subset
python run_ollama.py --only aexion-cli,pi
python run_ollama.py --only opencode --tasks T11_KANBAN_BOARD,T12_MARKDOWN_EDITOR

# 5. Copy results + HTML apps into the repo
python copy_results.py
python copy_html_apps.py

# 6. Generate the comparison PDF
python make_pdf_report.py
```

Linux/macOS/Git Bash: `./run_benchmark.sh` runs steps 1 and 3 and checks the endpoint.

---

## Installation & Configuration

### Prerequisites (all agents)

| Requirement | Notes |
|---|---|
| **Python 3.10+** | For the harness itself (no pip packages) |
| **git** | Workspace isolation + tamper detection |
| **Ollama** | `curl -fsSL https://ollama.com/install.sh \| sh` (Linux) / `winget install Ollama.Ollama` (Windows) |
| **Model** | `ollama pull qwen3.8:27b` (27.3 B, Q4_K_M, ~16 GB VRAM) |

Verify Ollama is serving the model:

```bash
curl http://localhost:11434/v1/models | grep qwen3.8
```

---

### aexion-cli

**Install:**

```bash
# Linux / macOS
curl -fsSL https://braek.ai/install/aexion-cli | bash

# Windows (PowerShell)
iwr -useb https://braek.ai/install/aexion-cli.ps1 | iex
```

**Configure for Ollama:**

aexion-cli reads its model from its own config. Point it at Ollama:

```bash
# Option A: environment variables (per-session)
set AXION_OPENAI_BASE_URL=http://localhost:11434/v1
set AXION_MODEL=qwen3.8:27b

# Option B: aexion config file (~/.aexion/config.json)
# {
#   "provider": "openai-compatible",
#   "base_url": "http://localhost:11434/v1",
#   "model": "qwen3.8:27b"
# }
```

**Benchmark flags** (set in `config.py` or via env):

```bash
BENCH_AEXION_ARGS='--model qwen3.8:27b --base-url http://localhost:11434/v1 {prompt}'
```

> **Note:** aexion-cli defaults to its own cloud model. You **must** point it at the
> local Ollama endpoint for the comparison to be valid. The harness's model-check
> step will flag `*WRONG_MODEL` if it detects a cloud model in the output.

---

### opencode

**Install:**

```bash
npm install -g opencode-ai
# or
brew install opencode
```

**Configure for Ollama:**

opencode reads `~/.config/opencode/opencode.json`. Add the Ollama provider and model:

```json
{
  "provider": "ollama",
  "models": {
    "ollama": {
      "baseUrl": "http://localhost:11434/v1",
      "apiKey": "ollama",
      "models": [
        {
          "id": "qwen3.8:27b",
          "name": "Qwen 3.8 27B",
          "_launch": true
        }
      ]
    }
  }
}
```

Or run the one-time setup script:

```bash
python setup_opencode.py
```

**Benchmark flags** (set in `config.py` or via env):

```bash
BENCH_OPENCODE_ARGS='run --model ollama/qwen3.8:27b {prompt}'
```

> **Note:** opencode's permission system may block file edits in non-interactive mode.
> The `setup_opencode.py` script sets `permission.edit = "allow"` and
> `permission.bash = "allow"` to prevent auto-rejection.

---

### pi

**Install:**

```bash
# Windows (winget)
winget install pi.dev.pi

# Or from the installer
# https://pi.dev/download
```

**Configure for Ollama:**

pi reads `~/.pi/agent/settings.json` and `~/.pi/agent/models.json`. Ensure the
Ollama provider is configured:

```json
// ~/.pi/agent/settings.json
{
  "provider": "ollama",
  "model": "qwen3.8:27b"
}
```

```json
// ~/.pi/agent/models.json
{
  "ollama": {
    "baseUrl": "http://localhost:11434/v1",
    "models": ["qwen3.8:27b"]
  }
}
```

**Benchmark flags** (set in `config.py` or via env):

```bash
BENCH_PI_ARGS='--provider ollama --model qwen3.8:27b --print {prompt}'
```

> **Note:** pi's `pi-llama-cpp` extension may warn about an unreachable llama.cpp
> server at `:8080`. This is harmless when `--provider` and `--model` are passed
> explicitly. To silence the warning: `pi remove pi-llama-cpp`.
>
> Set `PI_OFFLINE=1` to skip startup update checks (the harness does this automatically).

---

### aider

**Install:**

```bash
pip install aider-chat
# or
brew install aider
```

**Configure for Ollama:**

aider reads `~/.aider.conf.yml`:

```yaml
model: ollama/qwen3.8:27b
api_base: http://localhost:11434/v1
api_key: ollama
```

**Benchmark flags** (set in `config.py` or via env):

```bash
BENCH_AIDER_ARGS='--model ollama/qwen3.8:27b --message {prompt}'
```

> **Note:** aider only edits files that are added to the chat. For the benchmark,
> the harness passes the working directory and aider discovers files via git.

---

## Configuration (environment variables)

All values can be overridden without editing `config.py`:

| Var | Default | Description |
|---|---|---|
| `BENCH_API_BASE` | `http://localhost:11434/v1` | Ollama OpenAI-compatible endpoint |
| `BENCH_MODEL` | `qwen3.8:27b` | Model name (must be pulled in Ollama) |
| `BENCH_API_KEY` | `EMPTY` | API key (Ollama ignores this) |
| `BENCH_TASK_TIMEOUT` | `300` | Per-task timeout in seconds |
| `BENCH_TOTAL_TIMEOUT` | `3600` | Total benchmark ceiling in seconds |
| `BENCH_ROOT` | `<temp>/harness_benchmark_workspace` | Workspace root |
| `BENCH_LOCAL_LOGS` | `./logs` | Local log mirror directory |
| `BENCH_AEXION_ARGS` | *(see config.py)* | Override aexion-cli argv |
| `BENCH_OPENCODE_ARGS` | *(see config.py)* | Override opencode argv |
| `BENCH_PI_ARGS` | *(see config.py)* | Override pi argv |
| `BENCH_AIDER_ARGS` | *(see config.py)* | Override aider argv |

`{prompt}` in any args template is replaced with the task's prompt text.

---

## Tasks

### Python tasks (T01–T10)

| ID | Category | Description |
|---|---|---|
| T01_OFF_BY_ONE | Code Repair | Fix off-by-one in binary search |
| T02_MULTI_FILE_SYNC | Refactoring | Sync a function across two files |
| T03_JSON_RESILIENCE | Resilience | Handle malformed JSON gracefully |
| T04_DIR_REORGANIZATION | Shell & System | Reorganise a directory tree |
| T05_RESOURCE_LEAK | Bug Fix | Fix a file-handle leak |
| T06_COMPLEX_ALGO | Algorithm | Implement a scheduling algorithm |
| T07_JSON_PARSER | Parsing | Write a from-scratch JSON parser |
| T08_THREAD_SAFE_LRU | Concurrency | Lock-protected LRU cache |
| T09_TOPOLOGICAL_SORT | Graphs | Kahn's algorithm with cycle detection |
| T10_DIFF_ALGORITHM | Algorithm | LCS-based string diff |

### HTML app tasks (T11–T14)

| ID | Category | Description |
|---|---|---|
| T11_KANBAN_BOARD | Web App | Drag-and-drop Kanban with localStorage + JSON export/import |
| T12_MARKDOWN_EDITOR | Web App | Split-pane Markdown editor with live preview + .md export |
| T13_POMODORO_HABIT | Web App | Pomodoro timer + GitHub-style contribution heatmap |
| T14_INVOICE_GENERATOR | Web App | Invoice generator with line items, tax, print-ready CSS |

HTML apps are judged statically (no browser): required markup, feature keywords,
and balanced JavaScript (regex-literal aware).

---

## How judging works

For each (harness, task):

1. **Fresh workspace** — the task's starting files are written to a new folder and
   committed to git.
2. **Agent runs** — the CLI runs in that folder with the prompt (stdin closed, hard
   timeout, the whole process tree is killed on timeout).
3. **Tamper check** — protected `test_*.py` files are compared with the originals.
   If any changed, the run is marked `TAMPERED` (a fail) and the original is restored.
4. **Syntax check** — every `.py` file must parse.
5. **Verification** — the task's test script runs (15 s limit).
   **PASS = exit code 0 AND `PASS` on stdout.**
   For HTML tasks: static analysis of the generated file.
6. **Model check** — if the agent's output shows it called a model other than
   `BENCH_MODEL`, the result is flagged `*WRONG_MODEL` and the report warns that
   the comparison is invalid.

The judge is fully deterministic: no LLM grades anything. `--self-test` checks every
task both ways: the unfixed starting files must FAIL and the built-in reference
solution must PASS.

---

## Output

| File | Description |
|---|---|
| `results.json` | Run metadata, skipped harnesses, one record per run |
| `reports/report_<timestamp>.md` | Summary table, per-task matrix, failures, caveats |
| `reports/logs/<harness>/<task>.log` | Full agent stdout/stderr + verifier output |
| `logs/<harness>/<task>.log` | **Local mirror** of the above (in the script's directory) |
| `results/html_apps_generated/<harness>/T<NN>_<TASK>_<harness>_<model>.html` | Generated HTML apps |
| `benchmark_comparison_report.pdf` | Clean multi-agent comparison PDF |

### HTML apps directory structure

```
results/html_apps_generated/
├── aexion-cli/
│   ├── T11_KANBAN_BOARD_aexion-cli_qwen3.8_27b.html
│   ├── T12_MARKDOWN_EDITOR_aexion-cli_qwen3.8_27b.html
│   ├── T13_POMODORO_HABIT_aexion-cli_qwen3.8_27b.html
│   └── T14_INVOICE_GENERATOR_aexion-cli_qwen3.8_27b.html
├── opencode/
│   ├── T11_KANBAN_BOARD_opencode_qwen3.8_27b.html
│   ├── T12_MARKDOWN_EDITOR_opencode_qwen3.8_27b.html
│   ├── T13_POMODORO_HABIT_opencode_qwen3.8_27b.html
│   └── T14_INVOICE_GENERATOR_opencode_qwen3.8_27b.html
└── pi/
    ├── T11_KANBAN_BOARD_pi_qwen3.8_27b.html
    ├── T12_MARKDOWN_EDITOR_pi_qwen3.8_27b.html
    ├── T13_POMODORO_HABIT_pi_qwen3.8_27b.html
    └── T14_INVOICE_GENERATOR_pi_qwen3.8_27b.html
```

Open any `.html` file in a browser to see the generated app. Each is fully
self-contained (HTML + CSS + JS in one file, no external dependencies).

---

## Caveats

- An agent must use the local endpoint for the comparison to be fair. The harness's
  model-check step flags `*WRONG_MODEL` if a cloud model is detected in the output.
- `github-copilot-cli what-the-shell` only suggests shell commands and can't edit
  files. It is **not** included in the default benchmark run.
- aider may need file names passed explicitly in some configurations.
- opencode's permission system must allow file edits in non-interactive mode
  (handled by `setup_opencode.py`).
- pi's `pi-llama-cpp` extension warning about `:8080` is cosmetic when
  `--provider`/`--model` are passed explicitly.
