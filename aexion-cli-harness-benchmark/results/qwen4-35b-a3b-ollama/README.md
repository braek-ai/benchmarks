# Qwen4 35B-A3B on Ollama, interactive mode

AEXION-CLI, opencode and pi, each in its own interactive interface with a fresh session per task, driving the same model on the same Mac Studio.

| | |
|---|---|
| Machine | Mac Studio M3 Ultra, 96 GB unified memory |
| Server | Ollama 0.40.21, a private instance: one request at a time, model kept loaded |
| Model | `qwen4:latest` (Qwen4 35B-A3B, mixture of experts, MLX runner) |
| Harnesses | AEXION-CLI 2.1.2, opencode 2.4.3, pi 1.7.0 |
| Context | 64K for opencode and pi (server at 65,536). 128K for AEXION-CLI (`num_ctx 131072`, server at 131,072). Checked in every request; the largest prompt from any harness was 36K, so none came near its limit |
| Reply cap | 16,384 tokens for all three |
| Time limits | 300 s per Python task (T01–T10), 900 s per web app (T11–T14) |
| Sampling | AEXION-CLI in `/style code`: temperature 0.2, thinking on (reasoning level high). opencode and pi send neither, so the model's defaults apply |
| Tokens | Measured for every request by [`tools/usage_proxy.py`](../../tools/usage_proxy.py), between each harness and Ollama |
| Dates | 2026-12-05 (opencode, pi), 2026-12-06 (AEXION-CLI) |

**AEXION-CLI's first run is invalid.** On 2026-12-05 AEXION-CLI ran with its saved conversation style, `explain` (temperature 0.5), instead of `code` (0.2). That run passed 12/14 and is kept, with a rerun of its two failures, in [`_invalid-aexion-explain-style/`](_invalid-aexion-explain-style). AEXION-CLI was then rerun on the whole suite with `/style code` and a 128K context ([`aexion-code-128k/`](aexion-code-128k)); that is the result used here and in the report.

## Result

| Harness | Passed | Total time | Requests | Tokens in | Tokens out | Web-app quality |
|---|---|---|---|---|---|---|
| AEXION-CLI | **14/14** | 28.7 min | 126 | 1.40M | 139K | 87 |
| opencode | **14/14** | 27.2 min | 105 | 1.07M | 135K | **90** |
| pi | **14/14** | **7.3 min** | **64** | **175K** | **29K** | 76 |

- **All three passed every task.** The keyword judge can't tell the web apps apart; the browser review can.
- **opencode made the best web apps on average (90), with AEXION-CLI close behind (87).** AEXION-CLI made the best Kanban board (93) and tied opencode on the Pomodoro tracker (88); opencode won the Markdown editor and the invoice.
- **pi was by far the fastest and cheapest:** all 14 tasks in 7.3 minutes with 175K tokens in. Its apps work, but scored lower (76).
- AEXION-CLI had two replies cut off at the 16,384-token cap (T11 and T12, thinking included). Both came after the app file was complete, so nothing was lost. No harness compacted its context.

## Web-app quality

Blind review in a real browser, the same method as the other runs ([`quality-review/`](quality-review)).

| Task | AEXION-CLI | opencode | pi |
|---|---|---|---|
| T11 Kanban board | **93** | 91 | 84 |
| T12 Markdown editor | 82 | **91** | 76 |
| T13 Pomodoro and habit tracker | **88** (tie) | **88** (tie) | 68 |
| T14 Invoice generator | 86 | **90** | 77 |
| **Average** | 87 | **90** | 76 |

AEXION-CLI's apps were scored a day after the others, by the same four reviewers with the same test scripts, as one more anonymous app per task; the opencode and pi scores were not changed. Screenshots and the reviewers' notes are in [`quality-review/`](quality-review) and in the [full report](../benchmark_comparison_report_strata.pdf) (pages 24–27).

## Files

| Path | Contents |
|---|---|
| [`results.json`](results.json) | One record per harness and task (AEXION-CLI from `aexion-code-128k/`) |
| `results_<harness>.json`, `report_<harness>.md` | opencode's and pi's own run output |
| [`logs/`](logs), [`apps/`](apps) | opencode's and pi's per-task logs and web apps |
| [`aexion-code-128k/`](aexion-code-128k) | AEXION-CLI's run: results, logs, apps, tokens, scores |
| [`usage.jsonl`](usage.jsonl) | Every opencode and pi model request: context size, reply cap, tokens in and out, duration (AEXION-CLI's are in `aexion-code-128k/usage.jsonl`) |
| [`quality-review/`](quality-review) | Blind scores, the label mapping and screenshots |
| [`run_qwen4.sh`](run_qwen4.sh), [`run_aexion_code_128k.sh`](run_aexion_code_128k.sh) | The run scripts (opencode and pi from the first, AEXION-CLI from the second) |
| [`_invalid-aexion-explain-style/`](_invalid-aexion-explain-style) | AEXION-CLI's invalid first run, kept for reference |

Usernames in file paths are replaced with `<user>`.
