"""
html_tasks.py - Self-contained HTML/CSS/JS app tasks (beautiful UI).

These tasks are judged STATICALLY (see evaluator._verify_html) because the harness
has no browser. The agent must produce ONE index.html that is a complete, working,
self-contained web app (no external CDNs, no build step). The judge checks:
  - exactly one .html file, non-trivial size
  - required markup: doctype, html, head, body, style, script
  - every feature keyword the task declares is present
  - the inline JS is balanced (braces/brackets/parens) so it would not crash on load

Each task's `reference` carries a `__features__` list (the required keywords) plus a
`__solution__` string (a known-good index.html) used by `--self-test` to prove the
judge passes a correct solution and fails the empty starting file.
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BenchmarkTask:
    task_id: str
    category: str
    prompt: str
    files: dict[str, str]
    verification_cmd: list[str]
    reference: dict[str, Optional[str]] = field(default_factory=dict)
    verify_kind: str = "python"

    @property
    def protected_files(self) -> list[str]:
        return [p for p in self.files if p.rsplit("/", 1)[-1].startswith("test_")]

    @property
    def editable_files(self) -> list[str]:
        return [p for p in self.files if p not in self.protected_files]

# ---------------------------------------------------------------------------
# Shared CSS/JS building blocks (kept small; the agent writes its own)
# ---------------------------------------------------------------------------

_KANBAN_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kanban Task Board</title>
<style>
  :root { --bg:#0f172a; --card:#1e293b; --accent:#38bdf8; --text:#e2e8f0; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: system-ui, sans-serif; background: var(--bg); color: var(--text); min-height: 100vh; padding: 24px; }
  header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
  h1 { font-size: 1.5rem; }
  .board { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
  .column { background: var(--card); border-radius: 12px; padding: 12px; min-height: 300px; }
  .column h2 { font-size: 0.9rem; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 12px; color: var(--accent); }
  .card { background: #334155; border-radius: 8px; padding: 12px; margin-bottom: 8px; cursor: grab; }
  .card.dragging { opacity: 0.5; }
  .column.drag-over { outline: 2px dashed var(--accent); }
  .add-row { display: flex; gap: 8px; margin-top: 12px; }
  .add-row input { flex: 1; padding: 8px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: var(--text); }
  .add-row button { padding: 8px 14px; border-radius: 6px; border: none; background: var(--accent); color: #0f172a; font-weight: 600; cursor: pointer; }
  .toolbar button { padding: 8px 14px; border-radius: 6px; border: 1px solid #475569; background: transparent; color: var(--text); cursor: pointer; }
  .toolbar button:hover { background: #334155; }
</style>
</head>
<body>
<header>
  <h1>Kanban Task Board</h1>
  <div class="toolbar">
    <button id="exportBtn">Export JSON</button>
    <button id="importBtn">Import JSON</button>
    <input type="file" id="importFile" accept="application/json" style="display:none">
  </div>
</header>
<div class="board" id="board">
  <div class="column" data-col="todo"><h2>To Do</h2><div class="cards"></div>
    <div class="add-row"><input placeholder="New task…"><button>+</button></div></div>
  <div class="column" data-col="doing"><h2>Doing</h2><div class="cards"></div>
    <div class="add-row"><input placeholder="New task…"><button>+</button></div></div>
  <div class="column" data-col="done"><h2>Done</h2><div class="cards"></div>
    <div class="add-row"><input placeholder="New task…"><button>+</button></div></div>
</div>
<script>
const STORAGE_KEY = "kanban_board_v1";
let state = { todo: [], doing: [], done: [] };

function load() {
  try { const raw = localStorage.getItem(STORAGE_KEY); if (raw) state = JSON.parse(raw); } catch(e) {}
}
function save() { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }

function render() {
  document.querySelectorAll(".column").forEach(col => {
    const key = col.dataset.col;
    const cards = col.querySelector(".cards");
    cards.innerHTML = "";
    state[key].forEach((text, idx) => {
      const el = document.createElement("div");
      el.className = "card";
      el.textContent = text;
      el.draggable = true;
      el.dataset.col = key;
      el.dataset.idx = idx;
      el.addEventListener("dragstart", e => { e.dataTransfer.setData("text/plain", JSON.stringify({col:key, idx})); el.classList.add("dragging"); });
      el.addEventListener("dragend", () => el.classList.remove("dragging"));
      cards.appendChild(el);
    });
  });
}

document.querySelectorAll(".column").forEach(col => {
  col.addEventListener("dragover", e => { e.preventDefault(); col.classList.add("drag-over"); });
  col.addEventListener("dragleave", () => col.classList.remove("drag-over"));
  col.addEventListener("drop", e => {
    e.preventDefault(); col.classList.remove("drag-over");
    try {
      const {col: from, idx} = JSON.parse(e.dataTransfer.getData("text/plain"));
      const to = col.dataset.col;
      const [item] = state[from].splice(idx, 1);
      state[to].push(item);
      save(); render();
    } catch(err) {}
  });
  const input = col.querySelector("input");
  const btn = col.querySelector("button");
  btn.addEventListener("click", () => {
    const v = input.value.trim();
    if (!v) return;
    state[col.dataset.col].push(v);
    input.value = "";
    save(); render();
  });
});

document.getElementById("exportBtn").addEventListener("click", () => {
  const blob = new Blob([JSON.stringify(state, null, 2)], {type: "application/json"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "kanban_backup.json";
  a.click();
});
document.getElementById("importBtn").addEventListener("click", () => document.getElementById("importFile").click());
document.getElementById("importFile").addEventListener("change", e => {
  const f = e.target.files[0];
  if (!f) return;
  const r = new FileReader();
  r.onload = () => { try { state = JSON.parse(r.result); save(); render(); } catch(err) {} };
  r.readAsText(f);
});

load(); render();
</script>
</body>
</html>
"""

