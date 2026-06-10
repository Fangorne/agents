"""Generate specs/dashboard/index.html and per-task detail pages from specs/.

Usage:
    python generate_dashboard.py [--project "My Project"]

New in this version
-------------------
- Dark developer theme (JetBrains Mono + Inter, GitHub-palette)
- Terminal-style global progress bar [████░░] N%
- Constitution panel (collapsible sidebar on desktop, drawer on mobile)
- Parses /CONSTITUTION.md automatically if present
- Sticky header with live search + status filter
- Keyboard navigation (j/k, /, Escape)
- Accessible: roles, aria-labels, focus rings, prefers-reduced-motion
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
SPECS_DIR = ROOT / "specs"
OUT_DIR = SPECS_DIR / "dashboard"
CONSTITUTION_PATH = ROOT / "CONSTITUTION.md"

STATUS_COLORS = {
    "DONE":        {"dot": "#3fb950", "bg": "rgba(63,185,80,.12)",  "text": "#3fb950"},
    "IN_PROGRESS": {"dot": "#2f81f7", "bg": "rgba(47,129,247,.12)", "text": "#2f81f7"},
    "TESTING":     {"dot": "#d29922", "bg": "rgba(210,153,34,.12)", "text": "#d29922"},
    "BLOCKED":     {"dot": "#f85149", "bg": "rgba(248,81,73,.12)",  "text": "#f85149"},
    "TODO":        {"dot": "#8b949e", "bg": "rgba(139,148,158,.12)","text": "#8b949e"},
}
STATUS_ICONS = {
    "DONE": "✓", "IN_PROGRESS": "●", "TESTING": "◆", "BLOCKED": "✕", "TODO": "○",
}

# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_tasks_md(path: Path) -> list[dict]:
    tasks = []
    if not path.exists():
        return tasks
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(
            r"\|\s*(TASK-\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|",
            line,
        )
        if m:
            tasks.append({
                "id":      m.group(1),
                "name":    m.group(2).strip(),
                "status":  m.group(3).strip(),
                "started": m.group(4).strip(),
                "updated": m.group(5).strip(),
            })
    return tasks


def parse_spec(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")

    def section(header: str) -> str:
        m = re.search(rf"## {re.escape(header)}\s*\n(.*?)(?=\n## |\Z)", text, re.DOTALL)
        return m.group(1).strip() if m else ""

    objective_raw = section("Objective")
    objective = objective_raw.splitlines()[0] if objective_raw else ""

    micro_tasks = []
    for line in section("Micro Tasks").splitlines():
        m = re.match(r"-\s*\[([x ])\]\s*(.+)", line)
        if m:
            micro_tasks.append({"done": m.group(1).lower() == "x", "text": m.group(2).strip()})
            continue
        m = re.match(r"\d+\.\s+(.+)", line)
        if m:
            micro_tasks.append({"done": None, "text": m.group(1).strip()})

    progress_raw = section("Progress")
    progress = progress_raw.splitlines()[0].strip() if progress_raw else ""

    return {
        "objective":   objective,
        "micro_tasks": micro_tasks,
        "progress":    progress,
        "full_text":   text,
    }


def find_spec_file(task_id: str) -> Path | None:
    for p in SPECS_DIR.rglob("*.md"):
        if p.parent.name == "dashboard" or p.name == "tasks.md":
            continue
        if task_id in p.read_text(encoding="utf-8"):
            return p
    return None


def parse_constitution() -> str:
    """Return the raw markdown text of CONSTITUTION.md, or empty string."""
    if CONSTITUTION_PATH.exists():
        return CONSTITUTION_PATH.read_text(encoding="utf-8")
    return ""


# ---------------------------------------------------------------------------
# HTML / CSS / JS
# ---------------------------------------------------------------------------

CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;600&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --bg:        #0d1117;
  --surface:   #161b22;
  --surface2:  #1c2128;
  --border:    #30363d;
  --border2:   #21262d;
  --text:      #e6edf3;
  --text-muted:#8b949e;
  --accent:    #2f81f7;
  --radius:    6px;
  --font-body: 'Inter', -apple-system, sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', monospace;
}

html { scroll-behavior: smooth; }

body {
  font-family: var(--font-body);
  background: var(--bg);
  color: var(--text);
  font-size: 14px;
  line-height: 1.5;
  min-height: 100vh;
}

/* ── Layout ── */
.layout { display: flex; min-height: 100vh; }
.main-col { flex: 1; min-width: 0; }

/* ── Sticky header ── */
.site-header {
  position: sticky; top: 0; z-index: 100;
  background: rgba(13,17,23,.92);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
  padding: 12px 24px;
  display: flex; align-items: center; gap: 16px;
}
.site-header h1 {
  font-family: var(--font-mono);
  font-size: 15px; font-weight: 600;
  color: var(--text); white-space: nowrap;
}
.site-header h1 .project-name { color: var(--accent); }

.header-right { display: flex; align-items: center; gap: 10px; margin-left: auto; }

/* Search */
.search-box {
  display: flex; align-items: center; gap: 8px;
  background: var(--surface2); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 5px 10px;
  transition: border-color .15s;
}
.search-box:focus-within { border-color: var(--accent); }
.search-box input {
  background: none; border: none; outline: none;
  color: var(--text); font-size: 13px; width: 180px;
  font-family: var(--font-body);
}
.search-box input::placeholder { color: var(--text-muted); }
.search-key {
  font-family: var(--font-mono); font-size: 10px;
  color: var(--text-muted); background: var(--border);
  border-radius: 3px; padding: 1px 5px;
}

/* Filter chips */
.filter-chips { display: flex; gap: 6px; flex-wrap: wrap; }
.chip {
  font-size: 11px; font-family: var(--font-mono);
  padding: 3px 10px; border-radius: 20px;
  border: 1px solid var(--border); background: transparent;
  color: var(--text-muted); cursor: pointer;
  transition: all .15s;
}
.chip:hover, .chip.active { border-color: var(--accent); color: var(--accent); background: rgba(47,129,247,.1); }
.chip[data-status="DONE"].active      { border-color: #3fb950; color: #3fb950; background: rgba(63,185,80,.1); }
.chip[data-status="IN_PROGRESS"].active { border-color: #2f81f7; color: #2f81f7; }
.chip[data-status="TESTING"].active   { border-color: #d29922; color: #d29922; background: rgba(210,153,34,.1); }
.chip[data-status="BLOCKED"].active   { border-color: #f85149; color: #f85149; background: rgba(248,81,73,.1); }

/* Constitution toggle */
.btn-constitution {
  font-family: var(--font-mono); font-size: 11px;
  padding: 5px 12px; border-radius: var(--radius);
  border: 1px solid var(--border); background: var(--surface2);
  color: var(--text-muted); cursor: pointer;
  transition: all .15s; white-space: nowrap;
}
.btn-constitution:hover { border-color: var(--accent); color: var(--accent); }

/* ── Container ── */
.container { padding: 24px; max-width: 1100px; }

/* ── Progress bar ── */
.progress-section { margin-bottom: 28px; }
.progress-label {
  font-family: var(--font-mono); font-size: 12px;
  color: var(--text-muted); margin-bottom: 8px;
  display: flex; justify-content: space-between;
}
.progress-label .pct { color: var(--text); font-weight: 600; }
.progress-track {
  height: 6px; background: var(--border2);
  border-radius: 3px; overflow: hidden;
}
.progress-fill {
  height: 100%; background: linear-gradient(90deg, var(--accent), #3fb950);
  border-radius: 3px;
  transition: width .6s cubic-bezier(.4,0,.2,1);
}
.progress-terminal {
  font-family: var(--font-mono); font-size: 12px;
  color: var(--text-muted); margin-top: 6px;
  letter-spacing: .02em;
}
.progress-terminal .bar-filled { color: #3fb950; }
.progress-terminal .bar-empty  { color: var(--border); }

/* ── Summary cards ── */
.summary { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 24px; }
.summary-card {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 10px 16px;
  display: flex; align-items: center; gap: 10px;
  min-width: 120px;
}
.summary-card .card-count {
  font-family: var(--font-mono); font-size: 22px; font-weight: 600;
}
.summary-card .card-label { font-size: 12px; color: var(--text-muted); }

/* ── Table ── */
.table-wrap {
  border: 1px solid var(--border); border-radius: var(--radius);
  overflow: hidden; background: var(--surface);
}
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
thead { background: var(--surface2); border-bottom: 1px solid var(--border); }
th {
  padding: 10px 14px; text-align: left;
  font-family: var(--font-mono); font-size: 11px; font-weight: 600;
  color: var(--text-muted); text-transform: uppercase; letter-spacing: .06em;
}
tbody tr.task-row { cursor: pointer; transition: background .1s; }
tbody tr.task-row:hover { background: var(--surface2); }
tbody tr.task-row.active-row { background: rgba(47,129,247,.06); }
tbody tr.task-row.row-hidden { display: none; }
td {
  padding: 10px 14px; vertical-align: middle;
  border-bottom: 1px solid var(--border2);
}
tr:last-child td { border-bottom: none; }

.cell-id {
  font-family: var(--font-mono); font-size: 12px; font-weight: 600;
  color: var(--accent);
}
.cell-id a { color: inherit; text-decoration: none; }
.cell-id a:hover { text-decoration: underline; }

.cell-name { font-weight: 500; }
.cell-obj  { color: var(--text-muted); font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cell-date { font-family: var(--font-mono); font-size: 11px; color: var(--text-muted); white-space: nowrap; }

.arrow { float: right; color: var(--text-muted); font-size: 10px; transition: transform .2s; margin-left: 8px; }
tr.task-row.expanded .arrow { transform: rotate(180deg); }

/* Badge */
.badge {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 9px; border-radius: 20px;
  font-family: var(--font-mono); font-size: 11px; font-weight: 600;
  white-space: nowrap; border: 1px solid currentColor;
}

/* ── Accordion ── */
tr.accordion-row { display: none; }
tr.accordion-row.open { display: table-row; }
td.accordion-cell { padding: 0 !important; }

.accordion-inner {
  padding: 16px 20px 16px 28px;
  border-left: 3px solid var(--border);
  background: rgba(22,27,34,.6);
  border-bottom: 1px solid var(--border);
}
.accordion-inner.status-DONE        { border-left-color: #3fb950; }
.accordion-inner.status-IN_PROGRESS { border-left-color: #2f81f7; }
.accordion-inner.status-TESTING     { border-left-color: #d29922; }
.accordion-inner.status-BLOCKED     { border-left-color: #f85149; }
.accordion-inner.status-TODO        { border-left-color: #8b949e; }

.acc-objective { color: var(--text-muted); font-size: 13px; margin-bottom: 10px; font-style: italic; }

.microtask-list { list-style: none; display: flex; flex-direction: column; gap: 4px; }
.microtask-list li {
  font-size: 13px; display: flex; align-items: baseline; gap: 8px;
}
.mt-check { font-family: var(--font-mono); font-size: 12px; }
.mt-check.done  { color: #3fb950; }
.mt-check.todo  { color: var(--text-muted); }
.mt-text.done   { color: var(--text-muted); text-decoration: line-through; }

.detail-link {
  display: inline-flex; align-items: center; gap: 4px;
  margin-top: 12px; font-size: 12px; font-family: var(--font-mono);
  color: var(--accent); text-decoration: none;
}
.detail-link:hover { text-decoration: underline; }

/* ── No results ── */
.no-results {
  padding: 40px; text-align: center;
  color: var(--text-muted); font-family: var(--font-mono);
  display: none;
}
.no-results.visible { display: block; }

/* ── Warnings ── */
.warn {
  margin-top: 20px; background: rgba(210,153,34,.08);
  border: 1px solid rgba(210,153,34,.3); border-radius: var(--radius);
  padding: 12px 16px; font-size: 13px; color: #d29922;
}

/* ── Constitution panel ── */
.constitution-panel {
  width: 360px; flex-shrink: 0;
  border-left: 1px solid var(--border);
  background: var(--surface);
  display: none; flex-direction: column;
  position: sticky; top: 57px;
  height: calc(100vh - 57px);
  overflow: hidden;
}
.constitution-panel.open { display: flex; }

.cp-header {
  padding: 16px 20px 12px;
  border-bottom: 1px solid var(--border);
  display: flex; align-items: center; gap: 10px;
}
.cp-header h2 {
  font-family: var(--font-mono); font-size: 13px; font-weight: 600;
  color: var(--text); flex: 1;
}
.cp-close {
  background: none; border: none; color: var(--text-muted);
  cursor: pointer; font-size: 16px; line-height: 1;
  padding: 2px 6px; border-radius: 4px;
}
.cp-close:hover { color: var(--text); background: var(--border); }

.cp-body {
  padding: 16px 20px;
  overflow-y: auto; flex: 1;
  font-size: 13px; line-height: 1.65;
}
.cp-empty { color: var(--text-muted); font-style: italic; font-size: 13px; }

/* Constitution markdown rendering */
.cp-body h1 { font-size: 15px; font-weight: 700; margin: 0 0 12px; color: var(--text); }
.cp-body h2 { font-size: 13px; font-weight: 600; color: var(--accent); margin: 18px 0 6px; padding-bottom: 4px; border-bottom: 1px solid var(--border2); font-family: var(--font-mono); }
.cp-body h3 { font-size: 12px; font-weight: 600; color: var(--text-muted); margin: 12px 0 4px; text-transform: uppercase; letter-spacing: .05em; }
.cp-body p  { margin: 6px 0; color: var(--text); }
.cp-body ul, .cp-body ol { padding-left: 18px; margin: 6px 0; }
.cp-body li { margin: 3px 0; color: var(--text); }
.cp-body code { font-family: var(--font-mono); font-size: 11px; background: var(--surface2); padding: 1px 5px; border-radius: 3px; color: #d2a8ff; }
.cp-body pre { background: var(--surface2); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px; overflow-x: auto; margin: 8px 0; }
.cp-body pre code { background: none; padding: 0; color: var(--text); }
.cp-body strong { font-weight: 600; color: var(--text); }
.cp-body em { color: var(--text-muted); }
.cp-body hr { border: none; border-top: 1px solid var(--border); margin: 14px 0; }
.cp-body blockquote { border-left: 3px solid var(--accent); padding-left: 12px; color: var(--text-muted); margin: 8px 0; }
.cp-body table { width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 12px; }
.cp-body th { background: var(--surface2); padding: 6px 10px; text-align: left; font-family: var(--font-mono); font-size: 10px; color: var(--text-muted); border: 1px solid var(--border); }
.cp-body td { padding: 5px 10px; border: 1px solid var(--border2); vertical-align: top; }

/* ── Detail page ── */
.back {
  display: inline-flex; align-items: center; gap: 6px;
  margin-bottom: 20px; color: var(--accent); text-decoration: none;
  font-family: var(--font-mono); font-size: 12px;
}
.back:hover { text-decoration: underline; }
.spec-body {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 28px; line-height: 1.7;
}
.spec-body h1 { font-size: 18px; margin-bottom: 20px; }
.spec-body h2 { font-size: 14px; margin: 24px 0 8px; color: var(--accent); border-bottom: 1px solid var(--border2); padding-bottom: 6px; font-family: var(--font-mono); }
.spec-body h3 { font-size: 13px; margin: 16px 0 6px; color: var(--text-muted); text-transform: uppercase; letter-spacing: .04em; }
.spec-body ul, .spec-body ol { padding-left: 20px; margin: 8px 0; }
.spec-body li { margin: 4px 0; }
.spec-body code { font-family: var(--font-mono); background: var(--surface2); padding: 2px 6px; border-radius: 3px; font-size: 12px; color: #d2a8ff; }
.spec-body pre { background: var(--surface2); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px; overflow-x: auto; margin: 10px 0; font-size: 12px; }
.spec-body pre code { background: none; padding: 0; color: var(--text); }
.spec-body strong { font-weight: 600; }
.spec-body blockquote { border-left: 3px solid var(--accent); padding-left: 14px; color: var(--text-muted); margin: 10px 0; }
.spec-body hr { border: none; border-top: 1px solid var(--border); margin: 20px 0; }

/* ── Focus / a11y ── */
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

/* ── Reduced motion ── */
@media (prefers-reduced-motion: reduce) {
  *, .progress-fill, .arrow { transition: none !important; animation: none !important; }
}

/* ── Mobile ── */
@media (max-width: 768px) {
  .site-header { padding: 10px 14px; gap: 10px; flex-wrap: wrap; }
  .search-box input { width: 120px; }
  .constitution-panel {
    position: fixed; bottom: 0; left: 0; right: 0;
    width: 100%; height: 70vh;
    border-left: none; border-top: 1px solid var(--border);
    top: auto;
  }
  .container { padding: 14px; }
  .filter-chips { display: none; }
}
""".strip()

