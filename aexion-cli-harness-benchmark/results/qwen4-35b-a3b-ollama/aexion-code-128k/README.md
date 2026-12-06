# AEXION-CLI on Qwen4 with code style and 128K context

AEXION-CLI's Qwen4 result: the 14-task suite run on 2026-12-06 on the same Mac Studio, model (`qwen4:latest`), Ollama 0.40.21 server and AEXION-CLI 2.1.2 as opencode and pi in the [Qwen4 run](..). It replaces AEXION-CLI's first run, which used the wrong style and is [invalid](../_invalid-aexion-explain-style). Two settings differ from that first run:

| | First run (invalid) | This run |
|---|---|---|
| AEXION conversation style | `explain` (the saved setting on the Mac, never chosen on purpose) | **`code`** (`/style code`) |
| Temperature AEXION sends | 0.5 | **0.2** |
| Context | 64K (`num_ctx 65536`, server at 65,536) | **128K** (`num_ctx 131072`, server at 131,072) |
| Reply cap | 16,384 tokens | 16,384 tokens (set by AEXION's agent loop; not changed by style or context) |

Everything else is the same: AEXION's interactive REPL, `--dangerously-skip-approvals`, the benchmark's own prompts, 300 s per Python task and 900 s per web app, tokens measured by the usage proxy. In agent mode the style only sets the temperature; the system prompt is AEXION's agent prompt in both runs. Script: [`../run_aexion_code_128k.sh`](../run_aexion_code_128k.sh).

## Result

| | First run (explain, 64K; invalid) | This run (code, 128K) |
|---|---|---|
| Passed | 12/14 | **14/14** |
| Total time | 33.0 min | **28.7 min** |
| Requests | 117 | 126 |
| Tokens in / out | 1.10M / 163K | 1.40M / 139K |
| Largest prompt | 29K | 32K |
| Replies cut off at the 16,384-token cap | 2 (T11, T12) | 2 (T11, T12) |
| **Web-app quality (blind browser review)** | **47** | **87** |

| Web app | First run (invalid) | This run | opencode | pi |
|---|---|---|---|---|
| T11 Kanban board | 7 | **93** | 91 | 84 |
| T12 Markdown editor | 11 | 82 | **91** | 76 |
| T13 Pomodoro and habit tracker | 86 | **88** | **88** | 68 |
| T14 Invoice generator | 84 | 86 | **90** | 77 |
| **Average** | 47 | 87 | **90** | 76 |

(opencode and pi ran on 2026-12-05 at 64K; their scores are unchanged.)

## What changed and why

- **T11 and T12 now pass and work.** Both still had a reply cut off at the 16,384-token cap, but this time it was the last reply, after the app file was complete, so nothing was lost. In the original run the cut-off came while the script was being written.
- **The 128K context was not used.** No prompt went above 32K tokens, so the extra context neither helped nor hurt here. The change that matters is most likely the lower temperature from code style (0.2 instead of 0.5), but each setting ran once, so run-to-run variation can't be ruled out. A [rerun of only T11 and T12 with the first run's settings](../_invalid-aexion-explain-style/rerun-aexion) passed T11 but produced a broken T12.
- **App quality is now close to opencode's.** The Kanban board scored highest of all five T11 apps reviewed. Remaining faults the reviewers found: the Markdown editor turns `[x](javascript:...)` into a clickable link (pi's app has the same fault) and brings the demo note back after clearing and reloading; the invoice reads "1e3" as 13 and, from the code, "1,500" as 1.5, and scrolls sideways on a phone; the Pomodoro timer resets on reload.

## Quality review

The same four blind reviewers ran their original test scripts on each new app, added as one more anonymous app per task, and scored it against the apps they had already scored without changing those scores ([`scores.json`](scores.json) has sub-scores, evidence and confidence). Two reviewers had to add a selector so the script could find this app's controls (T11's count badges and theme button, T13's habit toggle, which is a switch instead of a checkbox); the checks themselves are unchanged.

| | |
|---|---|
| ![T11](quality-review/T11_KANBAN_BOARD.png) | ![T12](quality-review/T12_MARKDOWN_EDITOR.png) |
| T11 after the test's edits and a reload (93) | T12 after typing the test sample (82) |
| ![T13](quality-review/T13_POMODORO_HABIT.png) | ![T14](quality-review/T14_INVOICE_GENERATOR.png) |
| T13 (88) | T14 (86) |

## Files

| Path | Contents |
|---|---|
| [`results.json`](results.json), [`report.md`](report.md) | The runner's output |
| [`logs/aexion-cli/`](logs/aexion-cli) | AEXION's full output and the verifier's output per task |
| [`apps/`](apps) | The four web apps |
| [`usage.jsonl`](usage.jsonl) | Every model request (label `aexion-cli-code128k`) |
| [`scores.json`](scores.json), [`quality-review/`](quality-review) | Blind scores and screenshots |

Usernames in file paths are replaced with `<user>`.
