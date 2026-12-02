"""
adapters.py - Harness Isolation and Execution Wrapper
Cross-platform (Windows + POSIX): runs each agent CLI in its own process group /
process tree with a hard timeout, and kills the whole tree on timeout.
"""
import os
import re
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


def _clean_env(spec: HarnessSpec) -> dict[str, str]:
    """Clean execution environment: scrub host secrets, apply the harness overrides."""
    env = os.environ.copy()
    scrub_prefixes = ("AWS_", "GITHUB_", "SECRET", "TOKEN", "ANTHROPIC_", "GH_")
    for key in list(env.keys()):
        if key.upper().startswith(scrub_prefixes):
            env.pop(key, None)
    env.update(spec.env_overrides)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return env


_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\x1b[()][0-9A-Za-z]")


def _strip_ansi(text: str) -> str:
    return _ANSI.sub("", text).replace("\r", "")


def run_repl_harness(spec: HarnessSpec, task_id: str, prompt: str, workspace_dir: Path,
                     timeout: float = TASK_TIMEOUT_SEC) -> ExecutionResult:
    """Drive the harness's interactive REPL in a pseudo-terminal (POSIX only).

    Start it, answer the 'restore previous session?' question with Enter, send each
    spec.repl_setup command, send the task as one line, wait for the prompt to come
    back, log '/context' usage, then send spec.repl_exit. The whole conversation
    shares one hard timeout; on timeout the process tree is killed.
    """
    import pty  # noqa: F401  (POSIX only; fails loudly on Windows)
    import fcntl
    import select
    import struct
    import termios

    cmd = [resolve_binary(spec.binary) or spec.binary,
           *[a for a in spec.args_template if "{prompt}" not in a]]
    env = _clean_env(spec)
    env["TERM"] = "dumb"  # AEXION's basic `$ ` prompt (no full-screen editor)
    env["COLUMNS"], env["LINES"] = "250", "50"

    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 250, 0, 0))
    start = time.perf_counter()
    deadline = start + timeout
    out: list[str] = []
    timed_out = False
    exit_code = 1
    proc = None

    def read_some(wait: float) -> bool:
        r, _, _ = select.select([master], [], [], wait)
        if not r:
            return False
        try:
            data = os.read(master, 65536)
        except OSError:  # EIO: child closed the terminal
            raise EOFError
        if not data:
            raise EOFError
        out.append(data.decode("utf-8", "replace"))
        return True

    def tail() -> str:
        return _strip_ansi("".join(out)[-4000:])

    def at_prompt(text: str) -> bool:
        return bool(re.search(r"(^|\n)\$ $", text))

    def expect(pred, limit: float, idle: float = 0.0) -> bool:
        """Read until pred(tail) holds and output has been quiet for `idle` seconds."""
        quiet_since = time.perf_counter()
        while True:
            now = time.perf_counter()
            if now > min(limit, deadline):
                return False
            if read_some(0.5):
                quiet_since = time.perf_counter()
                continue
            if pred(tail()) and time.perf_counter() - quiet_since >= idle:
                return True

    def send(line: str) -> None:
        out.append(f"\n[bench> {line}]\n")
        os.write(master, (line + "\r").encode("utf-8"))

    try:
        proc = subprocess.Popen(cmd, cwd=str(workspace_dir), env=env,
                                stdin=slave, stdout=slave, stderr=slave,
                                start_new_session=True, close_fds=True)
        os.close(slave)
        slave = -1
        # Startup: either the restore question or the prompt.
        if not expect(lambda t: "start fresh:" in t or at_prompt(t), time.perf_counter() + 90, idle=1.0):
            raise TimeoutError("REPL did not start")
        if "start fresh:" in tail() and not at_prompt(tail()):
            send("")
            if not expect(at_prompt, time.perf_counter() + 30, idle=1.0):
                raise TimeoutError("no prompt after restore question")
        for line in (spec.repl_setup or []):
            send(line)
            if not expect(at_prompt, time.perf_counter() + 30, idle=1.0):
                raise TimeoutError(f"no prompt after {line!r}")
        # The basic prompt reads one line; a newline would submit a partial message.
        send(" ".join(prompt.split()))
        if not expect(at_prompt, deadline, idle=3.0):
            raise TimeoutError("task did not finish")
        send("/context")
        expect(at_prompt, time.perf_counter() + 20, idle=1.0)
        send(spec.repl_exit)
        try:
            proc.wait(timeout=20)
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            exit_code = 0  # finished the task; only the quit hung
    except EOFError:
        if proc:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                _kill_tree(proc)
            exit_code = proc.returncode if proc.returncode is not None else 1
    except TimeoutError as e:
        timed_out = time.perf_counter() >= deadline
        exit_code = -9 if timed_out else 1
        out.append(f"\n[bench: {e}]\n")
        if proc:
            _kill_tree(proc)
    except FileNotFoundError:
        exit_code = 127
        out.append(f"Binary '{spec.binary}' not found on host.")
    finally:
        if slave != -1:
            os.close(slave)
        try:  # drain whatever is left
            while read_some(0.2):
                pass
        except EOFError:
            pass
        os.close(master)

    return ExecutionResult(
        harness=spec.name,
        task_id=task_id,
        exit_code=exit_code,
        duration_sec=round(time.perf_counter() - start, 2),
        timed_out=timed_out,
        stdout=_strip_ansi("".join(out)),
        stderr="",
    )


