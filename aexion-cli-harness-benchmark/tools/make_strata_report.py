"""
make_strata_report.py - Build results/benchmark_comparison_report_strata.pdf

Reads (all in the repo):
  results/strata-aexion-interactive/results.json   AEXION-CLI run (interactive, 64K)
  results/strata-oc-pi-interactive/results.json    opencode + pi run (interactive, 64K)
  results/strata-html-quality/scores.json          blind, browser-tested HTML app scores
  results/strata-html-quality/screenshots/*.png    one screenshot per app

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
OUT = RES / "benchmark_comparison_report_strata.pdf"
QUAL = RES / "strata-html-quality"

HARNESSES = ["aexion-cli", "opencode", "pi"]
LABEL = {"aexion-cli": "AEXION-CLI", "opencode": "opencode", "pi": "pi"}
VERSION = {"aexion-cli": "2.1.2", "opencode": "2.4.3", "pi": "1.7.0"}
COLOR = {"aexion-cli": "#4f46e5", "opencode": "#d97706", "pi": "#0f9488"}
SOFT = {"aexion-cli": "#eef0fe", "opencode": "#fdf3e4", "pi": "#e6f6f4"}
PY_LIMIT, HTML_LIMIT = 300, 900
HTML_TASKS = ["T11_KANBAN_BOARD", "T12_MARKDOWN_EDITOR", "T13_POMODORO_HABIT", "T14_INVOICE_GENERATOR"]

e = html.escape


# --------------------------------------------------------------------------- data
def load() -> tuple[dict, list[str], dict]:
    runs = {}
    for folder in ("strata-aexion-interactive", "strata-oc-pi-interactive"):
        for r in json.loads((RES / folder / "results.json").read_text(encoding="utf-8"))["results"]:
            runs.setdefault(r["harness"], {})[r["task_id"]] = r
    tasks = sorted(runs["aexion-cli"])
    quality = json.loads((QUAL / "scores.json").read_text(encoding="utf-8"))
    return runs, tasks, quality


def short(task_id: str) -> str:
    n, *rest = task_id.split("_")
    return f"{n} " + " ".join(w.capitalize() if w not in ("JSON", "LRU") else w for w in rest).replace("Json", "JSON")


def fmt_s(s: float) -> str:
    return f"{s:.0f} s" if s < 600 else f"{s / 60:.1f} min"


def fmt_min(s: float) -> str:
    return f"{s / 60:.1f} min"


def outcome(r: dict) -> tuple[str, str]:
    """(css class, label) for one task result."""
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
def duration_chart(runs: dict, tasks: list[str]) -> str:
    """Grouped horizontal bars per task on a log time axis, with the task's time limit marked."""
    W, left, right, top = 720, 168, 20, 26
    row_h, bar_h = 34, 8
    H = top + row_h * len(tasks) + 30
    lo, hi = math.log10(10), math.log10(1000)
    x = lambda s: left + (math.log10(max(min(s, 1000), 10)) - lo) / (hi - lo) * (W - left - right)
    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Time per task">']
    for tick in (10, 30, 100, 300, 1000):
        tx = x(tick)
        parts.append(f'<line x1="{tx:.1f}" y1="{top - 6}" x2="{tx:.1f}" y2="{H - 26}" class="grid"/>'
                     f'<text x="{tx:.1f}" y="{H - 10}" class="tick" text-anchor="middle">{tick} s</text>')
    for i, t in enumerate(tasks):
        y0 = top + i * row_h
        if i % 2 == 0:
            parts.append(f'<rect x="0" y="{y0 - 3}" width="{W}" height="{row_h}" class="band"/>')
        parts.append(f'<text x="{left - 10}" y="{y0 + row_h / 2}" class="rowlabel" text-anchor="end" dominant-baseline="middle">{e(short(t))}</text>')
        limit = HTML_LIMIT if t in HTML_TASKS else PY_LIMIT
        lx = x(limit)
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


