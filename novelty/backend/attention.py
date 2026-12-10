"""Checks that find what needs attention in the tracker: stale plans, paths that no longer exist, results the task
summary does not show yet. Used by GET /api/attention and shown on the overview.

Each finding: {"kind", "level" ("warn" or "info"), "task", "idea" (or None), "message"}.
"""
from datetime import date
from glob import glob
from pathlib import Path

STALE_DAYS = 14  # an idea still in an early stage after this many days is stale


def _day(text):
    """A full date (YYYY-MM-DD) or None: month-only dates such as 2026-12 cannot be aged."""
    try:
        return date.fromisoformat(text[:10]) if len(text) >= 10 else None
    except ValueError:
        return None


def _exists(root, path):
    path = path.rstrip("/")
    if any(c in path for c in "*?["):
        return bool(glob(str(root / path)))
    return (root / path).exists()


def find(project, tasks, root, today=None):
    """tasks: list of (task_id, task, ideas). root: the project folder that code and results paths are relative to."""
    today = today or date.today()
    stages = project["stages"]
    early = stages[:max(1, len(stages) // 2)]  # the first half of the pipeline: plans and cheap tests
    out = []

    def add(kind, level, tid, idea, message):
        out.append({"kind": kind, "level": level, "task": tid, "idea": idea and idea["id"], "message": message})

    for tid, task, ideas in tasks:
        work = [i for i in ideas if i["verdict"] != "base"]
        if work and not any(i.get("best") for i in work):
            add("no-best", "info", tid, None, "No idea is marked as the best so far.")
        best = next((i for i in work if i.get("best")), None)
        if best and best["verdict"] != "unp":
            rows = [r for a in task["about"]["achieved"] for r in a["rows"]]
            if rows and all(r[3] is None for r in rows):
                add("summary-behind", "warn", tid, best,
                    f"'{best['title']}' is marked best, but the task summary (achieved rows) has no 'our best' score.")
        for i in ideas:
            if i["stage"] not in stages:
                add("unknown-stage", "info", tid, i, f"Stage '{i['stage']}' is not one of the pipeline's stages.")
            day = _day(i["date"])
            if day and i["stage"] in early and i["verdict"] in ("idea", "pro", "neu") and (today - day).days > STALE_DAYS:
                add("stale", "warn", tid, i, f"Still '{i['stage']}' after {(today - day).days} days. Run it, or record why not.")
            if i["verdict"] == "pro" and i["tested"] < task["total"] and not i.get("next"):
                add("no-next", "info", tid, i, "Promising, but no next step is written down.")
            if i["verdict"] == "idea" and not i.get("criterion"):
                add("no-criterion", "info", tid, i, "No success rule yet. Write it down before the run, so the result cannot move it.")
            if i.get("criterion") and i.get("outcome", "pending") == "pending" and i["verdict"] not in ("idea", "base"):
                add("outcome-pending", "warn", tid, i, "Has a verdict, but the outcome of its success rule is still pending.")
            if i["verdict"] != "idea" and i["tested"] == 0:
                add("verdict-without-test", "warn", tid, i, "Has a verdict but has not been tested on anything.")
            for p in i["code"] + i["results"]:
                if not _exists(root, p):
                    add("missing-path", "warn", tid, i, f"Path not found in the project: {p}")
    return out
