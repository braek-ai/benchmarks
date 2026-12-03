# Coding-agent harness comparison (2026-12-01T19:30:16)

- Model: `qwen3.8-flash-next-iq3_s` @ `http://127.0.0.1:8080/v1` (endpoint reachable: True)
- Platform: macOS-27.0.1-arm64-arm-64bit-Mach-O, Python 3.15.2
- Per-task timeout: 300s (HTML app tasks: 900s), tasks: 14

## Summary

| Harness | Pass rate | Avg time | Timeouts | Tampered | Agent non-zero exit | Wrong model |
|---|---|---|---|---|---|---|
| aexion-cli | 100.0% (14/14) | 298.2s | 1 | 0 | 0 | 0 |

## Per-task matrix

| Task | aexion-cli |
|---|---|
| T01_OFF_BY_ONE | PASS (35s) |
| T02_MULTI_FILE_SYNC | PASS (61s) |
| T03_JSON_RESILIENCE | PASS (43s) |
| T04_DIR_REORGANIZATION | PASS (42s) |
| T05_RESOURCE_LEAK | PASS (48s) |
| T06_COMPLEX_ALGO | PASS (106s) |
| T07_JSON_PARSER | PASS (187s) |
| T08_THREADSAFE_LRU | PASS (51s) |
| T09_TOPOLOGICAL_SORT | PASS (300s) |
| T10_DIFF_ALGO | PASS (102s) |
| T11_KANBAN_BOARD | PASS (831s) |
| T12_MARKDOWN_EDITOR | PASS (900s) |
| T13_POMODORO_HABIT | PASS (893s) |
| T14_INVOICE_GENERATOR | PASS (575s) |

## Failures


## Harness caveats

- **aider**: aider only edits files added to the chat; it may need file names in argv.
- **opencode**: opencode uses ~/.config/opencode/opencode.json for provider config. Model reference is ollama/<model>. qwen3.8:27b added with _launch=true.
- **copilot-cli**: Legacy github-copilot-cli only SUGGESTS shell commands, uses GitHub's cloud model (not the local one) and cannot edit files - expect 0%. Not comparable.
- **pi**: pi (pi.dev) non-interactive mode. Provider+model come from ~/.pi/agent config (ollama @ :11434). The pi-llama-cpp extension warns about :8080 but does not block runs when --provider/--model are passed explicitly.
