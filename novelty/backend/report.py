"""Markdown reports of the tracker's data, for writing up results (GET /api/report.md, /api/tasks/{task}/report.md)."""

LABEL = {"pro": "Promising", "neu": "Neutral", "unp": "Unpromising", "idea": "Untested", "base": "Baseline"}


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v).replace("|", "\\|").replace("\n", " ")


def _delta(score, ref, override):
    if override is not None:
        return str(override)
    if isinstance(score, (int, float)) and isinstance(ref, (int, float)):
        d = score - ref
        return ("+" if d >= 0 else "−") + f"{abs(d):.1f}"
    return ""


def task_report(task_id, task, ideas, project, level=1):
    unit = project["labels"]["unit"]
    h = "#" * level
    out = [f"{h} {task['title']}", "", task["about"]["line"], ""]
    by_id = {i["id"]: i for i in ideas}
    best = [i for i in ideas if i.get("best")]
    if best:
        out += [f"Best so far: **{best[0]['title']}**.", ""]
    counts = {}
    for i in ideas:
        counts[i["verdict"]] = counts.get(i["verdict"], 0) + 1
    out += ["Ideas: " + ", ".join(f"{n} {LABEL[v].lower()}" for v, n in counts.items()), ""]
    for i in sorted(ideas, key=lambda i: i["date"]):
        out += [f"{h}# {i['title']} ({LABEL[i['verdict']]}{', best so far' if i.get('best') else ''})", ""]
        meta = [f"Date: {i['date']}", f"Stage: {i['stage']}", f"Tested: {i['tested']:,} of {task['total']:,} {unit}"]
        if i["parents"]:
            meta.append("Grew out of: " + ", ".join(by_id[p]["title"] for p in i["parents"] if p in by_id))
        if i.get("tags"):
            meta.append("Tags: " + ", ".join(i["tags"]))
        out += ["- " + m for m in meta] + [""]
        if i.get("edgeWhy"):
            out += [f"*Why:* {i['edgeWhy']}", ""]
        out += [i["summary"], ""]
        if i["experiments"]:
            out += ["| Experiment | Score | Reference | Δ | + / − | p |", "|---|---:|---|---:|---:|---:|"]
            for label, score, ref, ref_name, wl, p, delta in i["experiments"]:
                refs = " ".join(x for x in (_cell(ref), _cell(ref_name)) if x)
                out.append(f"| {_cell(label)} | {_cell(score)} | {refs} | {_delta(score, ref, delta)} | {_cell(wl)} | {_cell(p)} |")
            out.append("")
        out += [f"*Verdict:* {i['final']}", ""]
        if i.get("next"):
            out += [f"*Next:* {i['next']}", ""]
    return "\n".join(out)


def digest(project, tasks, days, today):
    """What happened in the last `days` days, by idea date: for a weekly meeting. tasks: list of (task_id, task, ideas)."""
    from datetime import date, timedelta
    since = today - timedelta(days=days)
    out = [f"# {project['title']}: the last {days} days", "", f"{since.isoformat()} to {today.isoformat()}, by each idea's date.", ""]
    undated = []
    for tid, task, ideas in tasks:
        recent = []
        for i in ideas:
            try:
                d = date.fromisoformat(i["date"][:10]) if len(i["date"]) >= 10 else None
            except ValueError:
                d = None
            if d is None:
                undated.append(i["title"])
            elif d >= since:
                recent.append(i)
        if not recent:
            continue
        out += [f"## {task['title']}", ""]
        for i in sorted(recent, key=lambda i: i["date"], reverse=True):
            line = f"- **{i['title']}** ({LABEL[i['verdict']]}, {i['stage']}, {i['date']})"
            if i.get("criterion"):
                line += f". Success rule {i.get('outcome', 'pending')}"
            out.append(line)
            out.append(f"  {i['final']}")
            if i.get("next"):
                out.append(f"  *Next:* {i['next']}")
        out.append("")
    if len(out) == 4:
        out += ["Nothing dated in this period.", ""]
    nxt = [(task["title"], i) for _, task, ideas in tasks for i in ideas if i.get("next")]
    if nxt:
        out += ["## Next steps", ""] + [f"- {t}: **{i['title']}**: {i['next']}" for t, i in nxt] + [""]
    if undated:
        out += [f"_{len(undated)} ideas have only a month as their date and are not included._", ""]
    return "\n".join(out)


def project_report(project, tasks):
    """tasks: list of (task_id, task, ideas)"""
    out = [f"# {project['title']}", ""]
    if project.get("description"):
        out += [project["description"], ""]
    for tid, task, ideas in tasks:
        out += [task_report(tid, task, ideas, project, level=2), ""]
    return "\n".join(out)