JS = r"""
// ── Constitution panel ──
var cpanel = document.getElementById('constitution-panel');
var btnC   = document.getElementById('btn-constitution');
var btnClose = document.getElementById('cp-close');

function openConstitution()  { if (cpanel) cpanel.classList.add('open'); }
function closeConstitution() { if (cpanel) cpanel.classList.remove('open'); }

if (btnC)    btnC.addEventListener('click', openConstitution);
if (btnClose) btnClose.addEventListener('click', closeConstitution);

// ── Accordion ──
function toggleRow(taskId) {
  var acc = document.getElementById('acc-' + taskId);
  var row = document.getElementById('row-' + taskId);
  if (!acc) return;
  var wasOpen = acc.classList.contains('open');
  document.querySelectorAll('.accordion-row.open').forEach(function(r) { r.classList.remove('open'); });
  document.querySelectorAll('.task-row.expanded').forEach(function(r) { r.classList.remove('expanded'); });
  document.querySelectorAll('.task-row.active-row').forEach(function(r) { r.classList.remove('active-row'); });
  if (!wasOpen) { acc.classList.add('open'); row.classList.add('expanded'); row.classList.add('active-row'); }
}

// ── Search & filter ──
var searchInput = document.getElementById('search-input');
var activeFilter = null;

function applyFilters() {
  var q = searchInput ? searchInput.value.toLowerCase().trim() : '';
  var rows = document.querySelectorAll('.task-row');
  var visible = 0;
  rows.forEach(function(row) {
    var id   = (row.dataset.id   || '').toLowerCase();
    var name = (row.dataset.name || '').toLowerCase();
    var obj  = (row.dataset.obj  || '').toLowerCase();
    var st   = row.dataset.status || '';
    var matchQ = !q || id.includes(q) || name.includes(q) || obj.includes(q);
    var matchF = !activeFilter || st === activeFilter;
    var show = matchQ && matchF;
    row.classList.toggle('row-hidden', !show);
    var acc = document.getElementById('acc-' + row.dataset.id);
    if (acc) acc.classList.toggle('row-hidden', !show);
    if (show) visible++;
  });
  var nr = document.getElementById('no-results');
  if (nr) nr.classList.toggle('visible', visible === 0);
}

if (searchInput) searchInput.addEventListener('input', applyFilters);

document.querySelectorAll('.chip').forEach(function(chip) {
  chip.addEventListener('click', function() {
    var st = chip.dataset.status;
    if (activeFilter === st) {
      activeFilter = null;
      document.querySelectorAll('.chip').forEach(function(c) { c.classList.remove('active'); });
    } else {
      activeFilter = st;
      document.querySelectorAll('.chip').forEach(function(c) { c.classList.remove('active'); });
      chip.classList.add('active');
    }
    applyFilters();
  });
});

// ── Keyboard navigation ──
var taskRows = [];
var focusIdx = -1;

function buildRowIndex() {
  taskRows = Array.from(document.querySelectorAll('.task-row:not(.row-hidden)'));
}

document.addEventListener('keydown', function(e) {
  if (e.target.tagName === 'INPUT') {
    if (e.key === 'Escape') { e.target.blur(); return; }
    return;
  }
  if (e.key === '/') {
    e.preventDefault();
    if (searchInput) searchInput.focus();
    return;
  }
  buildRowIndex();
  if (e.key === 'j' || e.key === 'ArrowDown') {
    e.preventDefault();
    focusIdx = Math.min(focusIdx + 1, taskRows.length - 1);
    taskRows[focusIdx] && taskRows[focusIdx].focus();
  }
  if (e.key === 'k' || e.key === 'ArrowUp') {
    e.preventDefault();
    focusIdx = Math.max(focusIdx - 1, 0);
    taskRows[focusIdx] && taskRows[focusIdx].focus();
  }
  if (e.key === 'Enter') {
    var focused = document.activeElement;
    if (focused && focused.dataset && focused.dataset.id) toggleRow(focused.dataset.id);
  }
  if (e.key === 'Escape') closeConstitution();
});

// Make task rows focusable
document.querySelectorAll('.task-row').forEach(function(r) { r.setAttribute('tabindex', '0'); });
""".strip()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def badge_html(status: str) -> str:
    c = STATUS_COLORS.get(status, STATUS_COLORS["TODO"])
    icon = STATUS_ICONS.get(status, "○")
    return (
        f'<span class="badge" style="color:{c["dot"]};border-color:{c["dot"]};'
        f'background:{c["bg"]}">{icon} {status}</span>'
    )


