# Strata run: opencode and pi in interactive mode, 64K context

These are the opencode and pi results to compare with the AEXION run in [`../strata-aexion-interactive`](../strata-aexion-interactive). All three harnesses ran in their normal interactive interface, with a fresh session for each task, against the same Strata server.

| | |
|---|---|
| Machine | Mac Studio M3 Ultra, 96 GB, macOS 27.0.1 |
| Server | Strata Terminal 0.2.23, preset `IQ3_S 64K` (65,536-token context), `127.0.0.1:8080/v1` |
| Model | `qwen3.8-flash-next-iq3_s` |
| Harnesses | opencode 2.4.3 (interactive interface, `--standalone --auto`), pi 1.7.0 (interactive interface) |
| Limits | 64K context. Each reply limited to 16,384 tokens, the same as AEXION's fixed minimum. opencode's input limit is 49,152 so that input plus output fits in 64K. |
| Time limits | 300 s for each Python task (T01–T10), 900 s for each HTML app task (T11–T14) |
| Date | 2026-12-01 to 2026-12-02 |

## Result

| Harness | Pass rate | Avg time | Timeouts |
|---|---|---|---|
| opencode | 92.9% (13/14) | 235 s | 2 |
| pi | 85.7% (12/14) | 216 s | 3 |

| Task | opencode | pi |
|---|---|---|
| T01_OFF_BY_ONE | PASS (38 s) | PASS (20 s) |
| T02_MULTI_FILE_SYNC | PASS (32 s) | PASS (28 s) |
| T03_JSON_RESILIENCE | PASS (38 s) | PASS (24 s) |
| T04_DIR_REORGANIZATION | PASS (36 s) | PASS (22 s) |
| T05_RESOURCE_LEAK | PASS (39 s) | PASS (23 s) |
| T06_COMPLEX_ALGO | PASS (46 s) | PASS (32 s) |
| T07_JSON_PARSER | PASS (139 s) | TIMEOUT (300 s) |
| T08_THREADSAFE_LRU | PASS (40 s) | PASS (40 s) |
| T09_TOPOLOGICAL_SORT | PASS (50 s) | PASS (38 s) |
| T10_DIFF_ALGO | PASS (50 s) | PASS (36 s) |
| T11_KANBAN_BOARD | PASS (813 s) | PASS (229 s) |
| T12_MARKDOWN_EDITOR | FAIL (149 s) | PASS, stopped at the limit (900 s) |
| T13_POMODORO_HABIT | PASS, stopped at the limit (900 s) | TIMEOUT (900 s) |
| T14_INVOICE_GENERATOR | PASS, stopped at the limit (900 s) | PASS (411 s) |

The other files here are [`report.md`](report.md), [`results.json`](results.json), the logs for each task in [`logs/`](logs), and the apps in [`html_apps_generated/`](html_apps_generated).

## Notes

- **opencode T12** failed because the model reasoned for about 10K tokens, wrote "Writing the complete app now:", and then ended its turn without calling the tool to write the file. opencode recorded the session as finished, and `index.html` is still the 140-byte placeholder.
- **"Stopped at the limit" but PASS** means the agent was killed at 900 s and the HTML file it had already written passed the judge.
- **Sampling:** neither harness sends a temperature, so both used Strata's default (temperature 1.0, top_p 0.95, top_k 20). AEXION sends 0.7.
- **The judge only checks pass or fail.** For T11–T14 it checks that the file contains a list of keywords (`html_tasks.py`, `features`) and that the JavaScript brackets balance. It doesn't run the app, so it can't tell you whether the app works or how good it is.
- The Mac username in paths is replaced with `<user>`.

## How the interactive drivers work

The harness's own session store is how the benchmark knows when a task is finished. It doesn't read the screen.

- **pi:** `pi --provider strata --model … --session-dir <dir> "<task>"` runs in a pseudo-terminal. The task is finished when the last message in pi's session file is an assistant reply that doesn't call a tool.
- **opencode:** `opencode --standalone --auto --prompt "<task>" <workspace>` runs in a pseudo-terminal. The task is finished when opencode's session database (`session_v2`) shows the session idle with an outcome.

**Why `--standalone` matters.** Without it, opencode's interface hands the agent to a shared background service (`opencode serve --service`). Killing the interface at the time limit doesn't stop that agent: it keeps calling the model and editing files. Any service that starts later also resumes unfinished sessions.

This spoiled a first attempt at this run. Two opencode sessions kept running for almost an hour after their time limits. pi shared the model with them and became up to 10× slower. That run was thrown away.

The driver now does three things:
- uses `--standalone`, which keeps the server inside the interface's own process
- stops any background opencode service before and after each task
- deletes any session that didn't finish (`opencode session delete <id>`)

A test with a forced 60 s timeout confirmed that nothing keeps running afterwards. To run it, use [`run_oc_pi_tui.sh`](run_oc_pi_tui.sh).

**pi T13** counts as a timeout failure only because its file never uses the word `checkbox`, which is one of the judge's keywords. The app has a working daily toggle.
