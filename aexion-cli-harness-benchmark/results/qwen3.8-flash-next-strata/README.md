# Qwen3.8-Flash-Next IQ3_S on Strata, interactive mode

The controlled comparison. AEXION-CLI, opencode and pi each ran in its own interactive interface, with a fresh session per task, against the same [Strata](https://github.com/Niko1221/Strata) server on a Mac Studio.

| | |
|---|---|
| Machine | Mac Studio M3 Ultra, 96 GB unified memory, macOS 27.0.1 |
| Server | Strata Terminal 0.2.23, preset `IQ3_S 64K` (65,536-token context, one slot), OpenAI-compatible at `127.0.0.1:8080/v1` |
| Model | `qwen3.8-flash-next-iq3_s` (Qwen3.8-Flash-Next, mixture of experts, IQ3_S) |
| Harnesses | AEXION-CLI 2.1.2, opencode 2.4.3, pi 1.7.0 |
| Context | 64K for all three, checked in every log |
| Reply cap | 16,384 tokens for all three |
| Time limits | 300 s per Python task (T01–T10), 900 s per web app (T11–T14) |
| Sampling | Each harness's default. AEXION-CLI sends temperature 0.7; opencode and pi send none, so Strata's 1.0 applies |
| Date | 2026-12-01 to 2026-12-02 |

## Result

| Harness | Passed | Avg time | Python tasks avg | Web apps avg | Web-app quality |
|---|---|---|---|---|---|
| AEXION-CLI | **14/14** | 298 s | 98 s | 800 s | 86.0 |
| opencode | 13/14 | 235 s | 51 s | 693 s | 60.2 |
| pi | 12/14 | 216 s | 57 s | 613 s | **92.0** |

- **AEXION-CLI** passed every task.
- **opencode** failed T12: the model wrote "Writing the complete app now:" and ended its turn without writing the file.
- **pi** ran out of time on T07. Its T13 app works, but the file never uses the judge's keyword "checkbox".
- **Web-app quality** comes from a blind review in a real browser (out of 100, average of four apps). pi's apps scored highest. opencode's average is pulled down by its empty T12; on the three apps it wrote, it averaged 80.

## Folders

| Folder | Contents |
|---|---|
| [`aexion-interactive/`](aexion-interactive) | AEXION-CLI's run: README, results, a log per task, the apps, the run script |
| [`opencode-pi-interactive/`](opencode-pi-interactive) | opencode's and pi's run, in the same layout |
| [`quality-review/`](quality-review) | The blind, browser-tested review of the 12 web apps |
| [`one-shot-superseded/`](one-shot-superseded) | The first attempt, in one-shot mode. **Not a fair comparison**: AEXION-CLI had about 16K of input there, the others 64K. Kept for the record |

## How the comparison was made fair

The first attempt used each harness's one-shot mode. Its logs showed that AEXION-CLI's one-shot mode budgets only about 16K of input for qwen3 models, whatever the server allows. So all three harnesses were rerun in their interactive interfaces:

- **AEXION-CLI**: the REPL in a pseudo-terminal, with `/context 64k` set before each task.
- **opencode and pi**: their full-screen interfaces in a pseudo-terminal, with the task as the first message. Each harness's own session store tells the driver when the task is finished.
- **The same limits for all**: opencode's and pi's reply caps were raised from 8,192 to 16,384 to match AEXION-CLI's fixed minimum.
- **opencode's background service was stopped.** opencode's interface hands work to a shared background service that keeps running after the interface is closed. During a first interactive attempt, two timed-out opencode sessions kept using the model for almost an hour and slowed pi down. That attempt was thrown away. The driver now runs opencode with `--standalone`, stops the service around every task and deletes unfinished sessions.

The details are in each run's README.
