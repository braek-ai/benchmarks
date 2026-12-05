# Web-app quality review (blind, browser-tested)

The benchmark's own judge for T11–T14 only checks keywords and balanced JavaScript, so it can't tell a working app from a broken one. This folder scores the 12 apps from the Qwen4 run ([`../apps`](../apps)) by actually using them.

**Method.** The same as the other runs. For each task, the three apps were renamed `app_A/B/C.html` in a random order ([`blind_mapping.json`](blind_mapping.json)), with no harness or model names in the code. One reviewer per task (Claude Opus 5.5) wrote a single Puppeteer script and ran it on all three apps in headless Chrome: real typing, HTML5 drag-and-drop, reload and persistence, export and import, a fake clock for timers, print media, narrow-width layout and XSS attempts. The reviewer also judged screenshots. Scores (functionality 50, robustness 20, UI 20, code 10) were fixed before the mapping was revealed.

| Task | AEXION-CLI | opencode | pi |
|---|---|---|---|
| T11 Kanban board | 7 (broken file) | **91** | 84 |
| T12 Markdown editor | 11 (no script) | **91** | 76 |
| T13 Pomodoro and habit tracker | 86 | **88** | 68 |
| T14 Invoice generator | 84 | **90** | 77 |
| **Average** | 47 | **90** | 76 |

[`scores.json`](scores.json) has the sub-scores, the evidence behind each score and the reviewer's confidence. [`screenshots/`](screenshots) has one screenshot per app.

Limits: each harness ran once, and each task had one reviewer. T13 (opencode 88 against AEXION-CLI 86) is close enough to flip on a rerun.
