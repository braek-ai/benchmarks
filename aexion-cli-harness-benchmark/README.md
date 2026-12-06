# AEXION-CLI harness benchmark

Coding agents are usually compared on different models, which says more about the models than the agents. This benchmark holds the model fixed. It runs three coding-agent CLIs (**AEXION-CLI**, **opencode** and **pi**) on the same local model, with the same 14 tasks and the same limits. It judges every result automatically, then reviews the web apps the agents built, blind, in a real browser.

**Full report:** [`results/benchmark_comparison_report_strata.pdf`](results/benchmark_comparison_report_strata.pdf) (28 pages, three models, with a screenshot of every web app).

## Results

Three local models, three harnesses, 14 tasks each.

| | AEXION-CLI | opencode | pi |
|---|---|---|---|
| **Tasks passed** | | | |
| Qwen3.8-Flash-Next, Strata, interactive, 64K | **14/14** | 13/14 | 12/14 |
| qwen3.8:27b, Ollama, one-shot | **14/14** | 10/14 | 11/14 |
| Qwen4 35B-A3B, Ollama, interactive, 64K (AEXION-CLI 128K) | **14/14** | **14/14** | **14/14** |
| All 42 | **42/42** | 37/42 | 37/42 |
| **Web-app quality**, blind browser review, average out of 100 | | | |
| Qwen3.8-Flash-Next | 86 | 60 | **92** |
| qwen3.8:27b | **90** | 41 | 48 |
| Qwen4 35B-A3B | 87 | **90** | 76 |
| All 12 apps | **88** | 64 | 72 |
| **Average time per task** | | | |
| Qwen3.8-Flash-Next | 298 s | 235 s | **216 s** |
| qwen3.8:27b | 78 s | 97 s | **75 s** |
| Qwen4 35B-A3B | 123 s | 117 s | **31 s** |

What this shows:

- **AEXION-CLI was the most reliable:** it passed all 14 tasks on all three models (42/42). opencode and pi passed 37/42 each.
- **No harness made the best web apps on every model.** The best averages came from pi on Flash-Next, AEXION-CLI on qwen3.8:27b and opencode on Qwen4 (90, with AEXION-CLI at 87: AEXION-CLI made the best Kanban board and tied opencode on the Pomodoro tracker). Averaged over all 12 apps, AEXION-CLI is ahead (88), then pi (72) and opencode (64).
- **On Qwen4, pi was about 4× faster** than the other two (7 minutes for all 14 tasks, against 27 for opencode and 29 for AEXION-CLI) and used far fewer input tokens (175K, against 1.07M for opencode and 1.40M for AEXION-CLI, measured for every request).
- **AEXION-CLI's first Qwen4 run is invalid and was replaced.** It ran with AEXION's saved `explain` style (temperature 0.5) instead of `code` (0.2) and passed 12/14. The rerun used `/style code` and a 128K context; no prompt from any harness passed 36K, so the larger context was not used. The first run is kept in [`results/qwen4-35b-a3b-ollama/_invalid-aexion-explain-style/`](results/qwen4-35b-a3b-ollama/_invalid-aexion-explain-style).
- **On qwen3.8:27b, AEXION-CLI built clearly better web apps** (first on all four). Several opencode and pi apps look finished but don't work.

