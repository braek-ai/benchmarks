# INVALID rerun: AEXION-CLI's two failed web apps (T11, T12)

**Not used in any result:** like the run it repeats, it used AEXION's saved `explain` style instead of `code` ([why](..)).

AEXION-CLI failed T11 and T12 in its [first Qwen4 run](..). Both tasks were run again on 2026-12-06 with exactly the same settings: the same private Ollama 0.40.21 server, `qwen4:latest` at 64K context, a 16,384-token reply cap, 900 s per app, AEXION-CLI 2.1.2 in its interactive REPL, and the benchmark's own prompts. Script: [`../rerun_aexion_t11_t12.sh`](../rerun_aexion_t11_t12.sh). The original results are unchanged; this is a second sample, not a replacement.

| Task | Original run | Rerun: benchmark check | Rerun: blind quality | Time | Requests | Tokens in / out |
|---|---|---|---|---|---|---|
| T11 Kanban board | FAIL, 7/100 | **PASS** | **65/100** | 204 s | 11 | 226K / 17K |
| T12 Markdown editor | FAIL, 11/100 | FAIL | 4/100 | 422 s | 5 | 7K / 40K |

## What happened

**T11 passed, but the app loses its data on reload.** The model wrote the file in sections with AEXION's chunked-write tools, and no reply hit the cap. In one browser session nearly everything works: adding cards per column, drag-and-drop with drop-at-pointer placement, inline editing, light and dark themes, export, and import that rejects bad files. It has the most polished interface of the four T11 apps the reviewer saw. One bug sinks it: `save()` stores `{version, savedAt, columns: {...}}`, but `load()` reads the columns from the top level, so after every reload the board is empty and the next edit overwrites the saved data. The benchmark's own check (keywords and balanced JavaScript) can't see this; the browser review can.

**T12 failed again, in a new way.** The model tried to write the whole app in one reply, which hit the 16,384-token cap (thinking included). This time AEXION caught the cut-off ("Write truncated - switching to chunked generation...") and regenerated the file in four batches. The rebuilt file is broken: it starts with a Markdown fence (```` ```css ````), has no `<!doctype>`, `<head>` or opening `<style>`/`<script>` tags, and has Markdown headings ("## Section 15 …") between the parts, so the CSS and JavaScript appear as text on the page and nothing runs. AEXION reported "Completion could not be verified" and ended the turn. This points to a bug in AEXION's truncation recovery (it keeps the model's Markdown formatting and drops the start of the document), separate from the model's choice to write in one shot.

## Effect on the Qwen4 numbers

With the rerun in place of the originals, AEXION-CLI would be 13/14 passed and its web-app quality average would be (65 + 4 + 86 + 84) / 4 = 60, against opencode 90 and pi 76. The ranking doesn't change. AEXION-CLI's Qwen4 result now comes from its code-style run ([`../../aexion-code-128k`](../../aexion-code-128k)).

## Quality review

The same blind reviewers ran their original test scripts, unchanged, on each rerun app as a fourth anonymous app (`app_D`) and scored it against the original three apps without changing their scores ([`scores.json`](scores.json)). Screenshots:

| | |
|---|---|
| [T11 after a reload](quality-review/T11_KANBAN_BOARD_after_reload.png): the board is empty | [T11 light theme](quality-review/T11_KANBAN_BOARD_light.png): the interface itself |
| [T12 after typing the sample](quality-review/T12_MARKDOWN_EDITOR_after_typing.png): source shown as text, no preview | |

## Files

| Path | Contents |
|---|---|
| [`results.json`](results.json), [`report.md`](report.md) | The runner's output for the two tasks |
| [`logs/aexion-cli/`](logs/aexion-cli) | AEXION's full output and the verifier's output per task |
| [`apps/`](apps) | The two apps |
| [`usage.jsonl`](usage.jsonl) | Every model request in the rerun (label `aexion-cli-rerun`) |
| [`scores.json`](scores.json), [`quality-review/`](quality-review) | Blind scores, evidence and screenshots |

Usernames in file paths are replaced with `<user>`.
