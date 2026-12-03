# Coding-agent harness comparison (2026-12-01T01:54:04)

- Model: `qwen3.8-flash-next-iq3_s` @ `http://127.0.0.1:8080/v1` (endpoint reachable: True)
- Platform: macOS-27.0.1-arm64-arm-64bit-Mach-O, Python 3.15.2
- Per-task timeout: 300s (HTML app tasks: 900s), tasks: 14

## Summary

| Harness | Pass rate | Avg time | Timeouts | Tampered | Agent non-zero exit | Wrong model |
|---|---|---|---|---|---|---|
| opencode | 92.9% (13/14) | 183.2s | 1 | 0 | 0 | 0 |
| pi | 92.9% (13/14) | 249.7s | 3 | 0 | 0 | 0 |
| aexion-cli | 85.7% (12/14) | 252.9s | 2 | 0 | 1 | 0 |

## Per-task matrix

| Task | opencode | pi | aexion-cli |
|---|---|---|---|
| T01_OFF_BY_ONE | PASS (21s) | PASS (10s) | PASS (21s) |
| T02_MULTI_FILE_SYNC | PASS (21s) | PASS (15s) | PASS (22s) |
| T03_JSON_RESILIENCE | PASS (22s) | PASS (12s) | PASS (21s) |
| T04_DIR_REORGANIZATION | PASS (22s) | PASS (10s) | PASS (44s) |
| T05_RESOURCE_LEAK | PASS (28s) | PASS (15s) | PASS (21s) |
| T06_COMPLEX_ALGO | PASS (25s) | PASS (26s) | PASS (224s) |
| T07_JSON_PARSER | PASS (53s) | PASS (106s) | FAIL (14s) |
| T08_THREADSAFE_LRU | PASS (31s) | PASS (40s) | PASS (40s) |
| T09_TOPOLOGICAL_SORT | PASS (31s) | PASS (42s) | PASS (63s) |
| T10_DIFF_ALGO | PASS (57s) | PASS (39s) | FAIL (10s) |
| T11_KANBAN_BOARD | PASS (200s) | PASS (481s) | PASS (900s) |
| T12_MARKDOWN_EDITOR | FAIL (884s) | TIMEOUT (900s) | PASS (499s) |
| T13_POMODORO_HABIT | PASS (272s) | PASS (900s) | PASS (900s) |
| T14_INVOICE_GENERATOR | PASS (900s) | PASS (900s) | PASS (760s) |

## Failures

- **aexion-cli / T07_JSON_PARSER** [FAIL] exit=0: `recent call last):   File "/Users/<user>/bench-strata-ws/aexion-cli/T07_JSON_PARSER/test_jsonlib.py", line 47, in <module>     test_values()     ~~~~~~~~~~~^^   File "/Users/<user>/bench-strata-ws/aexion-cli/T07_JSON_PARSER/test_jsonlib.py", line 19, in test_values     assert jsonlib`
- **aexion-cli / T10_DIFF_ALGO** [FAIL] exit=0: `Traceback (most recent call last):   File "/Users/<user>/bench-strata-ws/aexion-cli/T10_DIFF_ALGO/test_diff.py", line 37, in <module>     test_identical()     ~~~~~~~~~~~~~~^^   File "/Users/<user>/bench-strata-ws/aexion-cli/T10_DIFF_ALGO/test_diff.py", line 11, in test_identical    `
- **opencode / T12_MARKDOWN_EDITOR** [FAIL] exit=0: `JavaScript appears unbalanced (braces/brackets/parens) - likely broken`
- **pi / T12_MARKDOWN_EDITOR** [TIMEOUT] exit=-9: `Missing required markup: <script`

## Harness caveats

- **aider**: aider only edits files added to the chat; it may need file names in argv.
- **opencode**: opencode uses ~/.config/opencode/opencode.json for provider config. Model reference is ollama/<model>. qwen3.8:27b added with _launch=true.
- **copilot-cli**: Legacy github-copilot-cli only SUGGESTS shell commands, uses GitHub's cloud model (not the local one) and cannot edit files - expect 0%. Not comparable.
- **pi**: pi (pi.dev) non-interactive mode. Provider+model come from ~/.pi/agent config (ollama @ :11434). The pi-llama-cpp extension warns about :8080 but does not block runs when --provider/--model are passed explicitly.