def progress_bar_html(tasks: list[dict]) -> str:
    total = len(tasks)
    if total == 0:
        return ""
    done = sum(1 for t in tasks if t["status"] == "DONE")
    pct = round(done / total * 100)
    bar_len = 30
    filled = round(pct / 100 * bar_len)
    bar = "█" * filled + "░" * (bar_len - filled)
    return f"""
<div class="progress-section">
  <div class="progress-label">
    <span>Progression globale</span>
    <span class="pct">{done}/{total} tâches terminées</span>
  </div>
  <div class="progress-track">
    <div class="progress-fill" style="width:{pct}%"></div>
  </div>
  <div class="progress-terminal">
    [<span class="bar-filled">{"█" * filled}</span><span class="bar-empty">{"░" * (bar_len - filled)}</span>] {pct}%
  </div>
</div>""".strip()


def accordion_inner_html(spec: dict, task_id: str, has_detail: bool, status: str) -> str:
    items = ""
    task_done = status == "DONE"
    for mt in spec["micro_tasks"]:
        done = task_done if mt["done"] is None else mt["done"]
        check_cls = "done" if done else "todo"
        check = "☑" if done else "☐"
        text_cls = "done" if done else ""
        items += (
            f'<li><span class="mt-check {check_cls}">{check}</span>'
            f'<span class="mt-text {text_cls}">{_esc(mt["text"])}</span></li>'
        )
    micro_section = (
        f'<ul class="microtask-list">{items}</ul>'
        if items else "<p style='color:var(--text-muted);font-size:13px'>Aucune micro-task trouvée.</p>"
    )
    obj_html = (
        f'<p class="acc-objective">{_esc(spec["objective"])}</p>'
        if spec["objective"] else ""
    )
    detail_link = (
        f'<a class="detail-link" href="{task_id}.html">Voir le détail complet →</a>'
        if has_detail else ""
    )
    return (
        f'<div class="accordion-inner status-{status}">'
        f"{obj_html}{micro_section}{detail_link}</div>"
    )


