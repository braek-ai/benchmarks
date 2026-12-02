# Strata run: AEXION-CLI in interactive mode, 64K context

This run replaces the AEXION numbers in [`../strata`](../strata). That earlier run gave AEXION only about 16K tokens of input, while opencode and pi had 64K. The cause and the fix are explained below.

| | |
|---|---|
| Machine | Mac Studio M3 Ultra, 96 GB, macOS 27.0.1 |
| Server | Strata Terminal 0.2.23, preset `IQ3_S 64K` (65,536-token context), OpenAI-compatible at `127.0.0.1:8080/v1` |
| Model | `qwen3.8-flash-next-iq3_s` |
| Harness | AEXION-CLI 2.1.2, interactive REPL, `/context 64k`, a fresh session for each task |
| Time limits | 300 s for each Python task (T01–T10), 900 s for each HTML app task (T11–T14) |
| Date | 2026-12-01 |

## Result

**14/14 passed (100%)**, with an average time of 298 s.

| Task | Result | Time |
|---|---|---|
| T01_OFF_BY_ONE | PASS | 35 s |
| T02_MULTI_FILE_SYNC | PASS | 61 s |
| T03_JSON_RESILIENCE | PASS | 43 s |
| T04_DIR_REORGANIZATION | PASS | 42 s |
| T05_RESOURCE_LEAK | PASS | 48 s |
| T06_COMPLEX_ALGO | PASS | 106 s |
| T07_JSON_PARSER | PASS | 187 s |
| T08_THREADSAFE_LRU | PASS | 51 s |
| T09_TOPOLOGICAL_SORT | PASS, stopped at the limit | 300 s |
| T10_DIFF_ALGO | PASS | 102 s |
| T11_KANBAN_BOARD | PASS | 831 s |
| T12_MARKDOWN_EDITOR | PASS | 900 s |
| T13_POMODORO_HABIT | PASS | 893 s |
| T14_INVOICE_GENERATOR | PASS | 575 s |

The other files here are [`report.md`](report.md), [`results.json`](results.json), the logs for each task in [`logs/aexion-cli/`](logs/aexion-cli), and the four apps in [`html_apps_generated/aexion-cli/`](html_apps_generated/aexion-cli).

## Why the earlier AEXION run had only 16K

AEXION's one-shot mode (`axion -a "<task>"`) works out the context window from the model name. Any `qwen3` model is assumed to have 32K, and AEXION keeps 16K of that free for the reply, which leaves about 16K for input. The earlier logs show this as `Context still over budget (… > 16384), emergency truncation`.

`/context 64k` raises the limit, but only in the interactive REPL. One-shot mode never reads that setting.

## How this run worked

`adapters.py` has a new `run_repl_harness`, which `BENCH_AEXION_REPL_SETUP` switches on. For each task it:

1. starts `axion --dangerously-skip-approvals` in a pseudo-terminal, with `TERM=dumb`
2. answers "start fresh" if AEXION offers to restore an old session
3. sends `/model qwen3.8-flash-next-iq3_s` and `/context 64k`
4. sends the task as a single line and waits for the prompt to come back
5. sends `/context` (so the log records the budget) and `/exit`

All 14 logs show `Context length set to: 64K`, and none has a budget or truncation warning. To run it, use [`run_aexion_repl.sh`](run_aexion_repl.sh).

## Notes

- **T09** was killed at its 300 s limit while the agent was re-checking its own work. The files were already correct and passed the judge.
- **Sampling:** AEXION sent `temperature: 0.7` (its default) and `max_tokens: 16384`, captured by a logging proxy. AEXION has a fixed minimum of 16,384 for `max_tokens`. For the matching opencode and pi runs, their output limit is raised from 8,192 to 16,384. Their temperature is left at the server default of 1.0, because neither harness sends one.
- **The judge only checks pass or fail.** For T11–T14 it checks that the file contains a list of keywords (`html_tasks.py`, `features`) and that the JavaScript brackets balance. It doesn't run the app, so it can't tell you whether the app works or how good it is.
- The Mac username in paths is replaced with `<user>`.
- The opencode and pi results from the matching interactive run are in [`../strata-oc-pi-interactive`](../strata-oc-pi-interactive). They passed 13/14 and 12/14.
