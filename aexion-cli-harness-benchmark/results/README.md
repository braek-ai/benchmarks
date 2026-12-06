# Results

**[`benchmark_comparison_report_strata.pdf`](benchmark_comparison_report_strata.pdf)** is the full report: 28 pages covering all three models, with charts, the per-task results, the web-app review and screenshots of every app. `python tools/make_strata_report.py` rebuilds it from the files below.

| Folder | Model | Server and machine | Mode | Date |
|---|---|---|---|---|
| [`qwen3.8-flash-next-strata/`](qwen3.8-flash-next-strata) | Qwen3.8-Flash-Next IQ3_S | Strata, Mac Studio M3 Ultra | Interactive, 64K context for all three | 2026-12-01 |
| [`qwen3.8-27b-ollama/`](qwen3.8-27b-ollama) | qwen3.8:27b | Ollama, RTX A6000 | One-shot, 300 s per task | 2026-11-29 |
| [`qwen4-35b-a3b-ollama/`](qwen4-35b-a3b-ollama) | Qwen4 35B-A3B (`qwen4:latest`) | Ollama 0.40.21, Mac Studio M3 Ultra | Interactive, 64K context (AEXION-CLI: code style, 128K); tokens measured per request | 2026-12-05 to 2026-12-06 |

Every run folder has the same layout:

```
results.json      one record per harness and task (pass/fail, time, files changed, model seen)
logs/<harness>/   the agent's full output and the verifier's output for each task
apps/<harness>/   the web apps the agent built for T11–T14 (open them in a browser)
README.md         setup, results and notes for that run
```

Each model folder also has a `quality-review/` with the blind, browser-tested scores for its 12 web apps (`scores.json`), the blind A/B/C mapping and a screenshot of each app.

Usernames in file paths are replaced with `<user>`.
