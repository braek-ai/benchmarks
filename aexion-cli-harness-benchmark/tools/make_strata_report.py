"""
make_strata_report.py - Build results/benchmark_comparison_report_strata.pdf

Three models, the same three harnesses (AEXION-CLI, opencode, pi) and the same 14 tasks:
  1. Qwen3.8-Flash-Next IQ3_S on Strata (Mac Studio), interactive mode, 64K context
       results/qwen3.8-flash-next-strata/{aexion-interactive,opencode-pi-interactive}/results.json
       results/qwen3.8-flash-next-strata/quality-review/   blind, browser-tested web-app scores + screenshots
  2. qwen3.8:27b on Ollama (RTX A6000 workstation), one-shot mode
       results/qwen3.8-27b-ollama/results.json
       results/qwen3.8-27b-ollama/quality-review/          blind, browser-tested web-app scores + screenshots
  3. Qwen4 35B-A3B (qwen4:latest) on Ollama (Mac Studio), interactive mode, 64K context
       results/qwen4-35b-a3b-ollama/results.json
       results/qwen4-35b-a3b-ollama/quality-review/        blind, browser-tested web-app scores + screenshots

Writes the report as HTML, then prints it to PDF with headless Chrome (no Python deps).
  python tools/make_strata_report.py [--chrome PATH] [--keep-html]
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
FLASH = RES / "qwen3.8-flash-next-strata"
Q27 = RES / "qwen3.8-27b-ollama"
Q4 = RES / "qwen4-35b-a3b-ollama"
OUT = RES / "benchmark_comparison_report_strata.pdf"

HARNESSES = ["aexion-cli", "opencode", "pi"]
LABEL = {"aexion-cli": "AEXION-CLI", "opencode": "opencode", "pi": "pi"}
VERSION = {"aexion-cli": "2.1.2", "opencode": "2.4.3", "pi": "1.7.0"}
COLOR = {"aexion-cli": "#4f46e5", "opencode": "#d97706", "pi": "#0f9488"}
SOFT = {"aexion-cli": "#eef0fe", "opencode": "#fdf3e4", "pi": "#e6f6f4"}
HTML_TASKS = ["T11_KANBAN_BOARD", "T12_MARKDOWN_EDITOR", "T13_POMODORO_HABIT", "T14_INVOICE_GENERATOR"]

MODELS = [
    {
        "key": "flash", "num": 1, "name": "Qwen3.8-Flash-Next IQ3_S", "short": "Flash-Next IQ3_S",
        "where": "Strata on a Mac Studio", "mode": "interactive",
        "runs": [FLASH / "aexion-interactive" / "results.json", FLASH / "opencode-pi-interactive" / "results.json"],
        "quality": FLASH / "quality-review", "py_limit": 300, "html_limit": 900,
        "setup": {
            "Model": "qwen3.8-flash-next-iq3_s: Qwen3.8-Flash-Next, a mixture-of-experts model, IQ3_S quantisation",
            "Server": "Strata Terminal 0.2.23, preset <code>IQ3_S 64K</code>: 65,536-token context, one slot",
            "Hardware": "Mac Studio M3 Ultra, 96 GB unified memory, macOS 27.0.1",
            "Mode": "<b>Interactive</b>: each harness's own UI in a pseudo-terminal, with a fresh session per task",
            "Context": "<b>64K for all three</b>, verified. AEXION <code>/context 64k</code>, opencode <code>limit.context 65536</code>, pi <code>contextWindow 65536</code>",
            "Reply cap": "16,384 tokens for all three",
            "Time limits": "300 s per Python task, 900 s per web app",
            "Sampling": "Harness defaults. AEXION 0.7. opencode and pi send none, so Strata's 1.0 applies",
            "Date": "2026-12-01 to 2026-12-02",
        },
    },
    {
        "key": "q27", "num": 2, "name": "qwen3.8:27b", "short": "qwen3.8:27b",
        "where": "Ollama on an RTX A6000 workstation", "mode": "one-shot",
        "runs": [Q27 / "results.json"],
        "quality": Q27 / "quality-review", "py_limit": 300, "html_limit": 300,
        "setup": {
            "Model": "qwen3.8:27b: a 27B dense model, Q4_K_M quantisation (Ollama)",
            "Server": "Ollama, OpenAI-compatible API on localhost:11434",
            "Hardware": "Windows 11 workstation, NVIDIA RTX A6000 48 GB",
            "Mode": "<b>One-shot</b>: <code>axion -a</code>, <code>opencode run</code>, <code>pi --print</code>",
            "Context": "Not recorded for this run. AEXION's one-shot mode budgets about 16K of input for qwen3 models, but no truncation warnings appear in its logs",
            "Reply cap": "Not recorded",
            "Time limits": "<b>300 s for every task</b>, the web apps included",
            "Sampling": "Harness and Ollama defaults",
            "Date": "2026-11-29",
        },
    },
    {
        "key": "q4", "num": 3, "name": "Qwen4 35B-A3B", "short": "Qwen4 35B-A3B",
        "where": "Ollama on a Mac Studio", "mode": "interactive",
        "runs": [Q4 / "results.json"],
        "quality": Q4 / "quality-review", "py_limit": 300, "html_limit": 900,
        "setup": {
            "Model": "qwen4:latest: Qwen4 35B-A3B, a mixture-of-experts model (Ollama, MLX runner)",
            "Server": "Ollama 0.40.21, a private instance: one request at a time, model kept loaded",
            "Hardware": "Mac Studio M3 Ultra, 96 GB unified memory",
            "Mode": "<b>Interactive</b>: each harness's own UI in a pseudo-terminal, with a fresh session per task",
            "Context": "64K for opencode and pi (server at 65,536); <b>128K for AEXION-CLI</b> (<code>num_ctx 131072</code>, server at 131,072). Checked in every request. The largest prompt was 36K, so no harness came near its limit",
            "Reply cap": "16,384 tokens for all three",
            "Time limits": "300 s per Python task, 900 s per web app",
            "Sampling": "AEXION-CLI in <code>/style code</code>: temperature 0.2, thinking on (reasoning level high). opencode and pi send neither, so the model's defaults apply",
            "Date": "2026-12-05 (opencode, pi), 2026-12-06 (AEXION-CLI)",
        },
    },
]

e = html.escape


# --------------------------------------------------------------------------- data
def load_model(m: dict) -> dict:
    runs = {}
    for f in m["runs"]:
        for r in json.loads(f.read_text(encoding="utf-8"))["results"]:
            runs.setdefault(r["harness"], {})[r["task_id"]] = r
    tasks = sorted(runs["aexion-cli"])
    q = json.loads((m["quality"] / "scores.json").read_text(encoding="utf-8"))
    d = dict(m, R=runs, tasks=tasks, Q=q)
    d["S"] = summary(runs, tasks)
    d["QT"] = quality_totals(q)
    d["qavg"] = {h: d["QT"][h]["total"] / len(HTML_TASKS) for h in HARNESSES}
    return d


def short(task_id: str) -> str:
    n, *rest = task_id.split("_")
    return f"{n} " + " ".join(w.capitalize() for w in rest).replace("Json", "JSON").replace("Lru", "LRU")


def fmt_s(s: float) -> str:
    return f"{s:.0f} s" if s < 600 else f"{s / 60:.1f} min"


def fmt_min(s: float) -> str:
    return f"{s / 60:.1f} min"


def outcome(r: dict) -> tuple[str, str]:
    if r["passed"] and r["timed_out"]:
        return "pass-limit", "PASS*"
    if r["passed"]:
        return "pass", "PASS"
    if r["timed_out"]:
        return "fail", "TIMEOUT"
    return "fail", "FAIL"


def summary(runs: dict, tasks: list[str]) -> dict:
    out = {}
    for h in HARNESSES:
        rs = [runs[h][t] for t in tasks]
        py = [r for r in rs if r["task_id"] not in HTML_TASKS]
        web = [r for r in rs if r["task_id"] in HTML_TASKS]
        out[h] = {
            "passed": sum(r["passed"] for r in rs), "n": len(rs),
            "py_passed": sum(r["passed"] for r in py), "web_passed": sum(r["passed"] for r in web),
            "avg": sum(r["duration_sec"] for r in rs) / len(rs),
            "py_total": sum(r["duration_sec"] for r in py),
            "py_median": sorted(r["duration_sec"] for r in py)[len(py) // 2],
            "web_total": sum(r["duration_sec"] for r in web),
            "timeouts": sum(r["timed_out"] for r in rs),
        }
    return out


def quality_totals(q: dict) -> dict:
    out = {h: {"total": 0, "functionality": 0, "robustness": 0, "ui": 0, "code": 0, "wins": 0} for h in HARNESSES}
    for t in HTML_TASKS:
        for h, s in q["tasks"][t]["scores"].items():
            for k in ("total", "functionality", "robustness", "ui", "code"):
                out[h][k] += s[k]
            out[h]["wins"] += s["rank"] == 1
    return out


# --------------------------------------------------------------------------- charts (inline SVG)
def duration_chart(d: dict) -> str:
    runs, tasks = d["R"], d["tasks"]
    W, left, right, top = 720, 168, 20, 26
    row_h, bar_h = 34, 8
    H = top + row_h * len(tasks) + 30
    lo, hi = math.log10(3), math.log10(1000)
    x = lambda s: left + (math.log10(max(min(s, 1000), 3)) - lo) / (hi - lo) * (W - left - right)
    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Time per task">']
    for tick in (3, 10, 30, 100, 300, 1000):
        tx = x(tick)
        parts.append(f'<line x1="{tx:.1f}" y1="{top - 6}" x2="{tx:.1f}" y2="{H - 26}" class="grid"/>'
                     f'<text x="{tx:.1f}" y="{H - 10}" class="tick" text-anchor="middle">{tick} s</text>')
    for i, t in enumerate(tasks):
        y0 = top + i * row_h
        if i % 2 == 0:
            parts.append(f'<rect x="0" y="{y0 - 3}" width="{W}" height="{row_h}" class="band"/>')
        parts.append(f'<text x="{left - 10}" y="{y0 + row_h / 2}" class="rowlabel" text-anchor="end" dominant-baseline="middle">{e(short(t))}</text>')
        lx = x(d["html_limit"] if t in HTML_TASKS else d["py_limit"])
        parts.append(f'<line x1="{lx:.1f}" y1="{y0}" x2="{lx:.1f}" y2="{y0 + 3 * (bar_h + 1) + 1}" class="limit"/>')
        for j, h in enumerate(HARNESSES):
            r = runs[h][t]
            by = y0 + 1 + j * (bar_h + 1)
            bw = x(r["duration_sec"]) - left
            fill = COLOR[h] if r["passed"] else "#fff"
            stroke = COLOR[h] if r["passed"] else "#c2263a"
            parts.append(f'<rect x="{left}" y="{by}" width="{max(bw, 2):.1f}" height="{bar_h}" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="{0 if r["passed"] else 1.4}"/>')
            if not r["passed"]:
                parts.append(f'<text x="{left + bw + 4:.1f}" y="{by + bar_h - 1}" class="failmark">✕</text>')
    parts.append("</svg>")
    return "".join(parts)


def bar_groups(groups: list[tuple[str, dict]], H: int = 250, maxv: float = 100, ticks=(0, 25, 50, 75, 100), fmt=str) -> str:
    """Grouped vertical bars. groups = [(label, {harness: value}), ...]"""
    W, left, bottom, top = 720, 36, 40, 16
    gw = (W - left - 10) / len(groups)
    bw = min(34, (gw - 30) / 3)
    y = lambda v: top + (1 - v / maxv) * (H - top - bottom)
    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img">']
    for v in ticks:
        parts.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{W - 10}" y2="{y(v):.1f}" class="grid"/>'
                     f'<text x="{left - 6}" y="{y(v) + 3:.1f}" class="tick" text-anchor="end">{v}</text>')
    for i, (label, vals) in enumerate(groups):
        gx = left + i * gw + (gw - 3 * bw - 2 * 8) / 2
        for j, h in enumerate(HARNESSES):
            s = vals[h]
            bx = gx + j * (bw + 8)
            parts.append(f'<rect x="{bx:.1f}" y="{y(s):.1f}" width="{bw:.1f}" height="{y(0) - y(s):.1f}" rx="3" fill="{COLOR[h]}"/>'
                         f'<text x="{bx + bw / 2:.1f}" y="{y(s) - 5:.1f}" class="val" text-anchor="middle">{fmt(s)}</text>')
        parts.append(f'<text x="{left + i * gw + gw / 2:.1f}" y="{H - 16}" class="rowlabel" text-anchor="middle">{e(label)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def subscore_bars(qt: dict) -> str:
    rows = []
    for k, cap, name in (("functionality", 200, "Functionality"), ("robustness", 80, "Robustness"),
                         ("ui", 80, "UI / visual"), ("code", 40, "Code quality")):
        cells = []
        for h in HARNESSES:
            pct = 100 * qt[h][k] / cap
            cells.append(f'<div class="sbar"><div class="sfill" style="width:{pct:.0f}%;background:{COLOR[h]}"></div>'
                         f'<span>{qt[h][k]}/{cap}</span></div>')
        rows.append(f"<tr><th>{name}</th>{''.join(f'<td>{c}</td>' for c in cells)}</tr>")
    head = "".join(f'<th><span class="dot" style="background:{COLOR[h]}"></span>{LABEL[h]}</th>' for h in HARNESSES)
    return f'<table class="subs"><thead><tr><th></th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


# --------------------------------------------------------------------------- page helpers
def img(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def page(body: str, cls: str = "", tag: str = "") -> str:
    band = f'<div class="band-tag">{tag}</div>' if tag else ""
    return f'<section class="page {cls}">{band}{body}</section>'


def legend() -> str:
    return '<div class="legend">' + "".join(
        f'<span><i style="background:{COLOR[h]}"></i>{LABEL[h]} {VERSION[h]}</span>' for h in HARNESSES) + "</div>"


def harness_head() -> str:
    return "".join(f'<th style="color:{COLOR[h]}">{LABEL[h]}</th>' for h in HARNESSES)


def tag(d: dict) -> str:
    return f"Model {d['num']} · {e(d['name'])} · {e(d['where'])} · {e(d['mode'])}"


# --------------------------------------------------------------------------- per-model sections
def correctness_page(d: dict, failures: list[str]) -> str:
    runs, S = d["R"], d["S"]
    rows = []
    for t in d["tasks"]:
        cat = runs["aexion-cli"][t].get("category", "")
        cells = "".join(
            f'<td><span class="pill {outcome(runs[h][t])[0]}">{outcome(runs[h][t])[1]}</span><span class="t">{fmt_s(runs[h][t]["duration_sec"])}</span></td>'
            for h in HARNESSES)
        rows.append(f'<tr><td class="task">{e(short(t))}</td><td class="cat">{e(cat)}</td>{cells}</tr>')
    tot = "".join(f'<td><b>{S[h]["passed"]}/{S[h]["n"]}</b> · avg {fmt_s(S[h]["avg"])}</td>' for h in HARNESSES)
    fl = "".join(f"<li>{f}</li>" for f in failures)
    return page(f"""
      <h2>Correctness: which tasks passed</h2>
      <p><span class="pill pass-limit">PASS*</span> means the agent was killed at the time limit, but the files it had already written passed.
      Time limits: {d['py_limit']} s per Python task and {d['html_limit']} s per web app.</p>
      <table class="matrix"><thead><tr><th>Task</th><th>Category</th>{harness_head()}</tr></thead>
      <tbody>{''.join(rows)}</tbody><tfoot><tr><td colspan="2">Total</td>{tot}</tr></tfoot></table>
      <h3>Every failure, explained</h3><ul class="tight">{fl}</ul>""", tag=tag(d))


def speed_page(d: dict, note: str) -> str:
    S = d["S"]

    def row(label, key, f=fmt_min):
        vals = [S[h][key] for h in HARNESSES]
        return "<tr><th>" + label + "</th>" + "".join(
            f'<td class="{"best" if v == min(vals) else ""}">{f(v)}</td>' for v in vals) + "</tr>"
    return page(f"""
      <h2>Speed: time to finish each task</h2>
      <p>The time axis is logarithmic. Filled bars passed and outlined bars failed. The grey tick marks each task's time limit, and a bar at the tick means the agent was stopped there.</p>
      {legend()}{duration_chart(d)}
      <table class="speed"><thead><tr><th></th>{harness_head()}</tr></thead><tbody>
        {row("Ten Python tasks, total", "py_total")}{row("Ten Python tasks, median", "py_median", fmt_s)}{row("Four web apps, total", "web_total")}
      </tbody></table><p class="note">{note}</p>""", tag=tag(d))


def quality_page(d: dict, note: str) -> str:
    q, QT, qavg = d["Q"], d["QT"], d["qavg"]
    rows = []
    for t in HTML_TASKS:
        sc = q["tasks"][t]["scores"]
        rows.append(f'<tr><td class="task">{e(q["tasks"][t]["title"])}</td>' + "".join(
            f'<td class="{"best" if sc[h]["rank"] == 1 else ""}">{sc[h]["total"]}</td>' for h in HARNESSES)
            + f'<td class="conf">{e(q["tasks"][t]["confidence"])}</td></tr>')
    rows.append('<tr class="avg"><td>Average</td>' + "".join(f'<td>{qavg[h]:.1f}</td>' for h in HARNESSES) + "<td></td></tr>")
    groups = [(q["tasks"][t]["title"], {h: q["tasks"][t]["scores"][h]["total"] for h in HARNESSES}) for t in HTML_TASKS]
    return page(f"""
      <h2>Web-app quality: blind, browser-tested review</h2>
      <p>Each app was opened in headless Chrome and used for real. The reviewer didn't know which harness made which app. The method is on page 3.</p>
      {legend()}{bar_groups(groups)}
      <table class="qtable"><thead><tr><th>Task</th>{harness_head()}<th>Judge's confidence</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
      <h3>Where the points came from (all four apps added together)</h3>{subscore_bars(QT)}
      <p class="note">{note}</p>""", tag=tag(d))


def app_pages(d: dict) -> list[str]:
    out = []
    for t in HTML_TASKS:
        tq = d["Q"]["tasks"][t]
        blocks = []
        for h in sorted(HARNESSES, key=lambda h: tq["scores"][h]["rank"]):
            s = tq["scores"][h]
            shot = d["quality"] / "screenshots" / f"{t}_{h}.png"
            blocks.append(f"""
            <div class="app" style="border-left-color:{COLOR[h]}">
              <div class="apphead"><span class="rank r{s['rank']}">{['1st', '2nd', '3rd'][s['rank'] - 1]}</span>
                <b style="color:{COLOR[h]}">{LABEL[h]}</b><span class="score">{s['total']}<small>/100</small></span>
                <span class="subs-inline">F {s['functionality']}/50 · R {s['robustness']}/20 · UI {s['ui']}/20 · C {s['code']}/10</span></div>
              <div class="appbody"><img src="{img(shot)}" alt="{e(LABEL[h])}"><p>{e(s['notes'])}</p></div>
            </div>""")
        runs = d["R"]
        out.append(page(f"""
          <h2>{e(t.split("_")[0])} · {e(tq['title'][0].upper() + tq['title'][1:])}</h2>
          <p class="spec">Run outcome: {' · '.join(f"{LABEL[h]} {outcome(runs[h][t])[1]} in {fmt_s(runs[h][t]['duration_sec'])}" for h in HARNESSES)}</p>
          {''.join(blocks)}""", "apps", tag=tag(d)))
    return out


def divider(d: dict, intro: str) -> str:
    S, qavg = d["S"], d["qavg"]
    stats = "".join(f"""
      <div class="dstat" style="border-top-color:{COLOR[h]}"><div style="color:{COLOR[h]}">{LABEL[h]}</div>
        <b>{S[h]['passed']}/{S[h]['n']}</b><span>passed</span><b>{qavg[h]:.0f}</b><span>web-app quality</span>
        <b>{fmt_min(S[h]['py_total'])}</b><span>10 Python tasks</span></div>""" for h in HARNESSES)
    setup = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in d["setup"].items())
    return page(f"""
      <div class="kicker">Model {d['num']}</div>
      <h1 class="sect">{e(d['name'])}<span>{e(d['where'])} · {e(d['mode'])} mode</span></h1>
      <p class="lede">{intro}</p>
      <div class="dstats">{stats}</div>
      <table class="kv">{setup}</table>""", "divider")


# --------------------------------------------------------------------------- narrative
FAILURES = {
    "flash": [
        "<b>opencode, T12 Markdown editor (FAIL).</b> The model reasoned for about 10K tokens, wrote \"Writing the complete app now:\", and ended its turn without making the call to write the file. The file is still the 140-byte placeholder.",
        "<b>pi, T07 JSON parser (TIMEOUT).</b> It was still iterating on its parser at 300 s.",
        "<b>pi, T13 Pomodoro (TIMEOUT).</b> It counts as a failure only because the file never contains the word \"checkbox\", which is a judge keyword. The app works, and it scored best of the three in the quality review.",
    ],
    "q27": [
        "<b>opencode, T11 Kanban (TIMEOUT).</b> It was still working at 300 s. Its board has no export or import, and its add and delete buttons don't work.",
        "<b>opencode, T12 Markdown editor (TIMEOUT).</b> No app was written by 300 s, and the file is still the placeholder.",
        "<b>opencode, T13 Pomodoro (FAIL).</b> There's no heatmap, just a 7-day row.",
        "<b>opencode, T14 Invoice (FAIL).</b> The judge's keyword \"client\" is missing (the form says \"Bill to\"). The app mostly works, apart from a bug that removes the wrong rows.",
        "<b>pi, T11 Kanban (FAIL).</b> Four columns and none called \"Doing\". No export or import.",
        "<b>pi, T13 Pomodoro (FAIL).</b> No 91-day heatmap, just a 14-day strip.",
        "<b>pi, T14 Invoice (FAIL).</b> The judge's keyword \"client\" is missing. The app itself works (84/100 in the quality review).",
        "The keyword judge also <b>passed</b> pi's T12 Markdown editor (PASS*), but its script doesn't compile, and it scored 15/100 in the quality review.",
    ],
}
SPEED_NOTE = {
    "flash": "On this model opencode and pi were about twice as fast as AEXION-CLI on the Python tasks. On the web apps, all three used most of their 15 minutes. This benchmark doesn't measure why one harness is faster, but each harness's tool calls are in the per-task logs.",
    "q27": "On this model pi was fastest on the Python tasks, AEXION-CLI second and opencode third. Every task had a 300 s limit, which is tight for a whole web app: AEXION-CLI and opencode each hit it twice and pi once. pi's logs for T01–T10 weren't kept from this run.",
}
QUALITY_NOTE = {
    "flash": "opencode's low average is mostly its empty T12. On the three apps it did write, it averaged {oc3:.0f}. pi and AEXION-CLI were close on three of the four tasks.",
    "q27": "Several opencode and pi apps look finished but don't work. In one, every button is wired with <code>setAttribute('onclick', fn)</code>, so clicks do nothing. In another the card titles are never added to the page. In a third, one bad regex stops the script compiling. All four of AEXION-CLI's apps worked end to end.",
}
INTRO = {
    "flash": "The controlled comparison. All three harnesses ran in their interactive mode with a 64K context, which was checked in every log, and the same 16K reply cap and time limits. Problems with the setup were found and fixed first (page 2).",
    "q27": "An earlier run (2026-11-29) on a dense 27B model through Ollama, in one-shot mode with a 300-second limit on every task. Its controls were looser than Model 1's (see the table), so compare the harnesses within this run, not against Model 1.",
}


FAILURES["q4"] = [
    "<b>No failures: all three harnesses passed all 14 tasks.</b> The keyword judge passed every web app; the review below shows how different they really are.",
    "AEXION-CLI had two replies cut off at the 16,384-token reply cap (T11 and T12, thinking included). Both came after the app file was complete, so nothing was lost.",
    "<b>AEXION-CLI's first Qwen4 run is not used.</b> It ran with AEXION's saved <code>explain</code> style (temperature 0.5) instead of <code>code</code>, and it failed T11 and T12 when a reply was cut off mid-write. Its files are kept in <code>_invalid-aexion-explain-style/</code>.",
]
SPEED_NOTE["q4"] = ("pi was by far the fastest: all 14 tasks in 7.3 min, against 27.2 min for opencode and 28.7 min for AEXION-CLI. "
                    "It also used the fewest tokens: 64 requests and 175K tokens in, against 105 requests and 1.07M (opencode) and 126 requests and 1.40M (AEXION-CLI), "
                    "measured by the proxy for every request. AEXION-CLI and opencode wrote about the same output (139K and 135K tokens out, thinking included); pi wrote 29K.")
QUALITY_NOTE["q4"] = ("opencode had the best average (90) and AEXION-CLI was close behind (87): AEXION-CLI made the best Kanban board (93) and tied opencode on the Pomodoro tracker (88), opencode won the Markdown editor and the invoice. "
                      "pi averaged 76: its apps work, but its Pomodoro tracker misses 3 days of the 91-day heatmap and its timer drifts in a background tab. "
                      "AEXION-CLI's apps were scored later than the others, by the same reviewers with the same test scripts, against the fixed opencode and pi scores.")
INTRO["q4"] = ("The newest run: interactive mode, a 16K reply cap and 300 s / 900 s limits, on Ollama with Qwen4 35B-A3B, with tokens in and out measured for every request. "
               "AEXION-CLI ran with <code>/style code</code> at 128K context; its first run used the wrong style and was replaced (page 2). opencode and pi ran at 64K.")


def bottom_line(F, Q27, Q4, comb_p, comb_q):
    S = lambda d, h: d["S"][h]["passed"]
    qa = lambda d, h: f"{d['qavg'][h]:.0f}"
    return f"""
          <li><b>AEXION-CLI was the most reliable:</b> it passed all 14 tasks on all three models ({comb_p['aexion-cli']}/42).
              opencode passed {S(F, 'opencode')}, {S(Q27, 'opencode')} and {S(Q4, 'opencode')}; pi passed {S(F, 'pi')}, {S(Q27, 'pi')} and {S(Q4, 'pi')} (out of 14, by model).</li>
          <li><b>No harness made the best web apps on every model.</b> Best average: pi on Flash-Next ({qa(F, 'pi')}), AEXION-CLI on qwen3.8:27b ({qa(Q27, 'aexion-cli')}), opencode on Qwen4 ({qa(Q4, 'opencode')}, with AEXION-CLI at {qa(Q4, 'aexion-cli')}).
              Averaged over all 12 of its apps: {', '.join(f"{LABEL[h]} {comb_q[h]:.0f}" for h in sorted(HARNESSES, key=lambda h: -comb_q[h]))}.</li>
          <li><b>On Qwen4, pi was about 4&times; faster</b> than the other two (7 min for all 14 tasks, against 27 for opencode and 29 for AEXION-CLI) and used about a sixth of opencode's input tokens and an eighth of AEXION-CLI's (175K against 1.07M and 1.40M).</li>"""


def build_html(models: list[dict]) -> str:
    F, Q27, Q4 = models
    ALL = [F, Q27, Q4]
    n_apps = 4 * len(ALL)

    # page numbers: cover 1, setup 2, overview 3, then 8 per model (divider, correctness, speed, quality, 4 apps), then limits
    start = {d["key"]: 4 + 8 * i for i, d in enumerate(ALL)}
    last = 4 + 8 * len(ALL)

    def cells(h, fmt):
        return "".join(f"<td>{fmt(d, h)}</td>" for d in ALL)

    passed = lambda d, h: f"{d['S'][h]['passed']}/{d['S'][h]['n']}"
    qual = lambda d, h: f"{d['qavg'][h]:.0f}"
    pyt = lambda d, h: fmt_min(d["S"][h]["py_total"])
    cards = []
    for h in HARNESSES:
        cards.append(f"""
        <div class="card" style="border-top-color:{COLOR[h]};background:{SOFT[h]}">
          <div class="cname" style="color:{COLOR[h]}">{LABEL[h]}</div><div class="cver">v{VERSION[h]}</div>
          <table class="mini"><thead><tr><th></th><th>Flash</th><th>27b</th><th>Qwen4</th></tr></thead><tbody>
            <tr><th>Passed</th>{cells(h, passed)}</tr>
            <tr><th>Quality</th>{cells(h, qual)}</tr>
            <tr><th>Python</th>{cells(h, pyt)}</tr>
          </tbody></table></div>""")

    comb_q = {h: sum(d["QT"][h]["total"] for d in ALL) / n_apps for h in HARNESSES}
    comb_p = {h: sum(d["S"][h]["passed"] for d in ALL) for h in HARNESSES}

    cover = f"""
      <div class="kicker">Coding-agent harness benchmark · three local models</div>
      <h1>AEXION-CLI vs opencode vs pi<br><span>the same 14 coding tasks, on three local models</span></h1>
      <p class="lede">Three coding-agent harnesses drove the same models on the same 14 tasks: ten Python repairs and algorithms, and four single-file web apps.
      <b>Model 1</b> is Qwen3.8-Flash-Next IQ3_S on Strata (Mac Studio), <b>Model 3</b> is Qwen4 35B-A3B on Ollama (Mac Studio); both ran in each harness's interactive mode with a verified context of 64K (128K for AEXION-CLI on Model 3).
      <b>Model 2</b> is qwen3.8:27b on Ollama on an RTX A6000 workstation, run earlier in one-shot mode.
      Within each run the model is fixed, so the differences come from the harness: its prompts, tools, context handling and when it decides it's done.</p>
      <div class="cards">{''.join(cards)}</div>
      <p class="cap">Flash = Qwen3.8-Flash-Next IQ3_S (Model 1), 27b = qwen3.8:27b (Model 2), Qwen4 = Qwen4 35B-A3B (Model 3). Passed = tasks passed out of 14. Quality = average blind web-app score out of 100. Python = total time for the ten Python tasks.</p>
      <div class="verdict">
        <h3>Bottom line</h3>
        <ul>
          {bottom_line(F, Q27, Q4, comb_p, comb_q)}
          <li><b>Every number here comes from a single run.</b> The three runs also differ in server, hardware and (for Model 2) mode and time limits, so compare the harnesses within a model, not the models with each other.</li>
        </ul>
      </div>
      <div class="toc"><b>In this report</b>
        <span>2 · Setup and fairness</span><span>3 · All three models at a glance</span>
        <span>{start['flash']}–{start['flash'] + 7} · Model 1: Flash-Next IQ3_S</span>
        <span>{start['q27']}–{start['q27'] + 7} · Model 2: qwen3.8:27b</span>
        <span>{start['q4']}–{start['q4'] + 7} · Model 3: Qwen4 35B-A3B</span><span>{last} · Limits and how to reproduce</span></div>
      <div class="meta">Runs: 2026-11-29 (qwen3.8:27b), 2026-12-01 to 2026-12-02 (Flash-Next IQ3_S) and 2026-12-05 to 2026-12-06 (Qwen4 35B-A3B) · AEXION-CLI 2.1.2 · opencode 2.4.3 · pi 1.7.0</div>
    """

    def setup_cells(k):
        return "".join("<td>" + d["setup"][k] + "</td>" for d in ALL)
    srows = "".join(f"<tr><th>{k}</th>{setup_cells(k)}</tr>" for k in F["setup"])
    setup = f"""
      <h2>Setup and fairness</h2>
      <p>The same three harness versions, the same 14 tasks and the same judge were used in every run. Each task got a fresh workspace and auto-approved tool use, and only one harness ran at a time.
      Within a run, every harness used the same model, server and time limits.</p>
      <table class="kv cmp three"><thead><tr><th></th><th>Model 1 · Flash-Next IQ3_S</th><th>Model 2 · qwen3.8:27b</th><th>Model 3 · Qwen4 35B-A3B</th></tr></thead><tbody>{srows}</tbody></table>
      <h3>Problems found and fixed before the Model 1 and Model 3 results</h3>
      <div class="fixes">
        <div><b>AEXION had only 16K of input in one-shot mode.</b> <code>axion -a</code> guesses a 32K window for any qwen3 model and keeps 16K free for the reply.
          AEXION was therefore run in its interactive REPL with <code>/context</code> set to 64K.</div>
        <div><b>opencode kept working after its time limit.</b> Its UI hands the agent to a shared background service that outlived the kill.
          opencode now runs with <code>--standalone</code>, and any unfinished session is deleted.</div>
        <div><b>Reply caps differed:</b> 8,192 tokens for opencode and pi, 16,384 for AEXION. A web app is about 10–12K tokens, so all three were set to 16,384.</div>
        <div><b>Model 3 tokens were measured, not estimated.</b> A small proxy between each harness and Ollama logged every request: context size, reply cap, tokens in and out.</div>
        <div><b>AEXION-CLI's first Qwen4 run is invalid.</b> On the Mac, AEXION's saved conversation style was <code>explain</code> (temperature 0.5) instead of <code>code</code> (0.2). That run (12/14) was set aside and AEXION-CLI was rerun with <code>/style code</code> and a 128K context.</div>
      </div>
      <p class="note">The Model 2 run was made before these checks existed, so its context and reply limits weren't recorded.</p>
    """

    groups = [(d["short"], d["qavg"]) for d in ALL] + [("All three (12 apps each)", comb_q)]
    arow = []
    for h in HARNESSES:
        arow.append(f"""<tr><td class="task" style="color:{COLOR[h]}">{LABEL[h]}</td>
          {''.join(f"<td>{d['S'][h]['passed']}/14</td>" for d in ALL)}<td><b>{comb_p[h]}/42</b></td>
          {''.join(f"<td>{d['qavg'][h]:.0f}</td>" for d in ALL)}<td><b>{comb_q[h]:.0f}</b></td>
          <td>{sum(d['QT'][h]['wins'] for d in ALL)}/12</td></tr>""")
    overview = f"""
      <h2>All three models at a glance</h2>
      {legend()}
      {bar_groups(groups, H=220, fmt=lambda v: f"{v:.0f}")}
      <p class="cap">Average web-app quality score out of 100, from the blind, browser-tested review.</p>
      <table class="matrix glance"><thead><tr><th>Harness</th><th>Passed<br>Flash</th><th>Passed<br>27b</th><th>Passed<br>Qwen4</th><th>Passed<br>all</th>
        <th>Quality<br>Flash</th><th>Quality<br>27b</th><th>Quality<br>Qwen4</th><th>Quality<br>all</th><th>Web apps<br>won</th></tr></thead><tbody>{''.join(arow)}</tbody></table>
      <h3>How the web apps were judged</h3>
      <p>The built-in judge for T11–T14 only checks that the file contains certain keywords and that its JavaScript brackets balance. It doesn't run the app.
      So each of the {3 * n_apps} apps was also opened in headless Chrome and used for real. For each task and model, the three apps were renamed A, B and C in a random order, with no harness or model names in the code.
      One reviewer per task (Claude Opus 5.5) wrote a single Puppeteer script and ran it against all three apps: real typing, HTML5 drag-and-drop, reloads, export and import, a fake clock for timers and midnight, print-media rendering and XSS attempts.
      The reviewer also looked at screenshots and scored each app: functionality 50, robustness 20, UI 20 and code 10. Scores were fixed before the mapping was revealed.
      AEXION-CLI's Qwen4 apps come from its rerun, so the same reviewers scored them later as one more anonymous app per task, with the same test script and the opencode and pi scores left as they were.</p>
      <p class="note"><b>The keyword judge and the real review often disagree,</b> so for the web apps use the quality scores, not PASS/FAIL.</p>
    """

    sections = []
    for d in ALL:
        oc3 = (d["QT"]["opencode"]["total"] - d["Q"]["tasks"]["T12_MARKDOWN_EDITOR"]["scores"]["opencode"]["total"]) / 3
        sections += [divider(d, INTRO[d["key"]]), correctness_page(d, FAILURES[d["key"]]),
                     speed_page(d, SPEED_NOTE[d["key"]]), quality_page(d, QUALITY_NOTE[d["key"]].format(oc3=oc3)), *app_pages(d)]

    caveats = """
      <h2>Limits of this study</h2>
      <ul>
        <li><b>One run per harness per model.</b> LLM agents vary from run to run. Close results could flip on a rerun; large gaps are much less likely to.</li>
        <li><b>The runs aren't a model comparison.</b> They differ in server, hardware and, for Model 2, mode (one-shot) and time limits (300 s for web apps). Compare the harnesses within a model.</li>
        <li><b>One reviewer per task.</b> The review was blind and every deduction cites a test or a line of code, but it's still one model's judgement.</li>
        <li><b>Sampling follows each harness.</b> AEXION-CLI sends its style's temperature (0.7 on Flash-Next in its default style, 0.2 in code style on Qwen4); opencode and pi use the server's or model's defaults. On Qwen4, thinking tokens count against the same 16,384-token reply cap.</li>
        <li><b>On Qwen4, AEXION-CLI ran a day later at 128K context</b>, after its first run was found to use the wrong style. No prompt from any harness passed 36K, so the extra context was not used. Its apps were reviewed later, by the same reviewers and test scripts, against fixed opencode and pi scores.</li>
        <li><b>Time limits shape the web-app results.</b> Several agents were still working when they were stopped. Longer limits could change those outcomes, especially in the 300 s qwen3.8:27b run.</li>
      </ul>
      <h2>Reproduce</h2>
      <ol>
        <li><b>Model 1:</b> <code>strata launch --preset "IQ3_S 64K"</code>, then in <code>results/qwen3.8-flash-next-strata/</code> run <code>aexion-interactive/run_aexion_repl.sh</code> and <code>opencode-pi-interactive/run_oc_pi_tui.sh</code>.</li>
        <li><b>Model 2:</b> <code>ollama pull qwen3.8:27b</code>, then <code>python run_ollama.py --only aexion-cli,opencode,pi</code> (see the repo README).</li>
        <li><b>Model 3:</b> <code>ollama pull qwen4:latest</code> (Ollama 0.40.21 or later), then on the Mac <code>results/qwen4-35b-a3b-ollama/run_qwen4.sh</code> (opencode and pi) and <code>run_aexion_code_128k.sh</code> (AEXION-CLI).</li>
        <li><b>This report:</b> <code>python tools/make_strata_report.py</code>. It needs Google Chrome or Microsoft Edge.</li>
      </ol>
      <h3>Files</h3>
      <table class="kv">
        <tr><th>Model 1 runs</th><td><code>results/qwen3.8-flash-next-strata/</code>: <code>aexion-interactive/</code> and <code>opencode-pi-interactive/</code></td></tr>
        <tr><th>Model 2 run</th><td><code>results/qwen3.8-27b-ollama/</code></td></tr>
        <tr><th>Model 3 run</th><td><code>results/qwen4-35b-a3b-ollama/</code>: results.json, a log per task, the apps, every request's tokens (<code>usage.jsonl</code>); AEXION-CLI's run in <code>aexion-code-128k/</code>, the invalid first run in <code>_invalid-aexion-explain-style/</code></td></tr>
        <tr><th>Quality reviews</th><td><code>quality-review/</code> in each model's folder: scores.json, blind_mapping.json, screenshots</td></tr>
      </table>
    """
    pages = [page(cover, "cover"), page(setup), page(overview), *sections, page(caveats)]
    assert len(pages) == last, len(pages)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Harness benchmark: AEXION-CLI, opencode, pi on three local models</title><style>{CSS}</style></head>
<body>{''.join(pages)}</body></html>"""


