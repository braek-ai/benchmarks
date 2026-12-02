# Coding-agent harness comparison (2026-12-01T23:34:56)

- Model: `qwen3.8-flash-next-iq3_s` @ `http://127.0.0.1:8080/v1` (endpoint reachable: True)
- Platform: macOS-27.0.1-arm64-arm-64bit-Mach-O, Python 3.15.2
- Per-task timeout: 300s (HTML app tasks: 900s), tasks: 14

## Summary

| Harness | Pass rate | Avg time | Timeouts | Tampered | Agent non-zero exit | Wrong model |
|---|---|---|---|---|---|---|
| opencode | 92.9% (13/14) | 234.6s | 2 | 0 | 0 | 0 |
| pi | 85.7% (12/14) | 215.5s | 3 | 0 | 0 | 0 |

## Per-task matrix

| Task | opencode | pi |
|---|---|---|
| T01_OFF_BY_ONE | PASS (38s) | PASS (20s) |
| T02_MULTI_FILE_SYNC | PASS (32s) | PASS (28s) |
| T03_JSON_RESILIENCE | PASS (38s) | PASS (24s) |
| T04_DIR_REORGANIZATION | PASS (36s) | PASS (22s) |
| T05_RESOURCE_LEAK | PASS (38s) | PASS (23s) |
| T06_COMPLEX_ALGO | PASS (46s) | PASS (32s) |
| T07_JSON_PARSER | PASS (139s) | TIMEOUT (305s) |
| T08_THREADSAFE_LRU | PASS (40s) | PASS (40s) |
| T09_TOPOLOGICAL_SORT | PASS (50s) | PASS (38s) |
| T10_DIFF_ALGO | PASS (50s) | PASS (36s) |
| T11_KANBAN_BOARD | PASS (813s) | PASS (229s) |
| T12_MARKDOWN_EDITOR | FAIL (149s) | PASS (905s) |
| T13_POMODORO_HABIT | PASS (905s) | TIMEOUT (905s) |
| T14_INVOICE_GENERATOR | PASS (905s) | PASS (411s) |

## Failures

- **opencode / T12_MARKDOWN_EDITOR** [FAIL] exit=0: `HTML file is too small to be a real app`
- **pi / T07_JSON_PARSER** [TIMEOUT] exit=-9: `_string()            ~~~~~~~~~~~~~~~~~~^^   File "/Users/<user>/bench-strata-oc-pi-tui-ws/pi/T07_JSON_PARSER/jsonlib.py", line 136, in _parse_string     self._fail("unescaped control character in string")     ~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^   File "/Users/<user>/b`
- **pi / T13_POMODORO_HABIT** [TIMEOUT] exit=-9: `Missing required feature(s): checkbox`

## Harness caveats

- **aider**: aider only edits files added to the chat; it may need file names in argv.
- **opencode**: opencode uses ~/.config/opencode/opencode.json for provider config. Model reference is ollama/<model>. qwen3.8:27b added with _launch=true.
- **copilot-cli**: Legacy github-copilot-cli only SUGGESTS shell commands, uses GitHub's cloud model (not the local one) and cannot edit files - expect 0%. Not comparable.
- **pi**: pi (pi.dev) non-interactive mode. Provider+model come from ~/.pi/agent config (ollama @ :11434). The pi-llama-cpp extension warns about :8080 but does not block runs when --provider/--model are passed explicitly.
