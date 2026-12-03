# qwen3.8:27b on Ollama, one-shot mode

The first run of the benchmark: AEXION-CLI, opencode and pi, each driving the same local model through Ollama.

| | |
|---|---|
| Machine | Windows 11 workstation, NVIDIA RTX A6000 48 GB |
| Server | Ollama, OpenAI-compatible API at `localhost:11434/v1` |
| Model | `qwen3.8:27b` (27B dense, Q4_K_M) |
| Mode | One-shot: `axion -a "<task>"`, `opencode run "<task>"`, `pi --print "<task>"` |
| Time limit | 300 s for every task, the web apps included |
| Context and reply limits | Not recorded |
| Date | 2026-11-29 |

## Result

| Harness | Passed | Avg time | Python tasks avg | Web apps avg |
|---|---|---|---|---|
| AEXION-CLI | **14/14** | 78 s | 21 s | 220 s |
| opencode | 10/14 | 97 s | 37 s | 248 s |
| pi | 11/14 | 75 s | 14 s | 229 s |

All three passed every Python task (T01–T10). The differences are in the web apps:

| Task | AEXION-CLI | opencode | pi |
|---|---|---|---|
| T11 Kanban board | PASS | TIMEOUT | FAIL: four columns, none called "Doing"; no export or import |
| T12 Markdown editor | PASS | TIMEOUT: no app written | PASS*: passes the keyword judge, but its script doesn't compile |
| T13 Pomodoro and habit tracker | PASS | FAIL: a 7-day row, no heatmap | FAIL: a 14-day strip, no 91-day heatmap |
| T14 Invoice generator | PASS | FAIL: the keyword "client" is missing | FAIL: the keyword "client" is missing (the app works) |

The judge checks the web apps for keywords only, so the apps were also reviewed blind in a real browser. AEXION-CLI scored highest on all four:

| Web-app quality (out of 100) | AEXION-CLI | opencode | pi |
|---|---|---|---|
| Average of the four apps | **89.8** | 41.3 | 47.8 |

The scores, evidence and screenshots are in [`quality-review/`](quality-review).

## Files

| Path | Contents |
|---|---|
| [`results.json`](results.json) | One record per harness and task |
| [`logs/`](logs) | The agent's full output and the verifier's output for each task |
| [`apps/`](apps) | The 12 generated web apps. Open any of them in a browser |
| [`quality-review/`](quality-review) | The blind, browser-tested review of those apps |
| [`original_report.pdf`](original_report.pdf) | The pass/fail PDF made from this run at the time, before the quality review |
| [`merge_results.py`](merge_results.py) | How `results.json` was put together (see below) |

## Notes

- **T01–T10 and T11–T14 were run separately on the same day.** The workspace's `results.json` was overwritten by the second run, so the T01–T10 records were rebuilt from the first run's printed summary with [`merge_results.py`](merge_results.py). Logs for AEXION-CLI and opencode cover all 14 tasks. pi's logs for T01–T10 weren't kept.
- **300 s is tight for a whole web app.** AEXION-CLI and opencode each reached the limit twice, and pi once. AEXION-CLI's two and pi's one still passed with the file already written. Longer limits could change these results.
- **Compare the harnesses within this run, not against the Flash-Next run.** The two runs differ in mode, time limits, server and hardware, not just the model.
- The Windows username in paths is replaced with `<user>`.