CSS = r"""
@page { size: A4; margin: 15mm 15mm 16mm 15mm;
  @bottom-left { content: "Coding-agent harness benchmark · AEXION-CLI · opencode · pi · three local models"; font: 7.5pt "Segoe UI", Arial, sans-serif; color: #8a93a6; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 7.5pt "Segoe UI", Arial, sans-serif; color: #8a93a6; } }
@page :first { @bottom-left { content: none } @bottom-right { content: none } }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font: 9.6pt/1.45 "Segoe UI", "Helvetica Neue", Arial, sans-serif; color: #1c2333; }
.page { break-after: page; }
.page:last-child { break-after: auto; }
h1 { font-size: 27pt; line-height: 1.12; margin: 6mm 0 4mm; letter-spacing: -0.02em; color: #0f1729; }
h1 span { display: block; font-size: 13pt; font-weight: 400; color: #5b6478; letter-spacing: 0; margin-top: 2mm; }
h2 { font-size: 15pt; margin: 0 0 3mm; color: #0f1729; letter-spacing: -0.01em; padding-bottom: 2mm; border-bottom: 2px solid #e6e9f0; }
h3 { font-size: 10.5pt; margin: 5mm 0 2mm; color: #0f1729; }
p { margin: 0 0 3mm; }
code { font-family: Consolas, "Cascadia Mono", monospace; font-size: 8.6pt; background: #f1f3f8; padding: 0 3px; border-radius: 3px; }
.kicker { text-transform: uppercase; letter-spacing: .14em; font-size: 8pt; font-weight: 700; color: #4f46e5; margin-top: 4mm; }
.lede { font-size: 10.6pt; color: #333c50; max-width: 170mm; }
.cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; margin: 6mm 0; }
.card { border-top: 4px solid; border-radius: 6px; padding: 4mm 4.5mm; }
.cname { font-size: 14pt; font-weight: 700; }
.cver { font-size: 8pt; color: #5b6478; margin-bottom: 2.5mm; }
.metric { display: flex; align-items: baseline; gap: 2mm; padding: 1.4mm 0; border-top: 1px solid rgba(15,23,41,.08); }
.metric b { font-size: 15pt; min-width: 24mm; color: #0f1729; white-space: nowrap; }
.metric span { font-size: 8.3pt; color: #4a5368; }
.verdict { background: #0f1729; color: #e8ecf5; border-radius: 8px; padding: 4.5mm 6mm; }
.verdict h3 { color: #fff; margin: 0 0 2mm; font-size: 11pt; }
.verdict ul { margin: 0; padding-left: 4.5mm; }
.verdict li { margin: 1.6mm 0; }
.verdict b { color: #fff; }
.toc { margin-top: 6mm; display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.5mm 4mm; font-size: 8.8pt; color: #333c50; border-top: 1px solid #e6e9f0; padding-top: 3mm; }
.toc b { grid-column: 1 / -1; font-size: 9pt; color: #0f1729; }
.meta { margin-top: 5mm; font-size: 8pt; color: #6b7487; }
table { border-collapse: collapse; width: 100%; }
.kv th { text-align: left; vertical-align: top; width: 33mm; padding: 1.8mm 3mm 1.8mm 0; color: #4a5368; font-weight: 600; }
.kv td { padding: 1.8mm 0; }
.kv tr { border-bottom: 1px solid #edf0f5; }
.fixes { display: grid; grid-template-columns: 1fr 1fr; gap: 3mm; }
.fixes div { background: #f6f7fb; border-left: 3px solid #4f46e5; padding: 2.6mm 3.4mm; border-radius: 0 5px 5px 0; font-size: 8.8pt; }
.matrix th, .matrix td { padding: 1.5mm 2mm; border-bottom: 1px solid #edf0f5; text-align: left; }
.matrix thead th { font-size: 8.4pt; text-transform: uppercase; letter-spacing: .05em; border-bottom: 2px solid #dfe3ec; }
.matrix .task { font-weight: 600; white-space: nowrap; }
.matrix .cat { color: #6b7487; font-size: 8.5pt; }
.matrix tfoot td { font-weight: 600; border-top: 2px solid #dfe3ec; border-bottom: none; padding-top: 2.5mm; }
.pill { display: inline-block; min-width: 15mm; text-align: center; font-size: 7.6pt; font-weight: 700; padding: .5mm 1.6mm; border-radius: 10px; margin-right: 2mm; letter-spacing: .03em; }
.pill.pass { background: #dcf3e3; color: #13693a; }
.pill.pass-limit { background: #fff1cc; color: #8a5a00; }
.pill.fail { background: #fde0e3; color: #a3182c; }
.t { color: #4a5368; font-variant-numeric: tabular-nums; font-size: 8.6pt; }
ul.tight li { margin: 1.2mm 0; }
.legend { display: flex; gap: 6mm; font-size: 8.6pt; margin: 2mm 0; }
.legend i { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 1.6mm; vertical-align: -1px; }
.chart { width: 100%; height: auto; display: block; margin: 1mm 0 3mm; font-family: "Segoe UI", Arial, sans-serif; }
.chart .grid { stroke: #e3e7ef; stroke-width: 1; }
.chart .band { fill: #f8f9fc; }
.chart .tick { font-size: 9px; fill: #7a8396; }
.chart .rowlabel { font-size: 10px; fill: #1c2333; font-weight: 600; }
.chart .limit { stroke: #9aa3b5; stroke-width: 2; }
.chart .failmark { font-size: 9px; fill: #c2263a; font-weight: 700; }
.chart .val { font-size: 10px; font-weight: 700; fill: #1c2333; }
.speed th, .speed td { padding: 1.6mm 2.5mm; border-bottom: 1px solid #edf0f5; text-align: right; font-variant-numeric: tabular-nums; }
.speed th:first-child { text-align: left; }
.speed td.best, .qtable td.best { font-weight: 700; color: #13693a; }
.note { font-size: 8.6pt; color: #4a5368; }
.qtable th { white-space: nowrap; }
.qtable th, .qtable td { padding: 1.6mm 2.5mm; border-bottom: 1px solid #edf0f5; text-align: center; font-variant-numeric: tabular-nums; }
.qtable th:first-child, .qtable td:first-child { text-align: left; }
.qtable td.conf { text-align: left; font-size: 8pt; color: #5b6478; }
.qtable tr.avg td { font-weight: 700; border-top: 2px solid #dfe3ec; }
.subs { table-layout: fixed; }
.subs th, .subs td { padding: 1.4mm 2mm; text-align: left; }
.subs thead th { font-size: 8.6pt; }
.subs tbody th { width: 30mm; font-weight: 600; color: #4a5368; }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 1.5mm; }
.sbar { position: relative; height: 15px; background: #eef1f6; border-radius: 4px; overflow: hidden; }
.sfill { height: 100%; opacity: .9; }
.sbar span { position: absolute; right: 1.2mm; top: 2px; font-size: 7.6pt; line-height: 11px; font-weight: 700; color: #1c2333; background: rgba(255,255,255,.9); padding: 0 1.4mm; border-radius: 3px; }
.apps h2 { margin-bottom: 2mm; }
.spec { font-size: 8.4pt; color: #5b6478; }
.app { border-left: 4px solid; background: #f8f9fc; border-radius: 0 6px 6px 0; padding: 2.6mm 3.5mm; margin-bottom: 3.2mm; break-inside: avoid; }
.apphead { display: flex; align-items: baseline; gap: 3mm; margin-bottom: 1.8mm; }
.apphead b { font-size: 11pt; }
.score { font-size: 15pt; font-weight: 800; color: #0f1729; }
.score small { font-size: 8pt; color: #7a8396; font-weight: 600; }
.subs-inline { margin-left: auto; font-size: 7.8pt; color: #5b6478; font-variant-numeric: tabular-nums; }
.rank { font-size: 7.5pt; font-weight: 800; padding: .4mm 1.8mm; border-radius: 8px; background: #e3e7ef; color: #4a5368; }
.rank.r1 { background: #fff1cc; color: #8a5a00; }
.appbody { display: grid; grid-template-columns: 96mm 1fr; gap: 4mm; align-items: start; }
.appbody img { width: 100%; height: 60mm; object-fit: cover; object-position: top left; border-radius: 4px; border: 1px solid #dfe3ec; }
.appbody p { font-size: 8.7pt; margin: 0; }
.band-tag { font-size: 7.4pt; letter-spacing: .08em; text-transform: uppercase; color: #6b7487; margin-bottom: 3mm; font-weight: 600; }
.mini { margin-top: 1mm; }
.mini th, .mini td { padding: 1.3mm 1mm; border-top: 1px solid rgba(15,23,41,.08); font-size: 8.4pt; text-align: right; }
.mini thead th { border-top: none; font-size: 7.4pt; color: #5b6478; text-transform: uppercase; letter-spacing: .04em; }
.mini tbody th { text-align: left; font-weight: 500; color: #4a5368; white-space: nowrap; }
.mini td { font-size: 12pt; font-weight: 700; color: #0f1729; white-space: nowrap; }
h1.sect { font-size: 30pt; margin-top: 2mm; }
.divider .kicker { margin-top: 10mm; }
.dstats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; margin: 6mm 0 7mm; }
.dstat { border-top: 4px solid; background: #f6f7fb; border-radius: 6px; padding: 3.5mm 4mm; display: grid; grid-template-columns: auto 1fr; gap: 1mm 3mm; align-items: baseline; }
.dstat > div { grid-column: 1 / -1; font-weight: 700; font-size: 12pt; margin-bottom: 1mm; }
.dstat b { font-size: 14pt; white-space: nowrap; }
.dstat span { font-size: 8.3pt; color: #4a5368; }
.cmp thead th { text-align: left; font-size: 8.6pt; color: #0f1729; padding: 1.5mm 3mm 1.5mm 0; border-bottom: 2px solid #dfe3ec; }
.cmp td { padding-right: 4mm; vertical-align: top; font-size: 8.8pt; }
.cmp th { width: 24mm; }
.cmp.three td { font-size: 7.9pt; padding-right: 3mm; }
.cmp.three thead th { font-size: 8pt; }
.glance th, .glance td { text-align: center; }
.glance th:first-child, .glance td:first-child { text-align: left; }
.cap { font-size: 8.2pt; color: #6b7487; margin-top: -2mm; }
"""


# --------------------------------------------------------------------------- render
def find_chrome(explicit: str | None) -> str:
    cands = [explicit, os.environ.get("CHROME"),
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chrome")]
    for c in cands:
        if c and Path(c).exists():
            return c
    sys.exit("Chrome not found: pass --chrome PATH")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome")
    ap.add_argument("--keep-html", action="store_true")
    a = ap.parse_args()
    doc = build_html([load_model(m) for m in MODELS])
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "report.html"
        src.write_text(doc, encoding="utf-8")
        if a.keep_html:
            shutil.copy(src, OUT.with_suffix(".html"))
        subprocess.run([find_chrome(a.chrome), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={Path(td) / 'profile'}", f"--print-to-pdf={OUT}", src.as_uri()],
                       check=True, capture_output=True, timeout=180)
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
