# Web-app quality review (blind, browser-tested)

The benchmark's own judge for T11–T14 only checks keywords and balanced JavaScript, so it can't tell a working app from a broken one. This folder scores the 12 apps from the fair interactive runs ([`../aexion-interactive`](../aexion-interactive), [`../opencode-pi-interactive`](../opencode-pi-interactive)) by actually using them.

**Method.** For each task, the three apps were renamed `app_A/B/C.html` in a random order ([`blind_mapping.json`](blind_mapping.json)). No harness or model names appear in the code. One reviewer per task (Claude Opus 5.5) wrote a single Puppeteer script and ran it on all three apps in headless Chrome. The tests covered:
- real typing
- HTML5 drag-and-drop
- reload and persistence
- export and import
- a fake clock for timers and midnight
- print media
- XSS attempts

The reviewer also judged screenshots. Scores (functionality 50, robustness 20, UI 20, code 10) were fixed before the mapping was revealed.

| Task | AEXION-CLI | opencode | pi |
|---|---|---|---|
| T11 Kanban board | **95** | 83 | 94 |
| T12 Markdown editor | 86 | 1 (empty placeholder) | **92** |
| T13 Pomodoro and habit tracker | 78 | 68 | **91** |
| T14 Invoice generator | 85 | 89 | **91** |
| **Average** | 86.0 | 60.2 (80.0 without T12) | **92.0** |

[`scores.json`](scores.json) has the sub-scores, the evidence behind each app's score and the reviewer's confidence. [`screenshots/`](screenshots) has one screenshot per app. All of it, with charts, is in [`benchmark_comparison_report_strata.pdf`](../../benchmark_comparison_report_strata.pdf), which `python tools/make_strata_report.py` rebuilds.

Limits: each harness ran once, and each task had one reviewer. T11 (95 against 94) and T14 (91 against 89) are close enough to flip on a rerun.
