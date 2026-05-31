"""Generate specs/dashboard/index.html and per-task detail pages from specs/."""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
SPECS_DIR = ROOT / "specs"
OUT_DIR = SPECS_DIR / "dashboard"

STATUS_COLORS = {
    "DONE": ("#22c55e", "#f0fdf4"),
    "IN_PROGRESS": ("#3b82f6", "#eff6ff"),
    "TESTING": ("#f59e0b", "#fffbeb"),
    "BLOCKED": ("#ef4444", "#fef2f2"),
    "TODO": ("#9ca3af", "#f8fafc"),
}
STATUS_ICONS = {
    "DONE": "✅",
    "IN_PROGRESS": "🔄",
    "TESTING": "🧪",
    "BLOCKED": "🔴",
    "TODO": "📋",
}

# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_tasks_md(path: Path) -> list[dict]:
    tasks = []
    if not path.exists():
        return tasks
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(TASK-\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if m:
            tasks.append({
                "id": m.group(1),
                "name": m.group(2).strip(),
                "status": m.group(3).strip(),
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
        # format: - [ ] text  ou  - [x] text
        m = re.match(r"-\s*\[([x ])\]\s*(.+)", line)
        if m:
            micro_tasks.append({"done": m.group(1).lower() == "x", "text": m.group(2).strip()})
            continue
        # format numéroté: 1. text  ou  1. MT-1: text (done inféré depuis le statut global)
        m = re.match(r"\d+\.\s+(.+)", line)
        if m:
            micro_tasks.append({"done": None, "text": m.group(1).strip()})

    progress = section("Progress").splitlines()[0].strip() if section("Progress") else ""

    return {
        "objective": objective,
        "micro_tasks": micro_tasks,
        "progress": progress,
        "full_text": text,
    }


def find_spec_file(task_id: str) -> Path | None:
    for p in SPECS_DIR.rglob("*.md"):
        if p.parent.name == "dashboard" or p.name == "tasks.md":
            continue
        content = p.read_text(encoding="utf-8")
        if task_id in content:
            return p
    return None


# ---------------------------------------------------------------------------
# HTML helpers
# ---------------------------------------------------------------------------

CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
       background: #f8f9fa; color: #212529; font-size: 14px; }
.container { max-width: 960px; margin: 0 auto; padding: 24px 16px; }
h1 { font-size: 22px; font-weight: 700; color: #111; }
.meta { color: #6c757d; font-size: 12px; margin-top: 4px; margin-bottom: 24px; }
.summary { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 24px; }
.summary-item { background: #fff; border: 1px solid #e2e8f0; border-radius: 8px;
                padding: 10px 16px; display: flex; align-items: center; gap: 8px; }
.summary-count { font-size: 20px; font-weight: 700; }
.badge { display: inline-block; padding: 3px 10px; border-radius: 12px;
         font-size: 12px; font-weight: 600; color: #fff; white-space: nowrap; }
table { width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px;
        overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,.08); table-layout: fixed; }
thead { background: #f1f5f9; }
th { padding: 10px 12px; text-align: left; font-size: 12px; font-weight: 600;
     color: #475569; text-transform: uppercase; letter-spacing: .04em;
     border-bottom: 1px solid #e2e8f0; }
tbody tr.task-row { cursor: pointer; transition: background .15s; }
tbody tr.task-row:nth-child(4n+1) { background: #fafafa; }
tbody tr.task-row:hover { background: #f0f4ff !important; }
td { padding: 10px 12px; vertical-align: middle; border-bottom: 1px solid #f1f5f9; }
.task-id { font-family: monospace; font-size: 12px; color: #1e40af; font-weight: 600; }
.task-id a { color: inherit; text-decoration: none; }
.task-id a:hover { text-decoration: underline; }
.task-name { font-weight: 500; }
.obj-text { color: #475569; overflow: hidden;
            text-overflow: ellipsis; white-space: nowrap; }
.date-cell { color: #6c757d; font-size: 12px; white-space: nowrap; }
tr.accordion-row { display: none; }
tr.accordion-row.open { display: table-row; }
td.accordion-cell { padding: 0 !important; border-bottom: 2px solid #e2e8f0; }
.accordion-inner { padding: 14px 20px; border-left: 4px solid #ccc; }
.microtask-list { list-style: none; margin-top: 8px; }
.microtask-list li { padding: 2px 0; font-size: 13px; }
.detail-link { display: inline-block; margin-top: 10px; font-size: 13px;
               color: #1e40af; text-decoration: none; }
.detail-link:hover { text-decoration: underline; }
.arrow { float: right; transition: transform .2s; font-size: 11px; color: #9ca3af; }
tr.task-row.expanded .arrow { transform: rotate(180deg); }
.warn { margin-top: 24px; background: #fffbeb; border: 1px solid #fde68a;
        border-radius: 8px; padding: 12px 16px; font-size: 13px; color: #92400e; }
/* Detail page */
.back { display: inline-block; margin-bottom: 20px; color: #1e40af;
        text-decoration: none; font-size: 13px; }
.back:hover { text-decoration: underline; }
.spec-body { background: #fff; border-radius: 8px; padding: 24px;
             box-shadow: 0 1px 3px rgba(0,0,0,.08); line-height: 1.6; }
.spec-body h1 { font-size: 20px; margin-bottom: 16px; }
.spec-body h2 { font-size: 15px; margin: 20px 0 8px; color: #1e40af; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }
.spec-body h3 { font-size: 14px; margin: 14px 0 6px; }
.spec-body ul, .spec-body ol { padding-left: 20px; margin: 6px 0; }
.spec-body li { margin: 2px 0; }
.spec-body code { background: #f1f5f9; padding: 1px 5px; border-radius: 3px;
                  font-family: monospace; font-size: 12px; }
.spec-body pre { background: #f1f5f9; padding: 12px; border-radius: 6px;
                 overflow-x: auto; margin: 8px 0; font-size: 12px; }
.spec-body pre code { background: none; padding: 0; }
.spec-body strong { font-weight: 600; }
""".strip()

JS = """
function toggleRow(taskId) {
  var row = document.getElementById('acc-' + taskId);
  var trigger = document.getElementById('row-' + taskId);
  var isOpen = row.classList.contains('open');
  document.querySelectorAll('.accordion-row.open').forEach(function(r) { r.classList.remove('open'); });
  document.querySelectorAll('.task-row.expanded').forEach(function(r) { r.classList.remove('expanded'); });
  if (!isOpen) { row.classList.add('open'); trigger.classList.add('expanded'); }
}
""".strip()


def badge_html(status: str) -> str:
    color, _ = STATUS_COLORS.get(status, ("#9ca3af", "#f8fafc"))
    icon = STATUS_ICONS.get(status, "")
    return f'<span class="badge" style="background:{color}">{icon} {status}</span>'


def accordion_inner_html(spec: dict, task_id: str, has_detail: bool, status: str) -> str:
    _, bg = STATUS_COLORS.get(status, ("#ccc", "#f8f9fa"))
    color, _ = STATUS_COLORS.get(status, ("#ccc", "#f8f9fa"))
    items = ""
    task_done = status == "DONE"
    for mt in spec["micro_tasks"]:
        done = task_done if mt["done"] is None else mt["done"]
        cb = "☑" if done else "☐"
        items += f"<li>{cb} {_esc(mt['text'])}</li>"
    micro_section = f'<ul class="microtask-list">{items}</ul>' if items else "<p><em>Aucune micro-task trouvée.</em></p>"
    detail_link = f'<a class="detail-link" href="{task_id}.html">Voir le détail complet →</a>' if has_detail else ""
    obj = f"<p style='color:#475569;font-size:13px;margin-bottom:6px'>{_esc(spec['objective'])}</p>" if spec["objective"] else ""
    return (
        f'<div class="accordion-inner" style="border-left-color:{color};background:{bg}">'
        f"{obj}{micro_section}{detail_link}</div>"
    )


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _md_to_html(text: str) -> str:
    """Minimal markdown → HTML converter for spec detail pages."""
    lines = text.splitlines()
    html_lines: list[str] = []
    in_code = False
    in_ul = False

    def close_ul():
        nonlocal in_ul
        if in_ul:
            html_lines.append("</ul>")
            in_ul = False

    for line in lines:
        if line.startswith("```"):
            close_ul()
            if in_code:
                html_lines.append("</code></pre>")
                in_code = False
            else:
                html_lines.append("<pre><code>")
                in_code = True
            continue
        if in_code:
            html_lines.append(_esc(line))
            continue

        # headings
        m = re.match(r"(#{1,3})\s+(.*)", line)
        if m:
            close_ul()
            lvl = len(m.group(1))
            html_lines.append(f"<h{lvl}>{_esc(m.group(2))}</h{lvl}>")
            continue

        # list items
        m = re.match(r"-\s+\[([x ])\]\s+(.*)", line)
        if m:
            if not in_ul:
                html_lines.append('<ul class="microtask-list">')
                in_ul = True
            cb = "☑" if m.group(1).lower() == "x" else "☐"
            html_lines.append(f"<li>{cb} {_inline(_esc(m.group(2)))}</li>")
            continue

        m = re.match(r"[-*]\s+(.*)", line)
        if m:
            if not in_ul:
                html_lines.append("<ul>")
                in_ul = True
            html_lines.append(f"<li>{_inline(_esc(m.group(1)))}</li>")
            continue

        close_ul()

        if line.strip() == "---":
            html_lines.append("<hr>")
            continue

        if line.strip() == "":
            html_lines.append("<br>")
            continue

        html_lines.append(f"<p>{_inline(_esc(line))}</p>")

    close_ul()
    return "\n".join(html_lines)


def _inline(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    return text


# ---------------------------------------------------------------------------
# Page builders
# ---------------------------------------------------------------------------

def build_index(tasks: list[dict], enriched: list[dict], project: str = "Project") -> str:
    counts: dict[str, int] = {}
    for t in tasks:
        counts[t["status"]] = counts.get(t["status"], 0) + 1

    summary_html = ""
    for status, count in sorted(counts.items()):
        icon = STATUS_ICONS.get(status, "")
        color, _ = STATUS_COLORS.get(status, ("#9ca3af", "#f8fafc"))
        summary_html += (
            f'<div class="summary-item">'
            f'<span class="badge" style="background:{color}">{icon} {status}</span>'
            f'<span class="summary-count">{count}</span></div>'
        )

    rows_html = ""
    warnings: list[str] = []
    for i, e in enumerate(enriched):
        t = e["task"]
        spec = e.get("spec")
        has_detail = spec is not None
        status = spec["progress"] if spec and spec["progress"] else t["status"]
        obj = spec["objective"] if spec else ""
        obj_short = (obj[:57] + "…") if len(obj) > 60 else obj

        acc_content = accordion_inner_html(spec, t["id"], has_detail, status) if spec else (
            '<div class="accordion-inner"><em>Fichier spec introuvable.</em></div>'
        )

        if not has_detail:
            warnings.append(f"{t['id']} ({t['name']}) : fichier spec introuvable.")

        detail_cell = (
            f'<a class="task-id" href="{t["id"]}.html" onclick="event.stopPropagation()">'
            f'{t["id"]}</a>'
        ) if has_detail else f'<span class="task-id">{t["id"]}</span>'

        rows_html += (
            f'<tr class="task-row" id="row-{t["id"]}" onclick="toggleRow(\'{t["id"]}\')">'
            f'<td>{detail_cell}</td>'
            f'<td class="task-name">{_esc(t["name"])} <span class="arrow">▼</span></td>'
            f'<td>{badge_html(status)}</td>'
            f'<td class="date-cell">{t["started"]}</td>'
            f'<td class="date-cell">{t["updated"]}</td>'
            f'<td class="obj-text">{_esc(obj_short)}</td>'
            f'</tr>'
            f'<tr class="accordion-row" id="acc-{t["id"]}">'
            f'<td class="accordion-cell" colspan="6">{acc_content}</td>'
            f'</tr>'
        )

    warn_html = ""
    if warnings:
        items = "".join(f"<li>{_esc(w)}</li>" for w in warnings)
        warn_html = f'<div class="warn"><strong>⚠️ Avertissements</strong><ul>{items}</ul></div>'

    today = date.today().isoformat()
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{project} — Dashboard</title>
<style>{CSS}</style>
</head>
<body>
<div class="container">
  <h1>📋 {project} — Project Dashboard</h1>
  <p class="meta">Généré le {today}</p>
  <div class="summary">{summary_html}</div>
  <table>
    <colgroup>
      <col style="width:11%">
      <col style="width:32%">
      <col style="width:9%">
      <col style="width:9%">
      <col style="width:9%">
      <col style="width:30%">
    </colgroup>
    <thead>
      <tr>
        <th>ID</th><th>Tâche</th><th>Statut</th>
        <th>Démarré</th><th>Mis à jour</th><th>Objectif</th>
      </tr>
    </thead>
    <tbody>{rows_html}</tbody>
  </table>
  {warn_html}
</div>
<script>{JS}</script>
</body>
</html>"""


def build_detail(task: dict, spec: dict) -> str:
    status = spec["progress"] if spec["progress"] else task["status"]
    today = date.today().isoformat()
    body = _md_to_html(spec["full_text"])
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{task["id"]} — {task["name"]}</title>
<style>{CSS}</style>
</head>
<body>
<div class="container">
  <a class="back" href="index.html">← Retour au dashboard</a>
  <div style="display:flex;align-items:center;gap:12px;margin-bottom:20px">
    <h1 style="margin:0">{task["id"]} — {_esc(task["name"])}</h1>
    {badge_html(status)}
  </div>
  <p class="meta">Généré le {today} · Démarré: {task["started"]} · Mis à jour: {task["updated"]}</p>
  <div class="spec-body">{body}</div>
</div>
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

    enriched: list[dict] = []
    for task in tasks:
        spec_path = find_spec_file(task["id"])
        spec = parse_spec(spec_path) if spec_path else None
        enriched.append({"task": task, "spec": spec, "spec_path": spec_path})

    # index
    index_path = OUT_DIR / "index.html"
    index_path.write_text(build_index(tasks, enriched, args.project), encoding="utf-8")
    print(f"OK {index_path}")

    # detail pages
    for e in enriched:
        if e["spec"] is None:
            print(f"WARN {e['task']['id']}: spec introuvable, page de detail ignoree")
            continue
        detail_path = OUT_DIR / f"{e['task']['id']}.html"
        detail_path.write_text(build_detail(e["task"], e["spec"]), encoding="utf-8")
        print(f"OK {detail_path}")

    print(f"\nDashboard pret : {index_path}")


if __name__ == "__main__":
    main()
