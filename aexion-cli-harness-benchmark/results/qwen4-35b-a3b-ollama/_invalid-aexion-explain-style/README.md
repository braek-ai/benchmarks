# INVALID: AEXION-CLI's first Qwen4 run (explain style)

**Not used in any result.** Kept for reference only.

On 2026-12-05 AEXION-CLI ran the 14-task suite on Qwen4 with whatever conversation style was saved on the Mac (`~/.axion_cli_config.json`). That style was `explain`, which in agent mode sends temperature 0.5. AEXION-CLI's style for coding work is `code` (temperature 0.2). The run was set aside, and AEXION-CLI was rerun with `/style code` and a 128K context: see [`../aexion-code-128k/`](../aexion-code-128k).

What this run produced, for the record:

| | Invalid run (explain, 64K) | Valid run (code, 128K) |
|---|---|---|
| Passed | 12/14 (T11 and T12 failed) | 14/14 |
| Total time | 33.0 min | 28.7 min |
| Requests, tokens in / out | 117, 1.10M / 163K | 126, 1.40M / 139K |
| Web-app quality (T11, T12, T13, T14) | 7, 11, 86, 84 (average 47) | 93, 82, 88, 86 (average 87) |

In T11 and T12 a reply was cut off at the 16,384-token reply cap (thinking included) and AEXION ended the turn, leaving the app's script incomplete.

[`rerun-aexion/`](rerun-aexion) is a rerun of only T11 and T12 with the same invalid settings (2026-12-06): T11 passed but loses its board on every reload (65/100); T12 hit the cap again and AEXION's automatic recovery wrote a broken file (4/100). It is invalid for the same reason.

| Path | Contents |
|---|---|
| `results.json`, `report.md`, `logs/`, `apps/` | The invalid run's output |
| `usage.jsonl` | Its 117 model requests |
| `quality-review/` | Its screenshots, the original score file (`scores_with_original_aexion.json`) and the original label mapping |
| `rerun-aexion/`, `rerun_aexion_t11_t12.sh` | The T11/T12 rerun and its script |
