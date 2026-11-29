"""
evaluator.py - Task Verification and Scoring (the "judge")

Judging pipeline for one (harness, task) run:
  1. Tamper check   - every protected test_* file is compared byte-for-byte with the
                      original. If the agent changed/deleted one, the run is flagged
                      TAMPERED and the original is restored before judging.
  2. Syntax check   - every .py file in the workspace must parse (ast.parse).
  3. Verification   - the task's test script is run with the SAME interpreter as the
                      harness (sys.executable), 15 s timeout. PASS requires exit code 0
                      AND the literal string "PASS" on stdout.
  A run counts as passed only if 2 and 3 succeed and 1 found no tampering.
"""
import ast
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from tasks import BenchmarkTask

VERIFY_TIMEOUT_SEC = 15


@dataclass
class EvaluationScore:
    passed: bool
    syntax_valid: bool
    tampered: bool
    stdout: str
    error: str
    changed_files: list[str] = field(default_factory=list)


def _git(ws: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ws, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=False)


def _write_files(ws: Path, files: dict) -> None:
    for relative_path, content in files.items():
        file_path = ws / relative_path
        if content is None:
            if file_path.exists():
                file_path.unlink()
            continue
        file_path.parent.mkdir(parents=True, exist_ok=True)
        # newline="" keeps "\n" on Windows so byte comparisons are stable
        file_path.write_text(content, encoding="utf-8", newline="")


def prepare_workspace(task: BenchmarkTask, base_path: Path) -> Path:
    """Creates a fresh directory with the task's initial files, committed to a git repo."""
    ws = base_path / task.task_id
    if ws.exists():
        shutil.rmtree(ws, ignore_errors=True)
    ws.mkdir(parents=True, exist_ok=True)
    _write_files(ws, task.files)

    if shutil.which("git"):
        _git(ws, "init", "-q")
        _git(ws, "config", "user.name", "BenchmarkRunner")
        _git(ws, "config", "user.email", "bench@local")
        _git(ws, "config", "core.autocrlf", "false")
        _git(ws, "add", ".")
        _git(ws, "commit", "-m", "init", "-q")
    return ws


def _changed_files(ws: Path) -> list[str]:
    if not (ws / ".git").exists():
        return []
    out = _git(ws, "status", "--porcelain", "--untracked-files=all").stdout
    return [line[3:].strip() for line in out.splitlines() if line.strip()]


def _check_and_restore_protected(task: BenchmarkTask, ws: Path) -> list[str]:
    tampered = []
    for rel in task.protected_files:
        p = ws / rel
        original = task.files[rel]
        try:
            current = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            current = None
        if current != original:
            tampered.append(rel)
            _write_files(ws, {rel: original})
    return tampered


def _resolve_cmd(cmd: list[str]) -> list[str]:
    # "python3" on Windows is often the Microsoft Store stub; always use our interpreter.
    return [sys.executable if c in ("python3", "python") else c for c in cmd]


def _verify_html(task: BenchmarkTask, ws: Path, changed: list[str],
                 tampered: bool, tamper_msg: str) -> EvaluationScore:
    """Static judge for self-contained HTML apps (no browser available in the harness).

    Checks, in order:
      1. No test_ file was added (the agent must not fabricate its own verifier).
      2. Exactly one .html file exists and it is non-trivial in size.
      3. The HTML is well-formed enough: has <html>, <head>, <body>, <style>, <script>.
      4. Every feature keyword the task declares (task.reference['__features__'])
         appears in the combined HTML+JS+CSS text.
      5. The JS is syntactically valid (balanced braces/parens/brackets, no stray
         unterminated string) - a cheap proxy for "the script would not crash on load".
    PASS requires all of the above and no tampering.
    """
    html_files = [p for p in ws.rglob("*.html") if ".git" not in p.parts]
    if not html_files:
        return EvaluationScore(False, True, tampered, "", "No .html file produced", changed)
    if len(html_files) > 1:
        return EvaluationScore(False, True, tampered, "",
                               f"Expected exactly one .html file, found {len(html_files)}", changed)
    html = html_files[0].read_text(encoding="utf-8", errors="replace")
    if len(html) < 400:
        return EvaluationScore(False, True, tampered, "", "HTML file is too small to be a real app", changed)

    low = html.lower()
    for tag in ("<!doctype html", "<html", "<head", "<body", "<style", "<script"):
        if tag not in low:
            return EvaluationScore(False, True, tampered, "", f"Missing required markup: {tag}", changed)

    # Feature keywords declared by the task (a list stored under a reserved key).
    features = task.reference.get("__features__") or []
    missing = [f for f in features if f.lower() not in low]
    if missing:
        return EvaluationScore(False, True, tampered, "",
                               "Missing required feature(s): " + ", ".join(missing), changed)

    # Cheap JS sanity: balanced delimiters outside of strings/comments.
    js = _extract_js(html)
    if js and not _js_balanced(js):
        return EvaluationScore(False, True, tampered, "",
                               "JavaScript appears unbalanced (braces/brackets/parens) - likely broken", changed)

    return EvaluationScore(True, True, tampered, "PASS (static HTML check)", "", changed)


