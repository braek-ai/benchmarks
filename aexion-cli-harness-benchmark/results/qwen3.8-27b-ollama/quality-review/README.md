# Web-app quality review: qwen3.8:27b run (blind, browser-tested)

This applies the same method as [`../../qwen3.8-flash-next-strata/quality-review`](../../qwen3.8-flash-next-strata/quality-review) to the 12 web apps from the 2026-11-29 qwen3.8:27b run. That run was one-shot mode through Ollama, with 300 s per task, and its apps are in [`../apps/`](../apps).

For each task, the three apps were renamed A, B and C in a random order ([`blind_mapping.json`](blind_mapping.json)). One reviewer per task (Claude Opus 5.5) tested all three in headless Chrome with one Puppeteer script, starting from the Strata batch's script for the same task. Scores were fixed before the mapping was revealed.

| Task | AEXION-CLI | opencode | pi |
|---|---|---|---|
| T11 Kanban board | **89** | 40 | 30 |
| T12 Markdown editor | **85** | 0 (placeholder) | 15 (script fails to compile) |
| T13 Pomodoro and habit tracker | **91** | 56 | 62 |
| T14 Invoice generator | **94** | 69 | 84 |
| **Average** | **89.8** | 41.3 | 47.8 |

[`scores.json`](scores.json) has the sub-scores, the evidence and the confidence for each app. [`screenshots/`](screenshots) has one screenshot per app. Both models appear together in [`benchmark_comparison_report_strata.pdf`](../../benchmark_comparison_report_strata.pdf).

This run's controls were looser than the Strata run's. Context and reply limits weren't recorded, and the web apps had only 300 s. Compare the harnesses within this run, not against the Strata run.