def _pi_status(session_dir: Path) -> tuple[bool, str, str]:
    """(finished, outcome, transcript) from pi's JSONL session log."""
    import json
    files = sorted(session_dir.rglob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not files:
        return False, "", ""
    entries = []
    for line in files[-1].read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            pass  # a line still being written
    lines, last = [], None
    for e in entries:
        m = e.get("message") if e.get("type") == "message" else None
        if not m:
            continue
        last = m
        for c in m.get("content") if isinstance(m.get("content"), list) else []:
            if c.get("type") == "text":
                lines.append(f"[{m.get('role')}] {c.get('text', '')[:2000]}")
            elif c.get("type") == "toolCall":
                lines.append(f"> tool {c.get('name')} {json.dumps(c.get('arguments'))[:300]}")
        if m.get("role") == "assistant":
            lines.append(f"  (stopReason={m.get('stopReason')}, thinking={m.get('thinkingLevel')})")
    done = bool(last and last.get("role") == "assistant" and last.get("stopReason") != "toolUse")
    return done, (last or {}).get("stopReason", ""), "\n".join(lines)


def _opencode_status(workspace_dir: Path, since_ms: int) -> tuple[bool, str, str]:
    """(finished, outcome, transcript) from opencode's session database."""
    import sqlite3
    db = Path.home() / ".local/share/opencode/opencode.db"
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
        row = con.execute(
            "select id, time_busy, time_idle, idle_outcome, tokens_input, tokens_output, model "
            "from session_v2 where directory = ? and time_created >= ? "
            "order by time_created desc limit 1", (str(workspace_dir), since_ms)).fetchone()
        con.close()
    except sqlite3.Error as e:
        return False, "", f"(opencode db: {e})"
    if not row:
        return False, "", ""
    sid, busy, idle, outcome, tin, tout, model = row
    done = bool(outcome and idle and busy and idle >= busy)
    return done, outcome or "", (f"session {sid} model={model} outcome={outcome} "
                                 f"tokens_in={tin} tokens_out={tout}")


def _stop_opencode_service() -> None:
    """opencode's UI hands the work to a background `opencode serve --service` process that
    outlives the UI, so killing the UI at the time limit does NOT stop the agent: it keeps
    calling the model and editing files. Stop the service (and its pty daemon) around every task
    so a timed-out session cannot run on, and so each task starts with a fresh config read."""
    for pattern in ("opencode serve --service", "opencode-pty daemon"):
        subprocess.run(["pkill", "-f", pattern], capture_output=True)
    for _ in range(20):
        if subprocess.run(["pgrep", "-f", "opencode serve --service"], capture_output=True).returncode != 0:
            return
        time.sleep(0.5)
    subprocess.run(["pkill", "-9", "-f", "opencode serve --service"], capture_output=True)


def run_tui_harness(spec: HarnessSpec, task_id: str, prompt: str, workspace_dir: Path,
                    timeout: float = TASK_TIMEOUT_SEC) -> ExecutionResult:
    """Run a full-screen interactive UI (pi or opencode) in a pseudo-terminal with the task as
    its first message. Screen output is not parsed: the harness's own session store says when
    the task has finished (pi: last message is a final assistant reply; opencode: the session
    went idle with an outcome). Then quit, or kill the UI if it will not quit."""
    import fcntl
    import select
    import struct
    import termios
    from config import BENCHMARK_ROOT

    session_dir = BENCHMARK_ROOT / "_sessions" / spec.name / task_id
    session_dir.mkdir(parents=True, exist_ok=True)
    exe = resolve_binary(spec.binary) or spec.binary
    cmd = [exe, *[a.replace("{prompt}", prompt).replace("{workspace}", str(workspace_dir))
                  .replace("{session_dir}", str(session_dir)) for a in spec.args_template]]
    env = _clean_env(spec)
    env["TERM"] = "xterm-256color"
    env["COLUMNS"], env["LINES"] = "200", "50"

    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 200, 0, 0))
    start = time.perf_counter()
    start_ms = int(time.time() * 1000) - 1000
    deadline = start + timeout
    screen = bytearray()
    timed_out, exit_code, outcome, transcript = False, 1, "", ""
    proc = None

    def pump(wait: float) -> None:
        r, _, _ = select.select([master], [], [], wait)
        if r:
            try:
                data = os.read(master, 65536)
            except OSError:
                data = b""
            screen.extend(data)
            del screen[:-200_000]  # keep the tail only

    def status() -> tuple[bool, str, str]:
        if spec.tui == "pi":
            return _pi_status(session_dir)
        return _opencode_status(workspace_dir, start_ms)

    if spec.tui == "opencode":
        _stop_opencode_service()
    try:
        proc = subprocess.Popen(cmd, cwd=str(workspace_dir), env=env,
                                stdin=slave, stdout=slave, stderr=slave,
                                start_new_session=True, close_fds=True)
        os.close(slave)
        slave = -1
        done_since = None
        last_check = 0.0
        while True:
            pump(0.5)
            now = time.perf_counter()
            if proc.poll() is not None:
                done, outcome, transcript = status()
                exit_code = proc.returncode if not done else 0
                break
            if now >= deadline:
                timed_out, exit_code = True, -9
                _, outcome, transcript = status()
                break
            if now - last_check >= 2.0:
                last_check = now
                done, outcome, transcript = status()
                done_since = (done_since or now) if done else None
                if done_since and now - done_since >= 4.0:  # finished and stayed finished
                    exit_code = 0 if outcome in ("stop", "succeeded", "length") else 1
                    break
        if proc.poll() is None:  # quit politely, then force
            for keys in (b"\x03", b"\x03", b"\x04"):
                os.write(master, keys)
                pump(1.0)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                _kill_tree(proc)
    except FileNotFoundError:
        exit_code = 127
        transcript = f"Binary '{spec.binary}' not found on host."
    finally:
        if slave != -1:
            os.close(slave)
        os.close(master)
        if proc and proc.poll() is None:
            _kill_tree(proc)
        if spec.tui == "opencode":
            _stop_opencode_service()
            # An unfinished opencode session is resumed by the next opencode server that starts,
            # so a timed-out task would keep running during later tasks. Delete it.
            done_now, _, tr = status()
            m = re.match(r"session (\S+)", tr)
            if m and not done_now:
                subprocess.run([exe, "session", "delete", m.group(1), "--standalone"],
                               cwd=str(workspace_dir), env=env, capture_output=True, timeout=60)
                transcript += f"\n[unfinished session {m.group(1)} deleted after the run]"
                _stop_opencode_service()

    screen_tail = _strip_ansi(screen.decode("utf-8", "replace"))[-6000:]
    return ExecutionResult(
        harness=spec.name,
        task_id=task_id,
        exit_code=exit_code,
        duration_sec=round(time.perf_counter() - start, 2),
        timed_out=timed_out,
        stdout=(f"[interactive {spec.tui}: {' '.join(cmd[:1] + [a if a != prompt else '<task>' for a in cmd[1:]])}]\n"
                f"[outcome: {outcome or 'none'}]\n\n--- TRANSCRIPT (from the session store) ---\n{transcript}\n"
                f"\n--- SCREEN TAIL (ANSI stripped) ---\n{screen_tail}"),
        stderr="",
    )


def run_harness(spec: HarnessSpec, task_id: str, prompt: str, workspace_dir: Path,
                timeout: float = TASK_TIMEOUT_SEC) -> ExecutionResult:
    """Runs a target agent CLI inside an isolated process group with a strict timeout."""
    if spec.repl_setup is not None:
        return run_repl_harness(spec, task_id, prompt, workspace_dir, timeout=timeout)
    if spec.tui is not None:
        return run_tui_harness(spec, task_id, prompt, workspace_dir, timeout=timeout)
    cmd = _build_cmd(spec, prompt)
    env = _clean_env(spec)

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
