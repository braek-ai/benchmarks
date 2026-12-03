# Strata run: Qwen3.8-Flash-Next IQ3_S on a Mac Studio

> **Don't use these numbers. The comparison isn't fair.** In this run, AEXION used one-shot mode (`axion -a`), which gives qwen3 models only about 16K tokens of input. opencode and pi had 64K. See the AEXION rerun in interactive mode with 64K context in [`../aexion-interactive`](../aexion-interactive), where it passed 14/14. The matching interactive runs of opencode (13/14) and pi (12/14) are in [`../opencode-pi-interactive`](../opencode-pi-interactive).

AEXION-CLI, opencode and pi, all pointed at the same [Strata](https://github.com/Niko1221/Strata) server, run one after another on 2026-12-01.

| | |
|---|---|
| Machine | Mac Studio M3 Ultra, 96 GB, macOS 27.0.1 |
| Server | Strata Terminal 0.2.23, preset `IQ3_S 64K` (64K context), OpenAI-compatible at `127.0.0.1:8080/v1` |
| Model | `qwen3.8-flash-next-iq3_s` |
| Harnesses | AEXION-CLI 2.1.2, opencode 2.4.3, pi 1.7.0 |
| Time limits | 300 s for each Python task (T01–T10), 900 s for each HTML app task (T11–T14) |

## Result

| Harness | Pass rate | Avg time | Timeouts |
|---|---|---|---|
| opencode | 92.9% (13/14) | 183 s | 1 |
| pi | 92.9% (13/14) | 250 s | 3 |
| aexion-cli | 85.7% (12/14) | 253 s | 2 |

The full per-task table is in [`report.md`](report.md), and the raw numbers are in [`results.json`](results.json).

## Notes

- **AEXION T07 and T10 failed in 10–14 s.** In both, the agent listed the folder, then the model's next turn ended without writing code or calling another tool, and AEXION exited 0. The files still raise `NotImplementedError`. Both tasks passed in an earlier, aborted run, so this is an early stop rather than wrong code. See `logs/aexion-cli/T07_JSON_PARSER.log` and `logs/aexion-cli/T10_DIFF_ALGO.log`.
- **Five HTML runs still passed after being stopped at the limit:** AEXION T11 and T13, opencode T14, and pi T13 and T14. The agent was killed at 900 s, but the HTML file it had already written passed the judge.
- **opencode T12 failed** because its JavaScript braces, brackets or parentheses don't balance. **pi T12** hit the limit before its file was usable.
- The Mac username in paths is replaced with `<user>`.

## What changed in the harness for this run

- `runner.py`: the endpoint check sends `BENCH_API_KEY`, because a Strata server shared on the LAN needs a key on every route.
- `runner.py`: model-name matching accepts AEXION's shortened names, such as `qwen3...ash-next-iq3_s`.
- `config.py` and `runner.py`: new `BENCH_HTML_TASK_TIMEOUT`, which sets a separate limit for T11–T14. It defaults to `BENCH_TASK_TIMEOUT`.

## Reproduce

Start Strata with `strata launch --preset "IQ3_S 64K"`, then run `strata connect opencode --write` and `strata connect pi --write`. From the benchmark root, run:

```sh
R=results/qwen3.8-flash-next-strata/one-shot-superseded
nohup caffeinate -dimsu $R/run_strata.sh > $R/bench_run.log 2>&1 &
```

The script reads the API key from `strata launch --show-key` when it runs, so the key never appears in any file.