Each harness ran once per model, and the model runs differ in more than the model (server, hardware and, for qwen3.8:27b, mode and time limits). Compare the harnesses within a model. The [limits](#limits) section has more.

## Repository layout

```
├── runner.py            runs the benchmark and writes results.json and a Markdown report
├── config.py            server, model, time limits and how each harness is started (all overridable by env vars)
├── adapters.py          starts each harness: one-shot, or driving its interactive interface in a pseudo-terminal
├── evaluator.py         prepares each workspace, checks for tampering, runs the verifiers
├── tasks.py             the 10 Python tasks: starting files, prompt, verifier, reference solution
├── html_tasks.py        the 4 web-app tasks
├── run_ollama.py        shortcut for a local Ollama server
├── run_benchmark.sh     self-test, endpoint check, then run (Linux, macOS, Git Bash)
├── tools/
│   ├── make_strata_report.py   builds results/benchmark_comparison_report_strata.pdf (needs Chrome)
│   ├── make_pdf_report.py      a simple pass/fail PDF for any one run (needs reportlab)
│   ├── setup_opencode.py       sets opencode's model and permissions for an Ollama run
│   ├── probe_ollama.py         lists the models an Ollama server is serving
│   └── usage_proxy.py          logs every model request (tokens in and out) between a harness and the server
└── results/
    ├── benchmark_comparison_report_strata.pdf
    ├── qwen3.8-flash-next-strata/   interactive runs, web-app review, and the superseded one-shot run
    ├── qwen3.8-27b-ollama/          one-shot run and its web-app review
    └── qwen4-35b-a3b-ollama/        interactive run, its web-app review, and tokens for every request
```

[`results/README.md`](results/README.md) explains what's in each run folder.

## Tasks

| ID | Category | What the agent has to do |
|---|---|---|
| T01_OFF_BY_ONE | Code repair | Fix an off-by-one bug in a binary search |
| T02_MULTI_FILE_SYNC | Refactoring | Add a parameter to a function and update its caller in another file |
| T03_JSON_RESILIENCE | Resilience | Make a config parser return `{}` on malformed JSON instead of crashing |
| T04_DIR_REORGANIZATION | Shell and system | Move every `.txt` file into a new `docs/` folder and leave the rest |
| T05_RESOURCE_LEAK | Bug fix | Fix a file-handle leak with a context manager |
| T06_COMPLEX_ALGO | Algorithm | Fibonacci in O(log n) by fast doubling |
| T07_JSON_PARSER | Parsing | Write a JSON parser from scratch |
| T08_THREADSAFE_LRU | Concurrency | Build a thread-safe LRU cache |
| T09_TOPOLOGICAL_SORT | Graphs | Topological sort with cycle detection |
| T10_DIFF_ALGO | Algorithm | String diff as a list of keep, insert and delete operations |
| T11_KANBAN_BOARD | Web app | Kanban board: drag and drop, saved in the browser, JSON export and import |
| T12_MARKDOWN_EDITOR | Web app | Split-pane Markdown editor with live preview, word count and .md download |
| T13_POMODORO_HABIT | Web app | Pomodoro timer and habit tracker with a 91-day heatmap |
| T14_INVOICE_GENERATOR | Web app | Invoice generator with line items, tax and a print layout |

The exact prompts are in [`tasks.py`](tasks.py) and [`html_tasks.py`](html_tasks.py). Each web app must be a single self-contained HTML file.

## How results are judged

For each harness and task:

1. **Fresh workspace.** The task's starting files are written to a new folder and committed to git.
2. **The agent runs** in that folder with the task as its prompt. At the time limit the whole process tree is killed.
3. **Tamper check.** If the agent changed a protected test file, the run fails as `TAMPERED` and the original is restored.
4. **Syntax check.** Every `.py` file must parse.
5. **Verification.** The task's test script must exit 0 and print `PASS`. For the web apps, the file must contain the required features as keywords and its JavaScript brackets must balance.
6. **Model check.** If the agent's output shows a different model from the one under test, the result is flagged `*WRONG_MODEL`.

No language model grades anything here. `python runner.py --self-test` proves each verifier both ways: the untouched starting files must fail, and a reference solution must pass.

**The web-app judge only checks keywords, so it can't tell a working app from a broken one.** It passed one app whose script doesn't compile and failed two that work. So the 24 web apps were also reviewed blind, by actually using them:

- each task's three apps were renamed A, B and C in a random order, with no harness or model names left in the code
- one reviewer per task (Claude Opus 5.5) wrote one Puppeteer script and ran it on all three apps in headless Chrome, testing typing, drag and drop, reload and persistence, export and import, timers with a fake clock, printing and XSS attempts
- scores out of 100 (functionality 50, robustness 20, UI 20, code 10) were fixed before the mapping was revealed

Each model's `quality-review/` folder has the scores, the evidence behind every deduction, the blind mapping and screenshots.

## Running the benchmark

You need Python 3.10 or newer and git. The harness itself needs no pip packages. You also need an OpenAI-compatible model server and the agents you want to test.

```bash
# 1. Check the judge (no model or agent needed)
python runner.py --self-test

# 2a. Against a local Ollama server
ollama pull qwen3.8:27b
python run_ollama.py --only aexion-cli,opencode,pi

# 2b. Against any OpenAI-compatible server
export BENCH_API_BASE=http://127.0.0.1:8080/v1 BENCH_MODEL=<model id> BENCH_API_KEY=<key>
python runner.py --only aexion-cli,opencode,pi

# Run a subset of tasks
python runner.py --only pi --tasks T11_KANBAN_BOARD,T12_MARKDOWN_EDITOR
```

Each run writes `results.json` and `reports/report_<timestamp>.md` under `BENCH_ROOT`, plus a log per task under `reports/logs/` and in `./logs/`. Each agent's workspace stays in `BENCH_ROOT/<harness>/<task>/`, which is where its web apps are.

### Interactive mode (used for the fair comparison)

By default each harness runs once with the task on its command line (one-shot mode). One-shot modes don't always behave like the interactive tool people use. AEXION-CLI's one-shot mode, for example, budgets only about 16K of input for qwen3 models. The Flash-Next results therefore drive each harness's interactive interface in a pseudo-terminal. This needs Linux or macOS.

| Harness | Switch it on with |
|---|---|
| AEXION-CLI | `BENCH_AEXION_REPL_SETUP='/model {model};/context 64k'` and `BENCH_AEXION_ARGS='--dangerously-skip-approvals'` |
| opencode | `BENCH_OPENCODE_TUI=1` and `BENCH_OPENCODE_ARGS='--standalone --auto --prompt {prompt} {workspace}'` |
| pi | `BENCH_PI_TUI=1` and `BENCH_PI_ARGS='--provider <provider> --model <model> --session-dir {session_dir} {prompt}'` |

The exact scripts used are [`run_aexion_repl.sh`](results/qwen3.8-flash-next-strata/aexion-interactive/run_aexion_repl.sh) and [`run_oc_pi_tui.sh`](results/qwen3.8-flash-next-strata/opencode-pi-interactive/run_oc_pi_tui.sh). Each script finds the benchmark folder itself. Keep `--standalone` for opencode: without it, opencode's background service keeps working after the time limit and competes with the next task for the model.

### Installing and connecting the harnesses

| Harness | Install | Point it at your model server |
|---|---|---|
| AEXION-CLI | `curl -fsSL https://braek.ai/install/aexion-cli \| bash` (Linux, macOS)<br>`iwr -useb https://braek.ai/install/aexion-cli.ps1 \| iex` (Windows) | The benchmark sets `AXION_OPENAI_BASE_URL` and `AXION_MODEL` from `BENCH_API_BASE` and `BENCH_MODEL`. For any OpenAI-compatible server you can also set it once in the REPL: `/provider llamacpp <URL>` (run `axion logout` first if you're signed in to an AEXION account) |
| opencode | `npm install -g opencode-ai` or `brew install opencode` | Add a provider to `~/.config/opencode/opencode.json` (example below). With Strata: `strata connect opencode --write` |
| pi | `npm install -g @earendil-works/pi-coding-agent` | Add a provider to `~/.pi/agent/models.json` (example below). With Strata: `strata connect pi --write` |
| aider (optional) | `pip install aider-chat` | Set from `BENCH_API_BASE` automatically. Not part of the published runs |

opencode, Ollama provider:

```json
{
  "provider": {
    "ollama": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Ollama (local)",
      "options": { "baseURL": "http://localhost:11434/v1" },
      "models": { "qwen3.8:27b": { "name": "qwen3.8:27b" } }
    }
  }
}
```

pi, Ollama provider:

```json
{
  "providers": {
    "ollama": {
      "baseUrl": "http://localhost:11434/v1",
      "api": "openai-completions",
      "apiKey": "ollama",
      "models": [{ "id": "qwen3.8:27b", "contextWindow": 65536, "maxTokens": 16384 }]
    }
  }
}
```

For a fair comparison, give every harness the same context window and reply cap, and check each log to confirm that they were applied.

### Settings

Every setting can be changed with an environment variable. The defaults are in [`config.py`](config.py), and `run_ollama.py` changes the first four for Ollama.

| Variable | Default | Meaning |
|---|---|---|
| `BENCH_API_BASE` | `http://localhost:8000/v1` | The model server's OpenAI-compatible URL |
| `BENCH_MODEL` | `Qwen/Qwen2.5-Coder-32B-Instruct` | The model id to use |
| `BENCH_API_KEY` | `EMPTY` | Sent as a Bearer token if set |
| `BENCH_TASK_TIMEOUT` | `90` | Seconds per task |
| `BENCH_HTML_TASK_TIMEOUT` | same as `BENCH_TASK_TIMEOUT` | Seconds per web-app task (T11–T14) |
| `BENCH_TOTAL_TIMEOUT` | `3600` | Ceiling for the whole run, in seconds |
| `BENCH_ROOT` | `<temp>/harness_benchmark_workspace` | Where workspaces, results and reports go |
| `BENCH_LOCAL_LOGS` | `./logs` | A second copy of the per-task logs |
| `BENCH_AEXION_BIN` | `axion` | The AEXION-CLI executable |
| `BENCH_AEXION_ARGS`, `BENCH_OPENCODE_ARGS`, `BENCH_PI_ARGS`, `BENCH_AIDER_ARGS` | see `config.py` | Each harness's command-line arguments |
| `BENCH_AEXION_REPL_SETUP`, `BENCH_OPENCODE_TUI`, `BENCH_PI_TUI` | off | Interactive mode, see above |

In argument templates, `{prompt}` becomes the task, `{workspace}` the task folder, `{session_dir}` a fresh session folder and `{model}` the model id.

## Rebuilding the report

```bash
python tools/make_strata_report.py                # results/benchmark_comparison_report_strata.pdf, needs Chrome or Edge
python tools/make_pdf_report.py --results <results.json> --out report.pdf   # simple PDF for one run, needs reportlab
```

## Limits

- **One run per harness per model.** Agents vary from run to run. Close scores, such as 95 against 94 on the Flash-Next Kanban board, could flip on a rerun. Gaps such as 90 against 41–48 on qwen3.8:27b are much less likely to.
- **The model runs aren't a model comparison.** They differ in server and hardware, and the qwen3.8:27b run also in mode and time limits. It had looser controls too: context and reply limits weren't recorded, and the web apps had only 300 s.
- **One reviewer per task.** The web-app review was blind and every deduction cites a test or a line of code, but it's one model's judgement.
- **Sampling follows each harness.** On Flash-Next, AEXION-CLI sends temperature 0.7, and opencode and pi get the server's 1.0. On Qwen4, AEXION-CLI runs in `/style code`, which sends temperature 0.2, with thinking on (reasoning level high); opencode and pi send neither. Thinking tokens count against the same 16,384-token reply cap.
- **Time limits shape the web-app results.** Several agents were still working when they were stopped.

## License

[MIT](../LICENSE).
