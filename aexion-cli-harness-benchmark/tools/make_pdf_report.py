"""
make_pdf_report.py - Render the benchmark results into a clean comparison PDF.

A simple pass/fail PDF for one run (needs `pip install reportlab`). This is how the
PDFs in results/qwen3.8-27b-ollama/reports/ were made. The two-model report is
tools/make_strata_report.py.

  python tools/make_pdf_report.py [--results RESULTS_JSON] [--out PDF]

Defaults: results/qwen3.8-27b-ollama/results.json -> benchmark_comparison_report.pdf
in the current folder. Works for any number of harnesses (aexion-cli, pi, aider, ...).
"""
import argparse
import json
import os
import sys
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.shapes import Drawing, Rect, String, Line

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tasks import TASKS  # noqa: E402

RESULTS_PATH = os.path.join(ROOT, "results", "qwen3.8-27b-ollama", "results.json")
OUTPUT_PATH = os.path.abspath("benchmark_comparison_report.pdf")

ACCENT = colors.HexColor("#1a5fb4")
PASS_GREEN = colors.HexColor("#1e7d32")
FAIL_RED = colors.HexColor("#b02a37")
LIGHT_ROW = colors.HexColor("#f2f6fc")
GRID = colors.HexColor("#c9d4e4")
BAR_PASS = colors.HexColor("#2e9e4f")
BAR_FAIL = colors.HexColor("#d64550")
BAR_TRACK = colors.HexColor("#eef1f6")
INK = colors.HexColor("#22304a")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def load_results():
    with open(RESULTS_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def build_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontSize=20, leading=24,
                                textColor=ACCENT, spaceAfter=2),
        "subtitle": ParagraphStyle("subtitle", parent=base["Normal"], fontSize=9.5, leading=13,
                                   textColor=colors.HexColor("#44506a")),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=13, leading=16,
                             textColor=ACCENT, spaceBefore=10, spaceAfter=4),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontSize=11, leading=14,
                             textColor=INK, spaceBefore=10, spaceAfter=2),
        "body": ParagraphStyle("body", parent=base["Normal"], fontSize=9.5, leading=13),
        "small": ParagraphStyle("small", parent=base["Normal"], fontSize=8, leading=11,
                                textColor=colors.HexColor("#66708a")),
        "prompt": ParagraphStyle("prompt", parent=base["Normal"], fontSize=9, leading=12.5,
                                 leftIndent=6, rightIndent=6,
                                 backColor=colors.HexColor("#f7f9fc"),
                                 borderColor=GRID, borderWidth=0.5, borderPadding=6),
    }


def clean_files(files):
    return [f for f in (files or []) if "__pycache__" not in f]


def summarize(results, harness):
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
        "wrong_model": sum(1 for r in rs if r.get("model_mismatch")),
    }


def build_bar_chart(results, harnesses):
    """Horizontal bar chart: one row per task, one bar per harness.

    Bar length = duration; colour = pass (green) / fail (red).
    """
    n_tasks = len(TASKS)
    n_h = len(harnesses)
    row_h = 15
    top_pad = 24
    bottom_pad = 18
    left = 42 * mm
    right = 12 * mm
    bar_area = 178 * mm - left - right
    label_w = 34 * mm
    value_w = 16 * mm
    gap = 3
    bar_w = (bar_area - label_w - value_w - gap * (n_h - 1)) / n_h

    max_dur = 0.0
    for task in TASKS:
        for h in harnesses:
            r = next((x for x in results if x["harness"] == h and x["task_id"] == task.task_id), None)
            if r:
                max_dur = max(max_dur, r["duration_sec"])
    if max_dur <= 0:
        max_dur = 1.0

    height = top_pad + n_tasks * row_h + bottom_pad
    d = Drawing(178 * mm, height)

    # legend
    d.add(Rect(0, height - 14, 9, 9, fillColor=BAR_PASS, strokeColor=None))
    d.add(String(11, height - 15, "PASS", fontName="Helvetica", fontSize=8, fillColor=INK))
    d.add(Rect(34, height - 14, 9, 9, fillColor=BAR_FAIL, strokeColor=None))
    d.add(String(46, height - 15, "FAIL", fontName="Helvetica", fontSize=8, fillColor=INK))
    d.add(String(178 * mm - 60, height - 15, "bar length = duration (s)",
                 fontName="Helvetica", fontSize=7.5, fillColor=colors.HexColor("#66708a")))

    for i, task in enumerate(TASKS):
        y = top_pad + (n_tasks - 1 - i) * row_h
        # task label
        d.add(String(0, y + 3, task.task_id, fontName="Helvetica-Bold", fontSize=8, fillColor=INK))
        for j, h in enumerate(harnesses):
            r = next((x for x in results if x["harness"] == h and x["task_id"] == task.task_id), None)
            x0 = left + j * (bar_w + gap)
            if r is None:
                continue
            dur = r["duration_sec"]
            frac = min(1.0, dur / max_dur)
            bar_len = max(2, bar_w * frac)
            fill = BAR_PASS if r["passed"] else BAR_FAIL
            # track
            d.add(Rect(x0, y, bar_w, 9, fillColor=BAR_TRACK, strokeColor=None))
            # bar
            d.add(Rect(x0, y, bar_len, 9, fillColor=fill, strokeColor=None))
            # value
            d.add(String(x0 + bar_w + 1, y + 2, f"{dur:.1f}s",
                         fontName="Helvetica", fontSize=7.5,
                         fillColor=PASS_GREEN if r["passed"] else FAIL_RED))

    # axis line
    d.add(Line(left - 2, 0, left - 2, top_pad + n_tasks * row_h,
               strokeColor=GRID, strokeWidth=0.5))
    return d