def _extract_js(html: str) -> str:
    out, in_script = [], False
    for line in html.splitlines():
        if "<script" in line.lower():
            in_script = True
            continue
        if "</script" in line.lower():
            in_script = False
            continue
        if in_script:
            out.append(line)
    return "\n".join(out)


def _js_balanced(js: str) -> bool:
    """Check balanced delimiters, skipping strings, comments, and regex literals.

    A '/' starts a regex literal only when the previous significant token is an
    operator, keyword, or start-of-input (i.e. NOT an identifier, number, or
    closing bracket/paren). This mirrors how JS parsers disambiguate.
    """
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    i, n = 0, len(js)
    in_str = None
    # prev_kind: "ident" (identifier/number), "close" ( ) ] }), "other" (operator/keyword/start)
    prev_kind = "other"
    while i < n:
        c = js[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == in_str:
                in_str = None
            i += 1
            continue
        if c in ("'", '"', "`"):
            in_str = c
            prev_kind = "ident"
            i += 1
            continue
        if c == "/" and i + 1 < n and js[i + 1] == "/":
            while i < n and js[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and js[i + 1] == "*":
            i += 2
            while i + 1 < n and not (js[i] == "*" and js[i + 1] == "/"):
                i += 1
            i += 2
            prev_kind = "other"
            continue
        # Regex literal?
        if c == "/" and prev_kind == "other":
            i += 1
            while i < n and js[i] != "/":
                if js[i] == "\\":
                    i += 1
                elif js[i] == "\n":
                    break
                i += 1
            i += 1  # skip closing /
            prev_kind = "ident"
            continue
        if c in "([{":
            stack.append(c)
            prev_kind = "other"
        elif c in ")]}":
            if not stack or stack[-1] != pairs[c]:
                return False
            stack.pop()
            prev_kind = "close"
        elif c.isalnum() or c in "_$":
            prev_kind = "ident"
        elif not c.isspace():
            prev_kind = "other"
        i += 1
    return not stack


def verify_task_solution(task: BenchmarkTask, workspace_dir: Path) -> EvaluationScore:
    changed = _changed_files(workspace_dir)
    tampered = _check_and_restore_protected(task, workspace_dir)
    tamper_msg = f"Agent modified protected file(s): {', '.join(tampered)}. " if tampered else ""

    if task.verify_kind == "html":
        return _verify_html(task, workspace_dir, changed, bool(tampered), tamper_msg)

    # 1. Syntax check
    for py_file in workspace_dir.rglob("*.py"):
        if ".git" in py_file.parts:
            continue
        try:
            ast.parse(py_file.read_text(encoding="utf-8"))
        except (SyntaxError, ValueError, UnicodeDecodeError) as e:
            return EvaluationScore(False, False, bool(tampered), "",
                                   tamper_msg + f"Syntax error in {py_file.name}: {e}", changed)

    # 2. Run the verifier
    try:
        proc = subprocess.run(
            _resolve_cmd(task.verification_cmd),
            cwd=str(workspace_dir),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL,
            timeout=VERIFY_TIMEOUT_SEC,
        )
        tests_ok = proc.returncode == 0 and "PASS" in proc.stdout
        passed = tests_ok and not tampered
        err = tamper_msg + ("" if tests_ok else (proc.stderr.strip()[-500:] or proc.stdout.strip()[-500:]))
        return EvaluationScore(passed, True, bool(tampered), proc.stdout, err, changed)
    except subprocess.TimeoutExpired:
        return EvaluationScore(False, True, bool(tampered), "",
                               tamper_msg + f"Verifier timeout ({VERIFY_TIMEOUT_SEC}s)", changed)
    except Exception as ex:  # noqa: BLE001
        return EvaluationScore(False, True, bool(tampered), "", tamper_msg + str(ex), changed)


def self_test_task(task: BenchmarkTask, base_path: Path) -> tuple[bool, str]:
    """Validates the judge: initial files must FAIL, reference solution must PASS."""
    ws = prepare_workspace(task, base_path)
    before = verify_task_solution(task, ws)
    if before.passed:
        return False, "initial (unfixed) workspace already PASSES - task gives a free win"
    if not before.syntax_valid:
        return False, f"initial workspace has a syntax error - task is unwinnable: {before.error}"

    # For HTML tasks the reference is a single index.html (plus reserved __ keys).
    if task.verify_kind == "html":
        solution = task.reference.get("__solution__")
        if not solution:
            return False, "HTML task has no __solution__ in reference"
        (ws / "index.html").write_text(solution, encoding="utf-8", newline="")
    else:
        _write_files(ws, task.reference)

    after = verify_task_solution(task, ws)
    if not after.passed:
        return False, f"reference solution FAILS - judge is broken: {after.error}"
    return True, "unfixed=FAIL, reference=PASS"
