"""
config.py - Benchmark Configuration
Every value can be overridden with an environment variable (shown in brackets) so you
never have to edit this file to point at a different server/model/binary.
"""
from __future__ import annotations

import os
import shlex
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

# Server & Model Settings
MODEL_NAME = os.environ.get("BENCH_MODEL", "Qwen/Qwen2.5-Coder-32B-Instruct")      # [BENCH_MODEL]
API_BASE_URL = os.environ.get("BENCH_API_BASE", "http://localhost:8000/v1")        # [BENCH_API_BASE]
API_KEY = os.environ.get("BENCH_API_KEY", "EMPTY")                                 # [BENCH_API_KEY]

# Execution Bounds
TOTAL_BENCHMARK_TIMEOUT_SEC = int(os.environ.get("BENCH_TOTAL_TIMEOUT", 3600))      # 1 hour ceiling
TASK_TIMEOUT_SEC = int(os.environ.get("BENCH_TASK_TIMEOUT", 90))                    # per harness per task
# HTML app tasks (T11-T14) write one large file; give them their own limit [BENCH_HTML_TASK_TIMEOUT]
HTML_TASK_TIMEOUT_SEC = int(os.environ.get("BENCH_HTML_TASK_TIMEOUT", TASK_TIMEOUT_SEC))
MAX_PARALLEL_WORKERS = 1  # sequential: one agent at a time against a single GPU

# Storage & Workspaces (cross-platform temp dir instead of hard-coded /tmp)
BENCHMARK_ROOT = Path(os.environ.get(
    "BENCH_ROOT", Path(tempfile.gettempdir()) / "harness_benchmark_workspace")).resolve()
RESULTS_FILE = BENCHMARK_ROOT / "results.json"
REPORTS_DIR = BENCHMARK_ROOT / "reports"

# Logs are ALSO mirrored into the directory the script is run from (./logs/<harness>/),
# so you can find per-harness logs right where you launched the benchmark.
LOCAL_LOGS_DIR = Path(os.environ.get("BENCH_LOCAL_LOGS", str(Path.cwd() / "logs"))).resolve()


@dataclass
class HarnessSpec:
    name: str
    binary: str
    args_template: list[str]
    env_overrides: dict[str, str] = field(default_factory=dict)
    notes: str = ""
    # If set, drive the harness's interactive REPL in a pseudo-terminal instead of a
    # one-shot run: send these slash commands, then the task, then quit (POSIX only).
    repl_setup: list[str] | None = None
    repl_exit: str = "/exit"
    # If set ("pi" or "opencode"), run the harness's full-screen interactive UI in a
    # pseudo-terminal with the task as its first message, and read the harness's own
    # session store to tell when the task has finished (POSIX only).
    tui: str | None = None


def _repl_setup(env_var: str) -> list[str] | None:
    """BENCH_AEXION_REPL_SETUP='/model {model};/context 64k' -> ['/model <model>', '/context 64k']."""
    raw = os.environ.get(env_var)
    if raw is None:
        return None
    return [c.strip().replace("{model}", MODEL_NAME) for c in raw.split(";") if c.strip()]


def _args(env_var: str, default: list[str]) -> list[str]:
    """Allow e.g. BENCH_AEXION_ARGS='-a "{prompt}" --yes' to replace the default argv."""
    raw = os.environ.get(env_var)
    return shlex.split(raw, posix=(os.name != "nt")) if raw else default


# Harness invocation matrix.
# NOTE: flags below were NOT verified against each tool's --help in this review;
# check them (and override via the BENCH_*_ARGS env vars) before trusting results.
HARNESSES: dict[str, HarnessSpec] = {
    "aexion-cli": HarnessSpec(
        name="aexion-cli",
        binary=os.environ.get("BENCH_AEXION_BIN", "axion"),
        args_template=_args("BENCH_AEXION_ARGS", ["-a", "{prompt}", "--dangerously-skip-approvals"]),
        env_overrides={
            "AXION_OPENAI_BASE_URL": API_BASE_URL,
            "AXION_MODEL": MODEL_NAME,
            "OPENAI_BASE_URL": API_BASE_URL,
            "OPENAI_API_KEY": API_KEY,
        },
        # Interactive mode [BENCH_AEXION_REPL_SETUP]: e.g. '/model {model};/context 64k' with
        # BENCH_AEXION_ARGS='--dangerously-skip-approvals'. One-shot `-a` ignores /context.
        repl_setup=_repl_setup("BENCH_AEXION_REPL_SETUP"),
    ),
    "aider": HarnessSpec(
        name="aider",
        binary="aider",
        args_template=_args("BENCH_AIDER_ARGS", [
            "--yes-always", "--no-git", "--no-auto-commits", "--no-show-model-warnings",
            "--openai-api-base", API_BASE_URL,
            "--model", f"openai/{MODEL_NAME}",
            "--message", "{prompt}",
        ]),
        env_overrides={"OPENAI_API_BASE": API_BASE_URL, "OPENAI_API_KEY": API_KEY},
        notes="aider only edits files added to the chat; it may need file names in argv.",
    ),
    "opencode": HarnessSpec(
        name="opencode",
        binary="opencode",
        args_template=_args("BENCH_OPENCODE_ARGS", [
            "run",
            "--model", f"ollama/{MODEL_NAME}",
            "{prompt}",
        ]),
        env_overrides={"OPENAI_BASE_URL": API_BASE_URL, "OPENAI_API_KEY": API_KEY},
        # Interactive TUI [BENCH_OPENCODE_TUI=1], e.g. BENCH_OPENCODE_ARGS='--auto --prompt {prompt} {workspace}'
        tui="opencode" if os.environ.get("BENCH_OPENCODE_TUI") == "1" else None,
        notes="opencode uses ~/.config/opencode/opencode.json for provider config. "
              "Model reference is ollama/<model>. qwen3.8:27b added with _launch=true.",
    ),
    "copilot-cli": HarnessSpec(
        name="copilot-cli",
        binary="github-copilot-cli",
        args_template=_args("BENCH_COPILOT_ARGS", ["what-the-shell", "{prompt}"]),
        notes="Legacy github-copilot-cli only SUGGESTS shell commands, uses GitHub's cloud "
              "model (not the local one) and cannot edit files - expect 0%. Not comparable.",
    ),
    "pi": HarnessSpec(
        name="pi",
        binary="pi",
        args_template=_args("BENCH_PI_ARGS", [
            "--provider", "ollama",
            "--model", MODEL_NAME,
            "--print",
            "{prompt}",
        ]),
        env_overrides={"PI_OFFLINE": "1"},  # skip startup update checks / network
        # Interactive TUI [BENCH_PI_TUI=1], e.g. BENCH_PI_ARGS='--model M --session-dir {session_dir} {prompt}'
        tui="pi" if os.environ.get("BENCH_PI_TUI") == "1" else None,
        notes="pi (pi.dev) non-interactive mode. Provider+model come from ~/.pi/agent "
              "config (ollama @ :11434). The pi-llama-cpp extension warns about :8080 "
              "but does not block runs when --provider/--model are passed explicitly.",
    ),
}