def quality_chart(q: dict) -> str:
    """Grouped vertical bars: score out of 100 per HTML task per harness."""
    W, H, left, bottom, top = 720, 250, 36, 40, 16
    gw = (W - left - 10) / len(HTML_TASKS)
    bw = 34
    y = lambda v: top + (1 - v / 100) * (H - top - bottom)
    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="HTML quality scores">']
    for v in (0, 25, 50, 75, 100):
        parts.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{W - 10}" y2="{y(v):.1f}" class="grid"/>'
                     f'<text x="{left - 6}" y="{y(v) + 3:.1f}" class="tick" text-anchor="end">{v}</text>')
    for i, t in enumerate(HTML_TASKS):
        gx = left + i * gw + (gw - 3 * bw - 2 * 8) / 2
        for j, h in enumerate(HARNESSES):
            s = q["tasks"][t]["scores"][h]["total"]
            bx = gx + j * (bw + 8)
            parts.append(f'<rect x="{bx:.1f}" y="{y(s):.1f}" width="{bw}" height="{y(0) - y(s):.1f}" rx="3" fill="{COLOR[h]}"/>'
                         f'<text x="{bx + bw / 2:.1f}" y="{y(s) - 5:.1f}" class="val" text-anchor="middle">{s}</text>')
        parts.append(f'<text x="{left + i * gw + gw / 2:.1f}" y="{H - 16}" class="rowlabel" text-anchor="middle">{e(q["tasks"][t]["title"])}</text>')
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


