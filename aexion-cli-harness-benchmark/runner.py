"""
runner.py - Main Benchmark Execution Loop and Report Generator

Usage:
  python runner.py --self-test            # validate the judge (no agents / model needed)
  python runner.py                        # run every harness found on PATH
  python runner.py --only aexion-cli      # run a subset (comma separated)
  python runner.py --tasks T01_OFF_BY_ONE,T03_JSON_RESILIENCE
"""
import argparse
import json
import platform
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from config import (
    HARNESSES, BENCHMARK_ROOT, RESULTS_FILE, REPORTS_DIR, LOCAL_LOGS_DIR,
    TOTAL_BENCHMARK_TIMEOUT_SEC, TASK_TIMEOUT_SEC, HTML_TASK_TIMEOUT_SEC, MODEL_NAME, API_BASE_URL,
    API_KEY,
)
from tasks import TASKS
from adapters import run_harness, resolve_binary
from evaluator import prepare_workspace, verify_task_solution, self_test_task


def check_endpoint(url: str) -> tuple[bool, str]:
    req = urllib.request.Request(url.rstrip("/") + "/models")
    if API_KEY and API_KEY != "EMPTY":  # servers that require a key (Strata shared on a LAN) 401 without it
        req.add_header("Authorization", f"Bearer {API_KEY}")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
            ids = [m.get("id") for m in data.get("data", [])]
            return True, ", ".join(i for i in ids if i) or "(no models listed)"
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


def run_self_test() -> int:
    print("Judge self-test: each task's unfixed files must FAIL and its reference must PASS\n")
    base = BENCHMARK_ROOT / "_selftest"
    ok_all = True
    for task in TASKS:
        ok, msg = self_test_task(task, base)
        ok_all &= ok
        print(f"  [{'OK ' if ok else 'BAD'}] {task.task_id:<24} {msg}")
    print("\nJudge is VALID" if ok_all else "\nJudge is BROKEN - fix tasks before benchmarking")
    return 0 if ok_all else 1


def model_matches(seen: str, target: str) -> bool:
    """True when a model name printed by an agent is the target model.

    aexion shortens long names in the middle ("llama.cpp/qwen3...ash-next-iq3_s"),
    so a "head...tail" name matches when the target starts with head and ends with tail.
    """
    target = target.split("/")[-1].lower()
    name = seen.split("/")[-1].lower()
    if "..." in name:
        head, _, tail = name.partition("...")
        return target.startswith(head) and target.endswith(tail)
    return target in name


def summarize(results: list[dict], harness: str) -> dict | None:
    rs = [r for r in results if r["harness"] == harness]
    if not rs:
        return None
    n = len(rs)
    passed = sum(r["passed"] for r in rs)
    return {
        "total": n,
        "passed": passed,
        "pass_rate": 100.0 * passed / n,
        "avg_time": sum(r["duration_sec"] for r in rs) / n,
        "timeouts": sum(r["timed_out"] for r in rs),
        "tampered": sum(r["tampered"] for r in rs),
        "agent_errors": sum(1 for r in rs if r["exit_code"] not in (0, -9)),
        "wrong_model": sum(1 for r in rs if r.get("model_mismatch")),
    }