def build_pdf(data):
    meta = data["meta"]
    results = data["results"]
    skipped = data.get("skipped", {})
    harnesses = [r["harness"] for r in results]
    # de-duplicate, preserve order
    seen = set()
    harnesses = [h for h in harnesses if not (h in seen or seen.add(h))]
    styles = build_styles()

    doc = SimpleDocTemplate(
        OUTPUT_PATH, pagesize=A4,
        leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
        title="Coding-Agent Harness Comparison Report",
        author="aexion-cli-harness",
    )
    story = []

    # ---- Header ---------------------------------------------------------
    story.append(Paragraph("Coding-Agent Harness &mdash; Comparison Report", styles["title"]))
    story.append(Paragraph(
        f"Run started {esc(meta['started'])} &nbsp;|&nbsp; "
        f"Model: <b>{esc(meta['model'])}</b> &nbsp;|&nbsp; "
        f"Endpoint: {esc(meta['api_base'])} (reachable: {meta['endpoint_ok']}) &nbsp;|&nbsp; "
        f"Platform: {esc(meta['platform'])} &nbsp;|&nbsp; Python {esc(meta['python'])}",
        styles["subtitle"],
    ))
    story.append(Paragraph(
        f"Harnesses compared: <b>{', '.join(esc(h) for h in harnesses)}</b> &nbsp;|&nbsp; "
        f"Tasks: {len(TASKS)} &nbsp;|&nbsp; Per-task time limit: {meta.get('timeout_sec', 'n/a')} s",
        styles["subtitle"],
    ))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.8, color=ACCENT))
    story.append(Spacer(1, 10))

    # ---- Summary table --------------------------------------------------
    story.append(Paragraph("Summary", styles["h2"]))
    sum_rows = [["Harness", "Passed", "Pass rate", "Avg time", "Timeouts", "Tampered", "Wrong model"]]
    for h in harnesses:
        s = summarize(results, h)
        if s is None:
            continue
        sum_rows.append([
            h,
            f"{s['passed']}/{s['total']}",
            f"{s['pass_rate']:.1f}%",
            f"{s['avg_time']:.2f} s",
            str(s["timeouts"]),
            str(s["tampered"]),
            str(s["wrong_model"]),
        ])
    st = Table(sum_rows, colWidths=[34 * mm, 20 * mm, 24 * mm, 24 * mm, 22 * mm, 22 * mm, 24 * mm])
    st.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_ROW]),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]))
    story.append(st)
    story.append(Spacer(1, 12))

    # ---- Per-task matrix ------------------------------------------------
    story.append(Paragraph("Per-Task Results", styles["h2"]))
    matrix_rows = [["Task", "Category"] + [h for h in harnesses]]
    for task in TASKS:
        row = [task.task_id, task.category]
        for h in harnesses:
            r = next((x for x in results if x["harness"] == h and x["task_id"] == task.task_id), None)
            if r is None:
                row.append("—")
            else:
                mark = "✓" if r["passed"] else "✗"
                row.append(f"{mark} {r['duration_sec']:.1f}s")
        matrix_rows.append(row)

    # column widths: task id + category + one per harness, all within 178mm
    n_h = len(harnesses)
    task_w = 44 * mm
    cat_w = 24 * mm
    h_w = (178 * mm - task_w - cat_w) / n_h
    mt = Table(matrix_rows, colWidths=[task_w, cat_w] + [h_w] * n_h)
    mt_style = [
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_ROW]),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
    ]
    # color the pass/fail cells
    for i, task in enumerate(TASKS, start=1):
        for j, h in enumerate(harnesses, start=2):
            r = next((x for x in results if x["harness"] == h and x["task_id"] == task.task_id), None)
            if r is not None:
                mt_style.append(("TEXTCOLOR", (j, i), (j, i),
                                PASS_GREEN if r["passed"] else FAIL_RED))
                mt_style.append(("FONTNAME", (j, i), (j, i), "Helvetica-Bold"))
    mt.setStyle(TableStyle(mt_style))
    story.append(mt)
    story.append(Spacer(1, 12))

    # ---- Bar chart ------------------------------------------------------
    story.append(Paragraph("Per-Task Duration (bar length = time, colour = pass/fail)", styles["h2"]))
    story.append(build_bar_chart(results, harnesses))
    story.append(Spacer(1, 12))

    # ---- Per-task detail (prompt + each harness's result) ---------------
    story.append(Paragraph("Task Details", styles["h2"]))
    for task in TASKS:
        story.append(Paragraph(f"{task.task_id} &mdash; {esc(task.category)}", styles["h3"]))
        story.append(Spacer(1, 6))
        story.append(Paragraph(esc(task.prompt), styles["prompt"]))
        story.append(Spacer(1, 6))
        for h in harnesses:
            r = next((x for x in results if x["harness"] == h and x["task_id"] == task.task_id), None)
            if r is None:
                continue
            status_color = PASS_GREEN if r["passed"] else FAIL_RED
            status_text = "PASS" if r["passed"] else "FAIL"
            if r["timed_out"]:
                status_text += " (timed out)"
            if r["tampered"]:
                status_text += " (test file tampered)"
            if r.get("model_mismatch"):
                status_text += " (WRONG MODEL)"
            detail_rows = [
                [f"{h} &mdash; {status_text}",
                 f"{r['duration_sec']:.2f} s",
                 f"exit {r['exit_code']}",
                 ", ".join(clean_files(r.get("changed_files", []))) or "(none)"],
            ]
            dt = Table(detail_rows, colWidths=[52 * mm, 22 * mm, 20 * mm, 76 * mm])
            dt.setStyle(TableStyle([
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (0, 0), status_color),
                ("FONTNAME", (0, 0), (0, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_ROW),
                ("GRID", (0, 0), (-1, -1), 0.4, GRID),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(dt)
            story.append(Spacer(1, 4))
        story.append(Spacer(1, 10))

    # ---- Judging methodology -------------------------------------------
    story.append(Paragraph("How Judging Works", styles["h2"]))
    judging = [
        "Every task is graded deterministically &mdash; no LLM is used for scoring. "
        "For each (harness, task) run the harness:",
        "1. Creates a fresh workspace with the task's starting (buggy) files and commits it to git.",
        "2. Runs the agent with the task prompt, no keyboard input, under a time limit.",
        "3. Tamper check: if the agent modified any protected test_*.py file, the run is "
        "marked TAMPERED and the original test file is restored before judging.",
        "4. Syntax check: every .py file in the workspace must parse.",
        "5. Verification: the task's test script is executed. PASS requires exit code 0 "
        "and the word PASS printed.",
        "6. Model check: the agent's output is scanned for the model name. If a model "
        "other than the target is detected, the result is flagged as a mismatch so the "
        "report is never silently comparing different models.",
    ]
    for line in judging:
        story.append(Paragraph(line, styles["body"]))
        story.append(Spacer(1, 3))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.6, color=GRID))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by aexion-cli-harness "
        f"&mdash; results source: {esc(os.path.basename(RESULTS_PATH))}",
        styles["small"],
    ))

    doc.build(story)
    return OUTPUT_PATH


def main():
    global RESULTS_PATH, OUTPUT_PATH
    ap = argparse.ArgumentParser(description="Render one run's results.json as a PDF.")
    ap.add_argument("--results", default=RESULTS_PATH, help="a results.json written by runner.py")
    ap.add_argument("--out", default=OUTPUT_PATH, help="where to write the PDF")
    a = ap.parse_args()
    RESULTS_PATH, OUTPUT_PATH = os.path.abspath(a.results), os.path.abspath(a.out)
    data = load_results()
    out = build_pdf(data)
    print(f"PDF written: {out}")


if __name__ == "__main__":
    main()