# --------------------------------------------------------------------------- pages
def img(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def page(body: str, cls: str = "") -> str:
    return f'<section class="page {cls}">{body}</section>'


def build_html(runs: dict, tasks: list[str], q: dict) -> str:
    S = summary(runs, tasks)
    QT = quality_totals(q)
    qavg = {h: QT[h]["total"] / len(HTML_TASKS) for h in HARNESSES}
    best_pass = max(HARNESSES, key=lambda h: S[h]["passed"])
    best_q = max(HARNESSES, key=lambda h: qavg[h])
    oc_wo12 = (QT["opencode"]["total"] - q["tasks"]["T12_MARKDOWN_EDITOR"]["scores"]["opencode"]["total"]) / 3

    def legend():
        return '<div class="legend">' + "".join(
            f'<span><i style="background:{COLOR[h]}"></i>{LABEL[h]} {VERSION[h]}</span>' for h in HARNESSES) + "</div>"

    # ---- cover / executive summary
    cards = []
    for h in HARNESSES:
        s = S[h]
        cards.append(f"""
        <div class="card" style="border-top-color:{COLOR[h]};background:{SOFT[h]}">
          <div class="cname" style="color:{COLOR[h]}">{LABEL[h]}</div>
          <div class="cver">v{VERSION[h]} · interactive</div>
          <div class="metric"><b>{s['passed']}/{s['n']}</b><span>tasks passed</span></div>
          <div class="metric"><b>{qavg[h]:.0f}</b><span>web-app quality /100</span></div>
          <div class="metric"><b>{fmt_min(s['py_total'])}</b><span>total, 10 Python tasks</span></div>
          <div class="metric"><b>{fmt_s(s['avg'])}</b><span>average per task</span></div>
        </div>""")
    py_ratio = S["aexion-cli"]["py_total"] / min(S["opencode"]["py_total"], S["pi"]["py_total"])
    cover = f"""
      <div class="kicker">Coding-agent harness benchmark · Strata edition</div>
      <h1>AEXION-CLI vs opencode vs pi<br><span>on one local model, one machine, the same 14 tasks</span></h1>
      <p class="lede">Three coding-agent harnesses drove the same quantised model,
      <b>Qwen3.8-Flash-Next IQ3_S</b>, served by <b>Strata</b> on a Mac Studio M3 Ultra.
      Each harness ran in its normal interactive mode with a 64K context, a fresh session per task and
      the same time limits. The model is fixed, so the differences come from the harness: its prompts,
      tools, context handling and when it decides it is done.</p>
      <div class="cards">{''.join(cards)}</div>
      <div class="verdict">
        <h3>Bottom line</h3>
        <ul>
          <li><b>{LABEL[best_pass]} was the most reliable.</b> It passed all {S[best_pass]['n']} tasks. opencode passed {S['opencode']['passed']} and pi passed {S['pi']['passed']}.</li>
          <li><b>{LABEL[best_q]} built the best web apps.</b> A blind, browser-tested review gave it an average of {qavg[best_q]:.0f}/100,
              and it won {QT[best_q]['wins']} of 4 tasks. AEXION-CLI averaged {qavg['aexion-cli']:.0f} (won {QT['aexion-cli']['wins']}). opencode averaged {qavg['opencode']:.0f},
              or {oc_wo12:.0f} without its empty T12.</li>
          <li><b>opencode and pi were faster on small tasks.</b> AEXION-CLI took {py_ratio:.1f}× as long on the ten Python tasks
              ({fmt_min(S['aexion-cli']['py_total'])}, against {fmt_min(S['opencode']['py_total'])} for opencode and {fmt_min(S['pi']['py_total'])} for pi), but it was the only harness to
              pass all four web-app tasks.</li>
          <li><b>Every number here comes from a single run.</b> The close calls (T11, T14) could flip on a rerun, but the overall pattern is consistent.</li>
        </ul>
      </div>
      <div class="toc"><b>In this report</b>
        <span>2 · Setup and fairness controls</span><span>3 · Correctness</span><span>4 · Speed</span>
        <span>5 · Web-app quality (blind review)</span><span>6–9 · Each web app, with screenshots</span><span>10 · Limits and how to reproduce</span></div>
      <div class="meta">2026-12-01 to 2026-12-02 · Strata Terminal 0.2.23, preset IQ3_S 64K · Mac Studio M3 Ultra, 96 GB · macOS 27.0.1</div>
    """

    # ---- setup & fairness
    setup = f"""
      <h2>Setup and fairness controls</h2>
      <p>A harness comparison only means something if the model, the server and the limits are the same for everyone.
      These are the settings each harness actually used. They were checked against the request logs and a logging proxy, not just the config files.</p>
      <table class="kv">
        <tr><th>Model</th><td>qwen3.8-flash-next-iq3_s (Qwen3.8-Flash-Next, IQ3_S quantisation), the same file for every harness</td></tr>
        <tr><th>Server</th><td>Strata Terminal 0.2.23, preset <code>IQ3_S 64K</code>: 65,536-token context, one slot, OpenAI-compatible API on 127.0.0.1:8080</td></tr>
        <tr><th>Hardware</th><td>Mac Studio M3 Ultra, 96 GB unified memory, macOS 27.0.1. One harness and one task at a time.</td></tr>
        <tr><th>Mode</th><td>Each harness's own interactive UI, driven in a pseudo-terminal: a fresh session per task, the task as the first message, and auto-approval of tool use</td></tr>
        <tr><th>Context</th><td>64K for all three. AEXION: <code>/context 64k</code>, with "Context length set to: 64K" in every log. opencode: <code>limit.context 65536</code>, input 49,152. pi: <code>contextWindow 65536</code>.</td></tr>
        <tr><th>Reply cap</th><td>16,384 tokens per reply for all three. That's AEXION's fixed minimum, and opencode and pi were raised from 8,192 to match.</td></tr>
        <tr><th>Time limits</th><td>{PY_LIMIT} s per Python task (T01–T10) and {HTML_LIMIT} s per web-app task (T11–T14). At the limit the agent is killed and its files are judged as they stand.</td></tr>
        <tr><th>Sampling</th><td>Each harness's default. AEXION sends temperature 0.7. opencode and pi send none, so they get Strata's default of 1.0 (top_p 0.95, top_k 20).</td></tr>
        <tr><th>Pass/fail judge</th><td>The benchmark's own checker. T01–T10 run hidden tests, and protected test files are checksummed. T11–T14 only check keywords and balanced JavaScript, which is why the separate quality review exists.</td></tr>
      </table>
      <h3>Problems found and fixed before these results</h3>
      <div class="fixes">
        <div><b>AEXION had only 16K of input in one-shot mode.</b> <code>axion -a</code> guesses a 32K window for any qwen3 model and keeps 16K free for the reply,
          so it silently truncated its own context. That first run was thrown away, and AEXION was rerun in its interactive REPL with <code>/context 64k</code>.</div>
        <div><b>opencode kept working after its time limit.</b> Its interactive UI hands the agent to a shared background service.
          Killing the UI didn't stop the agent: it kept editing files and sharing the GPU with pi, which became up to 10× slower. Any new service also resumed unfinished sessions.
          That run was thrown away. opencode now runs with <code>--standalone</code>, and any session that doesn't finish is deleted.</div>
        <div><b>opencode and pi could write only 8,192 tokens per reply</b> while AEXION could write 16,384. A complete web app is about 10–12K tokens, so the
          lower cap could cut a file off partway. All three now have the same 16,384 cap.</div>
        <div><b>Nothing else used the server during any run.</b> This was checked against opencode's session database, pi's session files, Ollama
          (no model loaded) and Strata's slot status.</div>
      </div>
    """

    # ---- correctness
    rows = []
    for t in tasks:
        cat = runs["aexion-cli"][t].get("category", "")
        cells = []
        for h in HARNESSES:
            r = runs[h][t]
            c, lab = outcome(r)
            cells.append(f'<td><span class="pill {c}">{lab}</span><span class="t">{fmt_s(r["duration_sec"])}</span></td>')
        rows.append(f'<tr><td class="task">{e(short(t))}</td><td class="cat">{e(cat)}</td>{"".join(cells)}</tr>')
    tot = "".join(f'<td><b>{S[h]["passed"]}/{S[h]["n"]}</b> · avg {fmt_s(S[h]["avg"])}</td>' for h in HARNESSES)
    head = "".join(f'<th style="color:{COLOR[h]}">{LABEL[h]}</th>' for h in HARNESSES)
    correctness = f"""
      <h2>Correctness: which tasks passed</h2>
      <p>Ten Python tasks (bug fixes, refactors, algorithms, a JSON parser, a thread-safe cache) and four single-file web apps.
      <span class="pill pass-limit">PASS*</span> means the agent was still working when it was killed at the limit, but the files it had already written passed.</p>
      <table class="matrix"><thead><tr><th>Task</th><th>Category</th>{head}</tr></thead>
      <tbody>{''.join(rows)}</tbody><tfoot><tr><td colspan="2">Total</td>{tot}</tr></tfoot></table>
      <h3>Every failure, explained</h3>
      <ul class="tight">
        <li><b>opencode, T12 Markdown editor (FAIL).</b> The model reasoned for about 10K tokens, wrote "Writing the complete app now:", and ended its turn without making the call to write the file. The file is still the 140-byte placeholder.</li>
        <li><b>pi, T07 JSON parser (TIMEOUT).</b> It was still iterating on its parser at 300 s.</li>
        <li><b>pi, T13 Pomodoro (TIMEOUT).</b> It counts as a failure only because the file never contains the word "checkbox", which is a judge keyword. The app works, and it scored best of the three in the quality review.</li>
      </ul>
    """

    # ---- speed
    def speed_row(label, key, f=fmt_min):
        vals = {h: S[h][key] for h in HARNESSES}
        best = min(vals.values())
        return "<tr><th>" + label + "</th>" + "".join(
            f'<td class="{"best" if v == best else ""}">{f(v)}</td>' for v in vals.values()) + "</tr>"
    speed = f"""
      <h2>Speed: time to finish each task</h2>
      <p>The time axis is logarithmic. Filled bars passed and outlined bars failed. The grey tick marks each task's time limit, and a bar at the tick means the agent was stopped there.
      The model and hardware are the same for everyone, so time differences come from how much each harness asks the model to do: extra turns, reading files,
      self-testing, and when it decides it is finished.</p>
      {legend()}
      {duration_chart(runs, tasks)}
      <table class="speed"><thead><tr><th></th>{head}</tr></thead><tbody>
        {speed_row("Ten Python tasks, total", "py_total")}
        {speed_row("Ten Python tasks, median", "py_median", fmt_s)}
        {speed_row("Four web apps, total", "web_total")}
      </tbody></table>
      <p class="note">This benchmark doesn't measure why one harness is faster than another. The per-task logs show each harness's tool calls if you want to look.
      On the web apps, all three harnesses used most of their 15 minutes, and several were still polishing when they were stopped.</p>
    """

    # ---- quality overview
    qhead = "".join(f'<th style="color:{COLOR[h]}">{LABEL[h]}</th>' for h in HARNESSES)
    qrows = []
    for t in HTML_TASKS:
        sc = q["tasks"][t]["scores"]
        qrows.append(f'<tr><td class="task">{e(q["tasks"][t]["title"])}</td>' + "".join(
            f'<td class="{"best" if sc[h]["rank"] == 1 else ""}">{sc[h]["total"]}</td>' for h in HARNESSES)
            + f'<td class="conf">{e(q["tasks"][t]["confidence"])}</td></tr>')
    qrows.append('<tr class="avg"><td>Average</td>' + "".join(
        f'<td>{qavg[h]:.1f}</td>' for h in HARNESSES) + "<td></td></tr>")
    quality = f"""
      <h2>Web-app quality: blind, browser-tested review</h2>
      <p>The pass/fail judge only checks keywords in the web-app tasks, so every app was also tested in a real browser and scored out of 100.
      For each task the three apps were renamed A, B and C in a random order, and no harness names appeared in the code. One reviewer per task
      (Claude Opus 5.5) wrote a single Puppeteer test script and ran it against all three apps in headless Chrome. The tests used real typing,
      HTML5 drag-and-drop, reloads, export and import, a fake clock for timers and midnight, print-media rendering and XSS attempts.
      The reviewer also looked at screenshots. Scores were locked in before the A/B/C mapping was revealed.</p>
      {legend()}
      {quality_chart(q)}
      <div class="two">
        <table class="qtable"><thead><tr><th>Task</th>{qhead}<th>Judge's confidence</th></tr></thead><tbody>{''.join(qrows)}</tbody></table>
      </div>
      <h3>Where the points came from (all four apps added together)</h3>
      {subscore_bars(QT)}
      <p class="note">Rubric: functionality 50 (each spec requirement working when tested), robustness 20 (console errors, edge cases, persistence, input handling),
      UI and visual quality 20, code quality 10. opencode's low average is mostly its empty T12. On the three apps it did write, it averaged {oc_wo12:.0f}.</p>
    """

    # ---- per-app pages
    app_pages = []
    for t in HTML_TASKS:
        tq = q["tasks"][t]
        order = sorted(HARNESSES, key=lambda h: tq["scores"][h]["rank"])
        blocks = []
        for h in order:
            s = tq["scores"][h]
            shot = QUAL / "screenshots" / f"{t}_{h}.png"
            medal = ["1st", "2nd", "3rd"][s["rank"] - 1]
            blocks.append(f"""
            <div class="app" style="border-left-color:{COLOR[h]}">
              <div class="apphead"><span class="rank r{s['rank']}">{medal}</span>
                <b style="color:{COLOR[h]}">{LABEL[h]}</b><span class="score">{s['total']}<small>/100</small></span>
                <span class="subs-inline">F {s['functionality']}/50 · R {s['robustness']}/20 · UI {s['ui']}/20 · C {s['code']}/10</span></div>
              <div class="appbody"><img src="{img(shot)}" alt="{e(LABEL[h])} {e(tq['title'])}"><p>{e(s['notes'])}</p></div>
            </div>""")
        app_pages.append(page(f"""
          <h2>{e(t.split("_")[0])} · {e(tq['title'][0].upper() + tq['title'][1:])}</h2>
          <p class="spec">Run outcome: {' · '.join(f"{LABEL[h]} {outcome(runs[h][t])[1]} in {fmt_s(runs[h][t]['duration_sec'])}" for h in HARNESSES)}</p>
          {''.join(blocks)}
        """, "apps"))

    # ---- caveats & reproduce
    caveats = f"""
      <h2>Limits of this study</h2>
      <ul>
        <li><b>One run per harness.</b> LLM agents vary from run to run. The web-app tasks especially could reorder on a rerun where scores are within a few points (T11: 95 against 94; T14: 91 against 89).</li>
        <li><b>One reviewer per web app.</b> The review was blind and every deduction cites a test or a line of code, but it is still one model's judgement. Two reviewers per task would tighten it.</li>
        <li><b>Different temperatures.</b> These are the harnesses' own defaults: AEXION 0.7, opencode and pi 1.0. A lower temperature may help with long, exact output.</li>
        <li><b>One model and one machine.</b> These results describe these harnesses driving Qwen3.8-Flash-Next IQ3_S. With a stronger or weaker model, or a different server, the ranking could change.</li>
        <li><b>Time limits shape the web-app results.</b> Several agents were still working when stopped at 15 minutes, and a longer limit could change those outcomes.</li>
        <li><b>The built-in web-app judge is weak.</b> It only checks keywords. It failed a working pi app and passed timed-out ones, which is why the quality review matters more for T11–T14.</li>
      </ul>
      <h2>Reproduce</h2>
      <ol>
        <li>Start Strata: <code>strata launch --preset "IQ3_S 64K"</code>, then <code>strata connect opencode --write</code> and <code>strata connect pi --write</code>.
            Raise the reply cap to 16,384 in both configs, and set opencode's input limit to 49,152.</li>
        <li>AEXION: <code>results/strata-aexion-interactive/run_aexion_repl.sh</code>. opencode and pi: <code>results/strata-oc-pi-interactive/run_oc_pi_tui.sh</code>.</li>
        <li>This report: <code>python tools/make_strata_report.py</code>. It needs Google Chrome.</li>
      </ol>
      <h3>Files</h3>
      <table class="kv">
        <tr><th>Runs</th><td><code>results/strata-aexion-interactive/</code> and <code>results/strata-oc-pi-interactive/</code>: results.json, report.md, a log per task and the generated apps</td></tr>
        <tr><th>Quality review</th><td><code>results/strata-html-quality/</code>: scores.json (scores and findings), blind_mapping.json, screenshots</td></tr>
        <tr><th>Discarded run</th><td><code>results/strata/</code>: the first one-shot run, kept for the record and marked as unfair (AEXION had only 16K of input)</td></tr>
        <tr><th>Drivers</th><td><code>adapters.py</code>: <code>run_repl_harness</code> (AEXION REPL) and <code>run_tui_harness</code> (opencode and pi interactive UIs)</td></tr>
      </table>
    """

    css = CSS
    pages = [page(cover, "cover"), page(setup), page(correctness), page(speed), page(quality), *app_pages, page(caveats)]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Harness benchmark on Strata: AEXION-CLI, opencode, pi</title><style>{css}</style></head>
<body>{''.join(pages)}</body></html>"""


CSS = r"""
@page { size: A4; margin: 15mm 15mm 16mm 15mm;
  @bottom-left { content: "Coding-agent harness benchmark · Strata · Qwen3.8-Flash-Next IQ3_S"; font: 7.5pt "Segoe UI", Arial, sans-serif; color: #8a93a6; }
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
.appbody img { width: 100%; border-radius: 4px; border: 1px solid #dfe3ec; }
.appbody p { font-size: 8.7pt; margin: 0; }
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
    runs, tasks, q = load()
    doc = build_html(runs, tasks, q)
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