def write_report(results, skipped, meta, tasks) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = REPORTS_DIR / f"report_{stamp}.md"
    L = [f"# Coding-agent harness comparison ({meta['started']})", "",
         f"- Model: `{meta['model']}` @ `{meta['api_base']}` (endpoint reachable: {meta['endpoint_ok']})",
         f"- Platform: {meta['platform']}, Python {meta['python']}",
         f"- Per-task timeout: {meta['task_timeout']}s (HTML app tasks: "
         f"{meta.get('html_task_timeout', meta['task_timeout'])}s), tasks: {len(tasks)}", "",
         "## Summary", "",
         "| Harness | Pass rate | Avg time | Timeouts | Tampered | Agent non-zero exit | Wrong model |",
         "|---|---|---|---|---|---|---|"]
    ranked = [(h, summarize(results, h)) for h in HARNESSES]
    ranked = sorted([x for x in ranked if x[1]], key=lambda x: (-x[1]["pass_rate"], x[1]["avg_time"]))
    for h, s in ranked:
        L.append(f"| {h} | {s['pass_rate']:.1f}% ({s['passed']}/{s['total']}) | {s['avg_time']:.1f}s "
                 f"| {s['timeouts']} | {s['tampered']} | {s['agent_errors']} | {s['wrong_model']} |")
    for h, why in skipped.items():
        L.append(f"| {h} | not run | - | - | - | {why} | - |")
    bad = [(h, s) for h, s in ranked if s["wrong_model"]]
    if bad:
        L += ["", "> **WARNING - results not comparable:** " + ", ".join(
            f"{h} used a model other than `{meta['model']}` on {s['wrong_model']} task(s)"
            for h, s in bad) + ". See `models_seen` in results.json."]

    L += ["", "## Per-task matrix", "", "| Task | " + " | ".join(h for h, _ in ranked) + " |",
          "|---|" + "---|" * len(ranked)]
    for t in tasks:
        cells = []
        for h, _ in ranked:
            r = next((r for r in results if r["harness"] == h and r["task_id"] == t.task_id), None)
            cells.append("-" if r is None else f"{r['status']} ({r['duration_sec']:.0f}s)")
        L.append(f"| {t.task_id} | " + " | ".join(cells) + " |")

    L += ["", "## Failures", ""]
    for r in results:
        if not r["passed"]:
            L.append(f"- **{r['harness']} / {r['task_id']}** [{r['status']}] exit={r['exit_code']}: "
                     f"`{(r['error'] or '').strip().replace(chr(10), ' ')[:300]}`")
    notes = [f"- **{h}**: {s.notes}" for h, s in HARNESSES.items() if s.notes]
    if notes:
        L += ["", "## Harness caveats", ""] + notes
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true", help="validate the judge and exit")
    ap.add_argument("--only", help="comma-separated harness names")
    ap.add_argument("--tasks", help="comma-separated task ids")
    ap.add_argument("--skip-endpoint-check", action="store_true")
    a = ap.parse_args()

    BENCHMARK_ROOT.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if a.self_test:
        return run_self_test()

    harnesses = {k: v for k, v in HARNESSES.items()
                 if not a.only or k in a.only.split(",")}
    tasks = [t for t in TASKS if not a.tasks or t.task_id in a.tasks.split(",")]
    if not harnesses or not tasks:
        print("Nothing to run (check --only / --tasks names).")
        return 2

    endpoint_ok, endpoint_info = check_endpoint(API_BASE_URL)
    print("=" * 80)
    print(" LOCAL CODING AGENT BENCHMARK SUITE")
    print(f" Targets:  {', '.join(harnesses)}")
    print(f" Tasks:    {len(tasks)}   Budget: {TOTAL_BENCHMARK_TIMEOUT_SEC}s total, {TASK_TIMEOUT_SEC}s/task, "
          f"{HTML_TASK_TIMEOUT_SEC}s/HTML task")
    print(f" Endpoint: {API_BASE_URL} -> {'OK: ' if endpoint_ok else 'UNREACHABLE: '}{endpoint_info}")
    print("=" * 80)
    if not endpoint_ok and not a.skip_endpoint_check:
        print("[!] Model endpoint unreachable - every agent would fail and the report would be "
              "meaningless. Start the server or pass --skip-endpoint-check.")
        return 3

    meta = {"started": datetime.now().isoformat(timespec="seconds"), "model": MODEL_NAME,
            "api_base": API_BASE_URL, "endpoint_ok": endpoint_ok,
            "platform": platform.platform(), "python": platform.python_version(),
            "task_timeout": TASK_TIMEOUT_SEC, "html_task_timeout": HTML_TASK_TIMEOUT_SEC}
    start = time.perf_counter()
    results, skipped = [], {}
    budget_hit = False

    for name, spec in harnesses.items():
        print(f"\n---> Harness: [{name}]")
        exe = resolve_binary(spec.binary)
        if exe is None:
            skipped[name] = f"binary '{spec.binary}' not on PATH"
            print(f"[-] SKIPPED: {skipped[name]}")
            continue
        if budget_hit:
            skipped[name] = "global time budget exhausted"
            continue
        print(f"    binary: {exe}")
        for task in tasks:
            if time.perf_counter() - start > TOTAL_BENCHMARK_TIMEOUT_SEC:
                print("[!] Global time budget exceeded; stopping.")
                budget_hit = True
                break
            print(f"  {task.task_id:<24} ({task.category})... ", end="", flush=True)
            ws = prepare_workspace(task, BENCHMARK_ROOT / name)
            timeout = HTML_TASK_TIMEOUT_SEC if task.verify_kind == "html" else TASK_TIMEOUT_SEC
            ex = run_harness(spec, task.task_id, task.prompt, ws, timeout=timeout)
            ev = verify_task_solution(task, ws)
            # Which model did the agent actually talk to? (aexion prints "Requesting model · X")
            models_seen = sorted(set(re.findall(r"Requesting model\s*·\s*(\S+)", ex.stdout)))
            model_mismatch = bool(models_seen) and not any(
                model_matches(m, MODEL_NAME) for m in models_seen)
            status = ("PASS" if ev.passed else "TAMPERED" if ev.tampered
                      else "TIMEOUT" if ex.timed_out else "FAIL")
            if model_mismatch:
                status += "*WRONG_MODEL"
            print(f"[{status}] {ex.duration_sec}s (exit {ex.exit_code})")
            log_text = (
                f"CMD exit={ex.exit_code} timed_out={ex.timed_out}\n--- STDOUT ---\n{ex.stdout}\n"
                f"--- STDERR ---\n{ex.stderr}\n--- VERIFIER ---\n{ev.stdout}\n{ev.error}\n")
            for base in (REPORTS_DIR / "logs", LOCAL_LOGS_DIR):
                log_dir = base / name
                log_dir.mkdir(parents=True, exist_ok=True)
                (log_dir / f"{task.task_id}.log").write_text(log_text, encoding="utf-8")
            results.append({
                "harness": name, "task_id": task.task_id, "category": task.category,
                "status": status, "passed": ev.passed, "timed_out": ex.timed_out,
                "tampered": ev.tampered, "syntax_valid": ev.syntax_valid,
                "duration_sec": ex.duration_sec, "exit_code": ex.exit_code,
                "changed_files": ev.changed_files,
                "models_seen": models_seen, "model_mismatch": model_mismatch,
                "error": ev.error or ex.stderr[-300:],
            })

    RESULTS_FILE.write_text(json.dumps({"meta": meta, "skipped": skipped, "results": results},
                                       indent=2), encoding="utf-8")
    report = write_report(results, skipped, meta, tasks)

    print("\n" + "=" * 80)
    print(f"{'Harness':<15} | {'Pass Rate':<16} | {'Avg Time':<9} | {'Timeouts':<8} | Tampered")
    print("-" * 80)
    for name in harnesses:
        s = summarize(results, name)
        if s:
            pr = f"{s['pass_rate']:.1f}% ({s['passed']}/{s['total']})"
            print(f"{name:<15} | {pr:<16} | {s['avg_time']:<7.2f}s | {s['timeouts']:<8} | {s['tampered']}")
            if s["wrong_model"]:
                print(f"{'':<15}   ^ WARNING: used a non-target model on {s['wrong_model']} task(s) - not comparable")
        else:
            print(f"{name:<15} | SKIPPED: {skipped.get(name, '')}")
    print("=" * 80)
    print(f"JSON:   {RESULTS_FILE}\nReport: {report}\nLogs:   {REPORTS_DIR / 'logs'}\n"
          f"Local:  {LOCAL_LOGS_DIR}  (mirrored into the directory you ran the script from)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