def _md_to_html(text: str) -> str:
    """Minimal markdown → HTML for spec and constitution pages."""
    lines = text.splitlines()
    out: list[str] = []
    in_code = False
    in_ul = False
    in_ol = False

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:  out.append("</ul>"); in_ul = False
        if in_ol:  out.append("</ol>"); in_ol = False

    for line in lines:
        # fenced code block
        if line.startswith("```"):
            if in_code:
                out.append("</code></pre>"); in_code = False
            else:
                close_lists(); out.append("<pre><code>"); in_code = True
            continue
        if in_code:
            out.append(_esc(line)); continue

        # blockquote
        m = re.match(r"^>\s?(.*)", line)
        if m:
            close_lists(); out.append(f"<blockquote><p>{_inline(_esc(m.group(1)))}</p></blockquote>"); continue

        # headings
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            close_lists()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{_inline(_esc(m.group(2)))}</h{lvl}>"); continue

        # checkbox list
        m = re.match(r"-\s*\[([x ])\]\s+(.*)", line)
        if m:
            if not in_ul: out.append('<ul class="microtask-list">'); in_ul = True
            done = m.group(1).lower() == "x"
            check = "☑" if done else "☐"
            text_cls = "done" if done else ""
            out.append(
                f'<li><span class="mt-check {"done" if done else "todo"}">{check}</span>'
                f'<span class="mt-text {text_cls}">{_inline(_esc(m.group(2)))}</span></li>'
            ); continue

        # unordered list
        m = re.match(r"[-*]\s+(.*)", line)
        if m:
            if not in_ul: out.append("<ul>"); in_ul = True
            out.append(f"<li>{_inline(_esc(m.group(1)))}</li>"); continue

        # ordered list
        m = re.match(r"\d+\.\s+(.*)", line)
        if m:
            if not in_ol: out.append("<ol>"); in_ol = True
            out.append(f"<li>{_inline(_esc(m.group(1)))}</li>"); continue

        # table row
        if line.startswith("|") and "|" in line[1:]:
            close_lists()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.match(r"^[-:]+$", c) for c in cells):
                continue  # separator row
            tag = "th" if not any("<td>" in o or "<tr>" in o for o in out[-5:]) else "td"
            row = "".join(f"<{tag}>{_inline(_esc(c))}</{tag}>" for c in cells)
            out.append(f"<tr>{row}</tr>"); continue

        close_lists()

        if line.strip() == "---":
            out.append("<hr>"); continue
        if line.strip() == "":
            out.append(""); continue

        out.append(f"<p>{_inline(_esc(line))}</p>")

    close_lists()
    # wrap table rows
    html = "\n".join(out)
    html = re.sub(r"(<tr>.*?</tr>\n?)+", lambda m: f"<table>{m.group(0)}</table>", html, flags=re.DOTALL)
    return html


