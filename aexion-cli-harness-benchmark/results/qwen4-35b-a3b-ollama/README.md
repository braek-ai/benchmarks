# Qwen4 35B-A3B on Ollama, interactive mode

AEXION-CLI, opencode and pi, each in its own interactive interface with a fresh session per task, driving the same model on the same Mac Studio. The settings match the [Flash-Next run](../qwen3.8-flash-next-strata), so the two compare directly.

| | |
|---|---|
| Machine | Mac Studio M3 Ultra, 96 GB unified memory |
| Server | Ollama 0.40.21, a private instance: one request at a time, model kept loaded |
| Model | `qwen4:latest` (Qwen4 35B-A3B, mixture of experts, MLX runner) |
| Harnesses | AEXION-CLI 2.1.2, opencode 2.4.3, pi 1.7.0 |
| Context | 64K for all three, checked in every request (AEXION sent `num_ctx 65536`; the server was set to 65,536 for opencode and pi) |
| Reply cap | 16,384 tokens for all three |
| Time limits | 300 s per Python task (T01–T10), 900 s per web app (T11–T14) |
| Sampling | Each harness's default. AEXION sends temperature 0.5 with thinking on (its saved reasoning level is high); opencode and pi send neither, so the model's defaults apply |
| Tokens | Measured for every request by [`tools/usage_proxy.py`](../../tools/usage_proxy.py), between each harness and Ollama ([`usage.jsonl`](usage.jsonl)) |
| Date | 2026-12-05 |

## Result

| Harness | Passed | Total time | Requests | Tokens in | Tokens out | Web-app quality |
|---|---|---|---|---|---|---|
| AEXION-CLI | 12/14 | 33.0 min | 117 | 1.10M | 163K | 47 |
| opencode | **14/14** | 27.2 min | 105 | 1.07M | 135K | **90** |
| pi | **14/14** | **7.3 min** | **64** | **175K** | **29K** | 76 |

- **AEXION-CLI failed T11 and T12.** In both, the model wrote the whole app in one reply, which ran past the 16,384-token reply cap (thinking included) and was cut off ("Response truncated"). AEXION ended the turn there, so the saved files were incomplete: the Kanban board is missing the start of its script (7/100) and the Markdown editor still holds a script placeholder (11/100). Its two complete apps scored 86 and 84.
- **opencode built the best web apps** (first on all four tasks, average 90) and passed every task.
- **pi was by far the fastest and cheapest**: all 14 tasks in 7.3 minutes with 175K tokens in. Its apps work, but scored lower than opencode's (average 76).
- No harness compacted its context; the largest prompt was 36K tokens (opencode).

## Web-app quality

Blind review in a real browser, the same method as the other runs ([`quality-review/`](quality-review)).

| Task | AEXION-CLI | opencode | pi |
|---|---|---|---|
| T11 Kanban board | 7 | **91** | 84 |
| T12 Markdown editor | 11 | **91** | 76 |
| T13 Pomodoro and habit tracker | 86 | **88** | 68 |
| T14 Invoice generator | 84 | **90** | 77 |
| **Average** | 47 | **90** | 76 |

Screenshots of every app, with the reviewer's notes, are in [`quality-review/screenshots/`](quality-review/screenshots) and in the [full report](../benchmark_comparison_report_strata.pdf) (pages 20–27).

## Files

| Path | Contents |
|---|---|
| [`results.json`](results.json) | One record per harness and task (all three harnesses) |
| `results_<harness>.json`, `report_<harness>.md` | Each harness's own run output |
| [`logs/`](logs) | The agent's output and the verifier's output for each task |
| [`apps/`](apps) | The 12 web apps; open any of them in a browser |
| [`usage.jsonl`](usage.jsonl) | Every model request: harness, context size, reply cap, tokens in and out, duration |
| [`quality-review/`](quality-review) | Blind scores, the label mapping and screenshots |
| [`run_qwen4.sh`](run_qwen4.sh) | The exact run script |

Usernames in file paths are replaced with `<user>`.