_MARKDOWN_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Markdown Note & Scratchpad</title>
<style>
  :root { --bg:#fafafa; --panel:#fff; --border:#e5e7eb; --accent:#6366f1; --text:#1f2937; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: system-ui, sans-serif; background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; }
  header { padding: 12px 20px; background: var(--panel); border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; }
  h1 { font-size: 1.1rem; }
  .stats { font-size: 0.85rem; color: #6b7280; }
  .split { flex: 1; display: grid; grid-template-columns: 1fr 1fr; }
  .pane { padding: 20px; overflow: auto; }
  .pane.editor { background: var(--panel); border-right: 1px solid var(--border); }
  .pane.preview { background: #f9fafb; }
  textarea { width: 100%; height: 100%; border: none; outline: none; resize: none; font-family: ui-monospace, monospace; font-size: 14px; line-height: 1.6; color: var(--text); }
  .preview h1, .preview h2, .preview h3 { margin: 0.6em 0 0.3em; }
  .preview p { margin: 0.5em 0; line-height: 1.6; }
  .preview code { background: #e5e7eb; padding: 2px 5px; border-radius: 4px; font-size: 0.9em; }
  .preview pre { background: #1f2937; color: #e5e7eb; padding: 12px; border-radius: 8px; overflow-x: auto; }
  .preview pre code { background: none; padding: 0; }
  .preview ul, .preview ol { padding-left: 1.4em; }
  .preview blockquote { border-left: 3px solid var(--accent); padding-left: 12px; color: #6b7280; }
  .preview a { color: var(--accent); }
  .btn { padding: 8px 16px; border-radius: 6px; border: none; background: var(--accent); color: #fff; font-weight: 600; cursor: pointer; }
  .btn:hover { opacity: 0.9; }
</style>
</head>
<body>
<header>
  <h1>Markdown Note & Scratchpad</h1>
  <div style="display:flex;gap:12px;align-items:center">
    <span class="stats" id="stats">0 words</span>
    <button class="btn" id="downloadBtn">Download .md</button>
  </div>
</header>
<div class="split">
  <div class="pane editor"><textarea id="editor" placeholder="Type markdown here…"></textarea></div>
  <div class="pane preview" id="preview"></div>
</div>
<script>
const editor = document.getElementById("editor");
const preview = document.getElementById("preview");
const stats = document.getElementById("stats");
const STORAGE_KEY = "markdown_note_v1";

function mdToHtml(src) {
  let html = src
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/```([\\s\\S]*?)```/g, (m, code) => "<pre><code>" + code.trim() + "</code></pre>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/^### (.+)$/gm, "<h3>$1</h3>")
    .replace(/^## (.+)$/gm, "<h2>$1</h2>")
    .replace(/^# (.+)$/gm, "<h1>$1</h1>")
    .replace(/^&gt; (.+)$/gm, "<blockquote>$1</blockquote>")
    .replace(/\\*\\*([^*]+)\\*\\*/g, "<strong>$1</strong>")
    .replace(/\\*([^*]+)\\*/g, "<em>$1</em>")
    .replace(/^\\[?\\d+\\. (.+)$/gm, "<li>$1</li>")
    .replace(/^\\* (.+)$/gm, "<li>$1</li>")
    .replace(/\\n\\n/g, "</p><p>")
    .replace(/\\n/g, "<br>");
  return "<p>" + html + "</p>";
}

function update() {
  preview.innerHTML = mdToHtml(editor.value);
  const words = editor.value.trim() ? editor.value.trim().split(/\\s+/).length : 0;
  stats.textContent = words + " words";
  localStorage.setItem(STORAGE_KEY, editor.value);
}

editor.addEventListener("input", update);
document.getElementById("downloadBtn").addEventListener("click", () => {
  const blob = new Blob([editor.value], {type: "text/markdown"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "note.md";
  a.click();
});

editor.value = localStorage.getItem(STORAGE_KEY) || "";
update();
</script>
</body>
</html>
"""

_POMODORO_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pomodoro & Habit Tracker</title>
<style>
  :root { --bg:#0f172a; --card:#1e293b; --accent:#f59e0b; --green:#22c55e; --text:#e2e8f0; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: system-ui, sans-serif; background: var(--bg); color: var(--text); min-height: 100vh; padding: 24px; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; max-width: 900px; margin: 0 auto; }
  .card { background: var(--card); border-radius: 16px; padding: 24px; }
  h2 { font-size: 1rem; text-transform: uppercase; letter-spacing: 1px; color: var(--accent); margin-bottom: 16px; }
  .timer { font-size: 4rem; font-weight: 700; text-align: center; font-variant-numeric: tabular-nums; }
  .controls { display: flex; gap: 8px; justify-content: center; margin-top: 16px; }
  .controls button { padding: 10px 20px; border-radius: 8px; border: none; font-weight: 600; cursor: pointer; }
  .btn-start { background: var(--green); color: #0f172a; }
  .btn-reset { background: #475569; color: var(--text); }
  .settings { display: flex; gap: 12px; margin-top: 16px; }
  .settings label { font-size: 0.85rem; }
  .settings input { width: 60px; padding: 6px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: var(--text); }
  .heatmap { display: grid; grid-template-rows: repeat(7, 1fr); grid-auto-flow: column; gap: 3px; margin-top: 12px; }
  .cell { width: 14px; height: 14px; border-radius: 3px; background: #334155; }
  .cell.l1 { background: #166534; } .cell.l2 { background: #15803d; } .cell.l3 { background: #22c55e; }
  .streak { font-size: 1.2rem; font-weight: 700; color: var(--green); margin-top: 12px; }
  .check-row { display: flex; align-items: center; gap: 8px; margin-top: 12px; }
  .check-row input { width: 20px; height: 20px; }
</style>
</head>
<body>
<div class="grid">
  <div class="card">
    <h2>Pomodoro Timer</h2>
    <div class="timer" id="timer">25:00</div>
    <div class="controls">
      <button class="btn-start" id="startBtn">Start</button>
      <button class="btn-reset" id="resetBtn">Reset</button>
    </div>
    <div class="settings">
      <label>Focus (min) <input type="number" id="focusMin" value="25" min="1" max="120"></label>
      <label>Break (min) <input type="number" id="breakMin" value="5" min="1" max="60"></label>
    </div>
  </div>
  <div class="card">
    <h2>Habit Tracker</h2>
    <div class="streak" id="streak">0 day streak</div>
    <div class="heatmap" id="heatmap"></div>
    <div class="check-row">
      <input type="checkbox" id="todayCheck">
      <label for="todayCheck">Completed today</label>
    </div>
  </div>
</div>
<script>
const STORAGE_KEY = "pomodoro_habits_v1";
let habits = {}; // { "YYYY-MM-DD": true }

function load() { try { habits = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}"); } catch(e) { habits = {}; } }
function save() { localStorage.setItem(STORAGE_KEY, JSON.stringify(habits)); }

function todayKey() { const d = new Date(); return d.toISOString().slice(0, 10); }

function renderHeatmap() {
  const hm = document.getElementById("heatmap");
  hm.innerHTML = "";
  const days = 91;
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i);
    const key = d.toISOString().slice(0, 10);
    const cell = document.createElement("div");
    cell.className = "cell" + (habits[key] ? " l3" : "");
    cell.title = key;
    hm.appendChild(cell);
  }
  let streak = 0;
  for (let i = 0; i < days; i++) {
    const d = new Date(); d.setDate(d.getDate() - i);
    const key = d.toISOString().slice(0, 10);
    if (habits[key]) streak++; else if (i > 0) break;
  }
  document.getElementById("streak").textContent = streak + " day streak";
  document.getElementById("todayCheck").checked = !!habits[todayKey()];
}

document.getElementById("todayCheck").addEventListener("change", e => {
  if (e.target.checked) habits[todayKey()] = true; else delete habits[todayKey()];
  save(); renderHeatmap();
});

// Timer
let remaining = 25 * 60, running = false, interval = null;
function fmt(s) { return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0"); }
function updateTimer() { document.getElementById("timer").textContent = fmt(remaining); }
function start() {
  if (running) return;
  running = true;
  interval = setInterval(() => {
    remaining--;
    if (remaining <= 0) { clearInterval(interval); running = false; remaining = parseInt(document.getElementById("breakMin").value) * 60; }
    updateTimer();
  }, 1000);
}
function reset() {
  clearInterval(interval); running = false;
  remaining = parseInt(document.getElementById("focusMin").value) * 60;
  updateTimer();
}
document.getElementById("startBtn").addEventListener("click", start);
document.getElementById("resetBtn").addEventListener("click", reset);
document.getElementById("focusMin").addEventListener("change", reset);

load(); renderHeatmap(); updateTimer();
</script>
</body>
</html>
"""

_INVOICE_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Invoice & Receipt Generator</title>
<style>
  :root { --bg:#f3f4f6; --card:#fff; --border:#e5e7eb; --accent:#1e40af; --text:#1f2937; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: system-ui, sans-serif; background: var(--bg); color: var(--text); padding: 24px; }
  .layout { display: grid; grid-template-columns: 340px 1fr; gap: 24px; max-width: 1000px; margin: 0 auto; }
  .panel { background: var(--card); border-radius: 12px; padding: 20px; border: 1px solid var(--border); }
  h2 { font-size: 0.9rem; text-transform: uppercase; letter-spacing: 1px; color: var(--accent); margin-bottom: 12px; }
  label { display: block; font-size: 0.8rem; margin-bottom: 4px; color: #6b7280; }
  input, select { width: 100%; padding: 8px; border-radius: 6px; border: 1px solid var(--border); margin-bottom: 10px; font-size: 0.9rem; }
  .line-items { margin-bottom: 12px; }
  .line-item { display: grid; grid-template-columns: 1fr 80px 80px; gap: 6px; margin-bottom: 6px; }
  .line-item input { margin-bottom: 0; }
  .btn { padding: 10px 18px; border-radius: 8px; border: none; font-weight: 600; cursor: pointer; }
  .btn-primary { background: var(--accent); color: #fff; }
  .btn-secondary { background: #6b7280; color: #fff; }
  .invoice { background: var(--card); border-radius: 12px; padding: 32px; border: 1px solid var(--border); }
  .invoice header { display: flex; justify-content: space-between; margin-bottom: 24px; }
  .invoice h1 { font-size: 1.8rem; color: var(--accent); }
  .invoice .meta { text-align: right; font-size: 0.85rem; color: #6b7280; }
  table { width: 100%; border-collapse: collapse; margin-bottom: 16px; }
  th, td { padding: 10px 8px; text-align: left; border-bottom: 1px solid var(--border); font-size: 0.9rem; }
  th { background: #f9fafb; font-weight: 600; }
  .totals { text-align: right; }
  .totals div { margin-bottom: 4px; font-size: 0.9rem; }
  .totals .grand { font-size: 1.2rem; font-weight: 700; color: var(--accent); }
  @media print {
    body { background: #fff; padding: 0; }
    .layout { grid-template-columns: 1fr; }
    .panel { display: none; }
    .invoice { border: none; padding: 0; }
  }
</style>
</head>
<body>
<div class="layout">
  <div class="panel">
    <h2>Invoice Details</h2>
    <label>Client Name</label><input id="clientName" placeholder="Acme Corp">
    <label>Client Email</label><input id="clientEmail" placeholder="billing@acme.com">
    <label>Invoice #</label><input id="invNum" placeholder="INV-001">
    <label>Issue Date</label><input type="date" id="invDate">
    <label>Due Date</label><input type="date" id="dueDate">
    <label>Tax Rate (%)</label><input type="number" id="taxRate" value="10" min="0" max="100">
    <h2 style="margin-top:16px">Line Items</h2>
    <div class="line-items" id="lineItems"></div>
    <button class="btn btn-secondary" id="addLine">+ Add Item</button>
    <div style="margin-top:16px;display:flex;gap:8px">
      <button class="btn btn-primary" id="printBtn">Print / Save PDF</button>
    </div>
  </div>
  <div class="invoice" id="invoicePreview">
    <header>
      <div><h1>Invoice</h1><div id="prevClient">Client</div></div>
      <div class="meta"><div id="prevNum">INV-001</div><div id="prevDate"></div><div id="prevDue"></div></div>
    </header>
    <table>
      <thead><tr><th>Description</th><th>Qty</th><th>Price</th><th>Amount</th></tr></thead>
      <tbody id="prevLines"></tbody>
    </table>
    <div class="totals">
      <div>Subtotal: <span id="prevSub">$0.00</span></div>
      <div>Tax (<span id="prevTaxRate">10</span>%): <span id="prevTax">$0.00</span></div>
      <div class="grand">Total: <span id="prevTotal">$0.00</span></div>
    </div>
  </div>
</div>
<script>
const STORAGE_KEY = "invoice_v1";
let items = [{desc: "", qty: 1, price: 0}];

function load() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const d = JSON.parse(raw);
      if (d.items) items = d.items;
      if (d.clientName) document.getElementById("clientName").value = d.clientName;
      if (d.clientEmail) document.getElementById("clientEmail").value = d.clientEmail;
      if (d.invNum) document.getElementById("invNum").value = d.invNum;
      if (d.taxRate) document.getElementById("taxRate").value = d.taxRate;
    }
  } catch(e) {}
}
function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({
    items,
    clientName: document.getElementById("clientName").value,
    clientEmail: document.getElementById("clientEmail").value,
    invNum: document.getElementById("invNum").value,
    taxRate: document.getElementById("taxRate").value,
  }));
}

function renderLines() {
  const container = document.getElementById("lineItems");
  container.innerHTML = "";
  items.forEach((it, i) => {
    const row = document.createElement("div");
    row.className = "line-item";
    row.innerHTML = `<input placeholder="Description" value="${it.desc}">
      <input type="number" value="${it.qty}" min="0">
      <input type="number" value="${it.price}" min="0" step="0.01">`;
    const [desc, qty, price] = row.querySelectorAll("input");
    desc.addEventListener("input", () => { items[i].desc = desc.value; save(); updatePreview(); });
    qty.addEventListener("input", () => { items[i].qty = parseFloat(qty.value) || 0; save(); updatePreview(); });
    price.addEventListener("input", () => { items[i].price = parseFloat(price.value) || 0; save(); updatePreview(); });
    container.appendChild(row);
  });
}

function updatePreview() {
  const sub = items.reduce((s, it) => s + it.qty * it.price, 0);
  const rate = parseFloat(document.getElementById("taxRate").value) || 0;
  const tax = sub * rate / 100;
  const total = sub + tax;
  document.getElementById("prevSub").textContent = "$" + sub.toFixed(2);
  document.getElementById("prevTax").textContent = "$" + tax.toFixed(2);
  document.getElementById("prevTotal").textContent = "$" + total.toFixed(2);
  document.getElementById("prevTaxRate").textContent = rate;
  document.getElementById("prevClient").textContent = document.getElementById("clientName").value || "Client";
  document.getElementById("prevNum").textContent = document.getElementById("invNum").value || "INV-001";
  const tbody = document.getElementById("prevLines");
  tbody.innerHTML = "";
  items.forEach(it => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${it.desc}</td><td>${it.qty}</td><td>$${it.price.toFixed(2)}</td><td>$${(it.qty * it.price).toFixed(2)}</td>`;
    tbody.appendChild(tr);
  });
}

document.getElementById("addLine").addEventListener("click", () => {
  items.push({desc: "", qty: 1, price: 0});
  renderLines(); updatePreview();
});
document.getElementById("printBtn").addEventListener("click", () => window.print());
["clientName","clientEmail","invNum","taxRate"].forEach(id =>
  document.getElementById(id).addEventListener("input", () => { save(); updatePreview(); }));

load(); renderLines(); updatePreview();
</script>
</body>
</html>
"""


def _html_task(task_id, category, prompt, features, solution):
    return BenchmarkTask(
        task_id=task_id,
        category=category,
        prompt=prompt,
        files={"index.html": "<!doctype html>\n<html>\n<head><title>TODO</title></head>\n<body>\n<p>Replace this with a complete, self-contained web app.</p>\n</body>\n</html>\n"},
        verification_cmd=[],  # not used for html tasks
        reference={
            "__features__": features,
            "__solution__": solution,
            "index.html": solution,  # self-test overlay
        },
        verify_kind="html",
    )


HTML_TASKS: list[BenchmarkTask] = [
    _html_task(
        "T11_KANBAN_BOARD",
        "Web App",
        (
            "Build a Kanban Task Board as a single self-contained index.html (no external CDNs, no build step).\n"
            "Requirements:\n"
            "  - Three columns: To Do, Doing, Done.\n"
            "  - Drag-and-drop cards between columns (HTML5 drag & drop API).\n"
            "  - Add new tasks per column via an input + button.\n"
            "  - Auto-save the board state to localStorage on every change.\n"
            "  - Export the board as a downloadable JSON file.\n"
            "  - Import a JSON backup via a file picker.\n"
            "  - Beautiful, modern UI (dark or light theme, rounded cards, smooth hover states).\n"
            "The file must be a complete, working web app that runs when opened directly in a browser."
        ),
        ["dragstart", "dragover", "drop", "localStorage", "JSON", "export", "import", "kanban", "todo", "doing", "done"],
        _KANBAN_HTML,
    ),
    _html_task(
        "T12_MARKDOWN_EDITOR",
        "Web App",
        (
            "Build a Markdown Note & Scratchpad as a single self-contained index.html (no external CDNs, no build step).\n"
            "Requirements:\n"
            "  - Split-pane layout: editor on the left, live preview on the right.\n"
            "  - Live markdown-to-HTML rendering (headings, bold, italic, code, lists, blockquotes, links).\n"
            "  - Word count displayed in the header, updated on every keystroke.\n"
            "  - Download the note as a .md file.\n"
            "  - Auto-save the note text to localStorage.\n"
            "  - Distraction-free, beautiful UI (clean typography, subtle borders).\n"
            "The file must be a complete, working web app that runs when opened directly in a browser."
        ),
        ["markdown", "preview", "word", "download", "localStorage", "editor", "split"],
        _MARKDOWN_HTML,
    ),
    _html_task(
        "T13_POMODORO_HABIT",
        "Web App",
        (
            "Build a Pomodoro & Habit Tracker as a single self-contained index.html (no external CDNs, no build step).\n"
            "Requirements:\n"
            "  - A customizable interval timer (focus minutes + break minutes, adjustable via inputs).\n"
            "  - Start / Reset controls.\n"
            "  - A GitHub-style contribution heatmap showing the last 91 days.\n"
            "  - A daily checkbox to mark today as completed.\n"
            "  - Current streak counter (consecutive days).\n"
            "  - All state persisted to localStorage.\n"
            "  - Beautiful, modern UI (dark theme, rounded cards, color-coded heatmap cells).\n"
            "The file must be a complete, working web app that runs when opened directly in a browser."
        ),
        ["pomodoro", "timer", "heatmap", "streak", "localStorage", "habit", "focus", "break", "checkbox"],
        _POMODORO_HTML,
    ),
    _html_task(
        "T14_INVOICE_GENERATOR",
        "Web App",
        (
            "Build an Invoice & Receipt Generator as a single self-contained index.html (no external CDNs, no build step).\n"
            "Requirements:\n"
            "  - Form fields: client name, client email, invoice number, issue date, due date, tax rate (%).\n"
            "  - Dynamic line items: description, quantity, unit price. Add/remove rows.\n"
            "  - Live preview pane showing the formatted invoice with subtotal, tax, and grand total.\n"
            "  - Print / Save-as-PDF button using window.print() with @media print CSS rules.\n"
            "  - Auto-save all form data to localStorage.\n"
            "  - Clean, professional, print-ready layout.\n"
            "The file must be a complete, working web app that runs when opened directly in a browser."
        ),
        ["invoice", "line", "item", "tax", "subtotal", "total", "print", "window.print", "localStorage", "client"],
        _INVOICE_HTML,
    ),
]
