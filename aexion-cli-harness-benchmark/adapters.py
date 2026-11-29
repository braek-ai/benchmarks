"""
adapters.py - Harness Isolation and Execution Wrapper
Cross-platform (Windows + POSIX): runs each agent CLI in its own process group /
process tree with a hard timeout, and kills the whole tree on timeout.
"""
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from config import HarnessSpec, TASK_TIMEOUT_SEC

IS_WINDOWS = os.name == "nt"


@dataclass
class ExecutionResult:
    harness: str
    task_id: str
    exit_code: int
    duration_sec: float
    timed_out: bool
    stdout: str
    stderr: str


def resolve_binary(binary: str) -> str | None:
    """Full path to the binary, or None if it is not on PATH."""
    return shutil.which(binary)


def _build_cmd(spec: HarnessSpec, prompt: str) -> list[str]:
    exe = resolve_binary(spec.binary) or spec.binary
    # Substitute the placeholder literally (str.format would choke on '{}' in prompts).
    args = [a.replace("{prompt}", prompt) for a in spec.args_template]
    if IS_WINDOWS and exe.lower().endswith((".cmd", ".bat")):
        # npm-style shims cannot be launched directly by CreateProcess
        return ["cmd.exe", "/c", exe, *args]
    return [exe, *args]


def _kill_tree(proc: subprocess.Popen) -> None:
    try:
        if IS_WINDOWS:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, check=False)
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, OSError):
        pass
    try:
        proc.kill()
    except OSError:
        pass


def run_harness(spec: HarnessSpec, task_id: str, prompt: str, workspace_dir: Path,
                timeout: float = TASK_TIMEOUT_SEC) -> ExecutionResult:
    """Runs a target agent CLI inside an isolated process group with a strict timeout."""
    cmd = _build_cmd(spec, prompt)

    # Clean execution environment: scrub host secrets
    env = os.environ.copy()
    scrub_prefixes = ("AWS_", "GITHUB_", "SECRET", "TOKEN", "ANTHROPIC_", "GH_")
    for key in list(env.keys()):
        if key.upper().startswith(scrub_prefixes):
            env.pop(key, None)
    env.update(spec.env_overrides)
    env.setdefault("PYTHONIOENCODING", "utf-8")

    popen_kwargs = {}
    if IS_WINDOWS:
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_kwargs["start_new_session"] = True

    start_time = time.perf_counter()
    timed_out = False
    stdout, stderr = "", ""
    proc = None
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(workspace_dir),
            env=env,
            stdin=subprocess.DEVNULL,  # never let an agent block waiting for input
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
            **popen_kwargs,
        )
        stdout, stderr = proc.communicate(timeout=timeout)
        exit_code = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        exit_code = -9
        if proc:
            _kill_tree(proc)
            try:
                stdout, stderr = proc.communicate(timeout=10)
            except (subprocess.TimeoutExpired, ValueError):
                stdout, stderr = stdout or "", stderr or ""
    except FileNotFoundError:
        exit_code = 127
        stderr = f"Binary '{spec.binary}' not found on host."
    except Exception as e:  # noqa: BLE001
        exit_code = 1
        stderr = f"{type(e).__name__}: {e}"

    return ExecutionResult(
        harness=spec.name,
        task_id=task_id,
        exit_code=exit_code,
        duration_sec=round(time.perf_counter() - start_time, 2),
        timed_out=timed_out,
        stdout=stdout or "",
        stderr=stderr or "",
    )


if __name__ == "__main__":
    print("platform:", sys.platform)