def _inline(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    return text


# ---------------------------------------------------------------------------
# Page builders
# ---------------------------------------------------------------------------

def constitution_panel_html(constitution_md: str) -> str:
    if constitution_md:
        body = _md_to_html(constitution_md)
    else:
        body = '<p class="cp-empty">Aucune constitution trouvée.<br>Lancez <code>xp-init</code> pour en créer une.</p>'

    return f"""
<div class="constitution-panel" id="constitution-panel">
  <div class="cp-header">
    <h2>📜 CONSTITUTION.md</h2>
    <button class="cp-close" id="cp-close" aria-label="Fermer">✕</button>
  </div>
  <div class="cp-body">{body}</div>
</div>""".strip()


def build_index(tasks: list[dict], enriched: list[dict], project: str, constitution_md: str) -> str:
    counts: dict[str, int] = {}
    for t in tasks:
        counts[t["status"]] = counts.get(t["status"], 0) + 1

    summary_html = ""
    for status in ["DONE", "IN_PROGRESS", "TESTING", "BLOCKED", "TODO"]:
        count = counts.get(status, 0)
        if count == 0:
            continue
        c = STATUS_COLORS[status]
        icon = STATUS_ICONS[status]
        summary_html += (
            f'<div class="summary-card">'
            f'<span style="font-family:var(--font-mono);font-size:16px;color:{c["dot"]}">{icon}</span>'
            f'<div><div class="card-count" style="color:{c["dot"]}">{count}</div>'
            f'<div class="card-label">{status}</div></div></div>'
        )

    # filter chips
    chips_html = '<div class="filter-chips">'
    for status in ["DONE", "IN_PROGRESS", "TESTING", "BLOCKED", "TODO"]:
        if status in counts:
            chips_html += f'<button class="chip" data-status="{status}">{STATUS_ICONS[status]} {status}</button>'
    chips_html += '</div>'

    # table rows
    rows_html = ""
    warnings: list[str] = []
    for e in enriched:
        t = e["task"]
        spec = e.get("spec")
        has_detail = spec is not None
        status = spec["progress"] if spec and spec["progress"] else t["status"]
        obj = spec["objective"] if spec else ""
        obj_short = (obj[:55] + "…") if len(obj) > 58 else obj

        acc_content = (
            accordion_inner_html(spec, t["id"], has_detail, status)
            if spec else
            '<div class="accordion-inner"><em style="color:var(--text-muted)">Fichier spec introuvable.</em></div>'
        )

        if not has_detail:
            warnings.append(f"{t['id']} ({t['name']}) : fichier spec introuvable.")

        id_cell = (
            f'<a href="{t["id"]}.html" onclick="event.stopPropagation()">{t["id"]}</a>'
            if has_detail else t["id"]
        )

        rows_html += (
            f'<tr class="task-row" id="row-{t["id"]}" '
            f'    data-id="{t["id"]}" data-name="{_esc(t["name"])}" '
            f'    data-obj="{_esc(obj)}" data-status="{status}" '
            f'    onclick="toggleRow(\'{t["id"]}\')" '
            f'    aria-label="Tâche {t["id"]}: {_esc(t["name"])}">'
            f'<td class="cell-id">{id_cell}</td>'
            f'<td class="cell-name">{_esc(t["name"])} <span class="arrow">▾</span></td>'
            f'<td>{badge_html(status)}</td>'
            f'<td class="cell-date">{t["started"]}</td>'
            f'<td class="cell-date">{t["updated"]}</td>'
            f'<td class="cell-obj">{_esc(obj_short)}</td>'
            f'</tr>'
            f'<tr class="accordion-row" id="acc-{t["id"]}">'
            f'<td class="accordion-cell" colspan="6">{acc_content}</td>'
            f'</tr>'
        )

    warn_html = ""
    if warnings:
        items = "".join(f"<li>{_esc(w)}</li>" for w in warnings)
        warn_html = f'<div class="warn">⚠️ <strong>Avertissements</strong><ul>{items}</ul></div>'

    today = date.today().isoformat()
    prog_html = progress_bar_html(tasks)

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{_esc(project)} — Dashboard</title>
<style>{CSS}</style>
</head>
<body>

<div class="layout">
  <div class="main-col">

    <!-- Sticky header -->
    <header class="site-header">
      <h1>⬡ <span class="project-name">{_esc(project)}</span> / dashboard</h1>
      <div class="header-right">
        {chips_html}
        <div class="search-box" role="search">
          <svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <circle cx="6.5" cy="6.5" r="5" stroke="#8b949e" stroke-width="1.5"/>
            <path d="M10.5 10.5L14 14" stroke="#8b949e" stroke-width="1.5" stroke-linecap="round"/>
          </svg>
          <input id="search-input" type="search" placeholder="Filtrer..." aria-label="Rechercher une tâche">
          <span class="search-key">/</span>
        </div>
        <button class="btn-constitution" id="btn-constitution" aria-label="Afficher la constitution">
          📜 Constitution
        </button>
      </div>
    </header>

    <!-- Main content -->
    <div class="container">
      <p class="meta" style="color:var(--text-muted);font-family:var(--font-mono);font-size:11px;margin-bottom:20px">
        Généré le {today} · {len(tasks)} tâche{"s" if len(tasks) > 1 else ""}
      </p>

      {prog_html}

      <div class="summary">{summary_html}</div>

      <div class="table-wrap">
        <table role="grid" aria-label="Liste des tâches">
          <colgroup>
            <col style="width:10%">
            <col style="width:27%">
            <col style="width:11%">
            <col style="width:9%">
            <col style="width:9%">
            <col style="width:34%">
          </colgroup>
          <thead>
            <tr>
              <th scope="col">ID</th>
              <th scope="col">Tâche</th>
              <th scope="col">Statut</th>
              <th scope="col">Démarré</th>
              <th scope="col">Mis à jour</th>
              <th scope="col">Objectif</th>
            </tr>
          </thead>
          <tbody>{rows_html}</tbody>
        </table>
        <div class="no-results" id="no-results" aria-live="polite">
          <span style="font-size:24px">⊘</span><br>
          Aucune tâche ne correspond aux filtres.
        </div>
      </div>

      {warn_html}
    </div>

  </div><!-- /.main-col -->

  <!-- Constitution panel -->
  {constitution_panel_html(constitution_md)}

</div><!-- /.layout -->

<script>{JS}</script>
</body>
</html>"""


def build_detail(task: dict, spec: dict, constitution_md: str) -> str:
    status = spec["progress"] if spec["progress"] else task["status"]
    today = date.today().isoformat()
    body = _md_to_html(spec["full_text"])
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{task["id"]} — {_esc(task["name"])}</title>
<style>{CSS}</style>
</head>
<body>

<div class="layout">
  <div class="main-col">
    <header class="site-header">
      <h1>⬡ <span class="project-name">{_esc(task["id"])}</span> / détail</h1>
      <div class="header-right">
        <button class="btn-constitution" id="btn-constitution" aria-label="Afficher la constitution">
          📜 Constitution
        </button>
      </div>
    </header>
    <div class="container">
      <a class="back" href="index.html">← Retour au dashboard</a>
      <div style="display:flex;align-items:center;gap:14px;margin-bottom:16px;flex-wrap:wrap">
        <h1 style="margin:0;font-size:20px">{_esc(task["name"])}</h1>
        {badge_html(status)}
      </div>
      <p style="color:var(--text-muted);font-family:var(--font-mono);font-size:11px;margin-bottom:24px">
        Généré le {today} · Démarré : {task["started"]} · Mis à jour : {task["updated"]}
      </p>
      <div class="spec-body">{body}</div>
    </div>
  </div>

  {constitution_panel_html(constitution_md)}
</div>

<script>{JS}</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Génère le dashboard HTML depuis specs/")
    parser.add_argument("--project", default="Project", help="Nom du projet affiché dans le dashboard")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    tasks = parse_tasks_md(SPECS_DIR / "tasks.md")
    if not tasks:
        print("Aucune tâche trouvée dans specs/tasks.md", file=sys.stderr)
        return

    constitution_md = parse_constitution()
    if constitution_md:
        print(f"OK Constitution chargée depuis {CONSTITUTION_PATH}")
    else:
        print(f"INFO Aucune constitution trouvée ({CONSTITUTION_PATH})")

    enriched: list[dict] = []
    for task in tasks:
        spec_path = find_spec_file(task["id"])
        spec = parse_spec(spec_path) if spec_path else None
        enriched.append({"task": task, "spec": spec, "spec_path": spec_path})

    # index
    index_path = OUT_DIR / "index.html"
    index_path.write_text(
        build_index(tasks, enriched, args.project, constitution_md),
        encoding="utf-8",
    )
    print(f"OK {index_path}")

    # detail pages
    for e in enriched:
        if e["spec"] is None:
            print(f"WARN {e['task']['id']}: spec introuvable, page de detail ignoree")
            continue
        detail_path = OUT_DIR / f"{e['task']['id']}.html"
        detail_path.write_text(
            build_detail(e["task"], e["spec"], constitution_md),
            encoding="utf-8",
        )
        print(f"OK {detail_path}")

    print(f"\nDashboard pret : {index_path}")


if __name__ == "__main__":
    main()
