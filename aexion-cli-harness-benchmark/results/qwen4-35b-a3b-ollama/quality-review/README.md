# Web-app quality review (blind, browser-tested)

The benchmark's own judge for T11–T14 only checks keywords and balanced JavaScript, so it can't tell a working app from a broken one. This folder scores the 12 web apps from the Qwen4 run by actually using them: opencode's and pi's from [`../apps`](../apps), AEXION-CLI's from [`../aexion-code-128k/apps`](../aexion-code-128k/apps).

**Method.** The same as the other runs. For each task, the apps were renamed `app_A/B/C…` in a random order ([`blind_mapping.json`](blind_mapping.json)), with no harness or model names in the code. One reviewer per task (Claude Opus 5.5) wrote a single Puppeteer script and ran it on every app in headless Chrome: real typing, HTML5 drag-and-drop, reload and persistence, export and import, a fake clock for timers, print media, narrow-width layout and XSS attempts. The reviewer also judged screenshots. Scores (functionality 50, robustness 20, UI 20, code 10) were fixed before the mapping was revealed.

AEXION-CLI's first run was invalid (wrong style, see [`../_invalid-aexion-explain-style`](../_invalid-aexion-explain-style)). Its apps from the valid run were scored a day later by the same four reviewers, each running its unchanged test script on the new app as one more anonymous app (labels D and E in the mapping), with the opencode and pi scores left as they were. Two reviewers had to add selectors so their scripts could find this app's controls; the checks themselves did not change.

| Task | AEXION-CLI | opencode | pi |
|---|---|---|---|
| T11 Kanban board | **93** | 91 | 84 |
| T12 Markdown editor | 82 | **91** | 76 |
| T13 Pomodoro and habit tracker | **88** (tie) | **88** (tie) | 68 |
| T14 Invoice generator | 86 | **90** | 77 |
| **Average** | 87 | **90** | 76 |

[`scores.json`](scores.json) has the sub-scores, the evidence behind each score and the reviewer's confidence. [`screenshots/`](screenshots) has one screenshot per app.

Limits: each harness ran once, and each task had one reviewer. T11 (93 against 91) and T13 (a tie) are close enough to flip on a rerun.
