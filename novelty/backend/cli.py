"""Command line for AI agents and people who keep the tracker's data: safer than editing the JSON by hand.

    python novelty/backend/cli.py check                         validate all data, then list what needs attention
    python novelty/backend/cli.py show <task> [<idea>]          print a task's ideas, or one idea, as JSON
    python novelty/backend/cli.py new-idea <task> <id> --title T --parent P [--summary S] [--criterion C] [--edge E] [--why W]
    python novelty/backend/cli.py set <task> <idea> <field>=<value> [...]      e.g. stage="Full run" tested=1000 outcome=met
    python novelty/backend/cli.py add-result <task> <idea> <label> <score> [--ref R] [--ref-name N] [--wl "+5 -2"] [--p 0.03]
    python novelty/backend/cli.py best <task> <idea>            mark the best idea of a task (and unmark the previous one)

Every change is validated before it is written; an invalid change writes nothing. The files keep their layout: one
field per line, short lists on one line, one experiment per line. Values given to `set` are read as JSON when they
parse (numbers, true, null, ["a", "b"]) and as text otherwise.
"""
import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import models  # noqa: E402

DATA = Path(os.environ.get("IDEAS_DATA", HERE.parent / "data"))
ROOT = Path(os.environ.get("IDEAS_ROOT", HERE.parent.parent))


# ---- reading and writing in the files' own layout
def _value(v):
    if isinstance(v, list) and v and all(isinstance(x, list) for x in v):
        return "[\n" + ",\n".join("   " + json.dumps(x, ensure_ascii=False) for x in v) + "\n  ]"
    return json.dumps(v, ensure_ascii=False)


def dumps_ideas(ideas):
    return "[\n" + ",\n".join(
        " {\n" + ",\n".join(f"  {json.dumps(k)}: {_value(v)}" for k, v in i.items()) + "\n }" for i in ideas) + "\n]\n"


def path(task):
    p = DATA / task / "ideas.json"
    if task not in json.loads((DATA / "tasks.json").read_text("utf-8")) or not p.is_file():
        sys.exit(f"No task '{task}'. Tasks: {', '.join(json.loads((DATA / 'tasks.json').read_text('utf-8')))}")
    return p


def load(task):
    return json.loads(path(task).read_text("utf-8"))


def find(ideas, idea_id):
    for i in ideas:
        if i["id"] == idea_id:
            return i
    sys.exit(f"No idea '{idea_id}'. Ideas: {', '.join(i['id'] for i in ideas)}")


def save(task, ideas):
    """Validate every idea and the graph, then write. Nothing is written if anything is wrong."""
    strict = type("StrictIdea", (models.Idea,), {"model_config": {"extra": "forbid"}})
    ids = [i["id"] for i in ideas]
    if len(set(ids)) != len(ids):
        sys.exit("Two ideas have the same id; nothing written.")
    for i in ideas:
        try:
            strict.model_validate(i)
        except Exception as e:  # pydantic's message names the field
            sys.exit(f"Idea '{i.get('id')}' is not valid; nothing written.\n{e}")
        if any(len(e) != 7 for e in i["experiments"]):
            sys.exit(f"Idea '{i['id']}': every experiment needs 7 items; nothing written.")
        for p in i["parents"]:
            if p not in ids:
                sys.exit(f"Idea '{i['id']}': unknown parent '{p}'; nothing written.")
    by_id, state = {i["id"]: i for i in ideas}, {}

    def visit(x):
        if state.get(x) == 1:
            sys.exit(f"Parents form a cycle through '{x}'; nothing written.")
        if state.get(x) != 2:
            state[x] = 1
            for p in by_id[x]["parents"]:
                visit(p)
            state[x] = 2
    for x in by_id:
        visit(x)
    target = path(task)
    crlf = b"\r\n" in target.read_bytes()  # keep the file's own line endings
    target.write_text(dumps_ideas(ideas), "utf-8", newline="\r\n" if crlf else "\n")


def parse(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


# ---- commands
def cmd_check(a):
    import unittest
    import test_api
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(test_api.DataFiles)
    ok = unittest.TextTestRunner(verbosity=0, stream=open(os.devnull, "w")).run(suite)
    for _, err in ok.failures + ok.errors:
        print("INVALID:", err.strip().splitlines()[-1])
    if not ok.wasSuccessful():
        sys.exit(1)
    print("Data is valid.")
    import attention
    from app import project_dict, store
    tasks = [(t, store.task(t), store.ideas(t)) for t in store.task_ids()]
    found = attention.find(project_dict(), tasks, ROOT)
    for f in sorted(found, key=lambda f: f["level"] != "warn"):
        print(f"{f['level'].upper():4} {f['task']}/{f['idea'] or '-'}: {f['message']}")
    if not found:
        print("Nothing needs attention.")


def cmd_show(a):
    ideas = load(a.task)
    print(json.dumps(find(ideas, a.idea) if a.idea else [{k: i[k] for k in ("id", "title", "verdict", "stage")} for i in ideas],
                     ensure_ascii=False, indent=1))


def cmd_new_idea(a):
    ideas = load(a.task)
    if any(i["id"] == a.id for i in ideas):
        sys.exit(f"Idea '{a.id}' exists already.")
    idea = {"id": a.id, "tested": 0, "stage": a.stage, "scope": a.scope, "title": a.title, "verdict": "idea",
            "parents": a.parent, "date": date.today().isoformat(), "summary": a.summary, "experiments": [],
            "final": "Not run yet.", "code": [], "results": []}
    if a.edge:
        idea["edge"] = a.edge
    if a.why:
        idea["edgeWhy"] = a.why
    if a.criterion:
        idea.update(criterion=a.criterion, outcome="pending")
    save(a.task, ideas + [idea])
    print(f"Added '{a.id}' to {a.task}.")


def cmd_set(a):
    ideas = load(a.task)
    idea = find(ideas, a.idea)
    for pair in a.pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            sys.exit(f"Expected field=value, got '{pair}'.")
        if key == "id":
            sys.exit("The id cannot be changed: other ideas point to it.")
        if value == "":
            idea.pop(key, None)  # field= removes an optional field
        else:
            idea[key] = parse(value)
    save(a.task, ideas)
    print(f"Updated {a.task}/{a.idea}: {', '.join(p.partition('=')[0] for p in a.pairs)}.")


def cmd_add_result(a):
    ideas = load(a.task)
    idea = find(ideas, a.idea)
    row = [a.label, parse(a.score), parse(a.ref) if a.ref is not None else None, a.ref_name, a.wl, a.p, a.delta]
    idea["experiments"].append(row)
    save(a.task, ideas)
    print(f"Added a result to {a.task}/{a.idea}: {json.dumps(row, ensure_ascii=False)}")


def cmd_best(a):
    ideas = load(a.task)
    find(ideas, a.idea)
    for i in ideas:
        if i["id"] == a.idea:
            i["best"] = True
        else:
            i.pop("best", None)
    save(a.task, ideas)
    print(f"'{a.idea}' is now the best idea of {a.task}. Update the task's achieved rows (task.json) too.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    s = sub.add_parser("show"); s.add_argument("task"); s.add_argument("idea", nargs="?"); s.set_defaults(fn=cmd_show)
    s = sub.add_parser("new-idea")
    s.add_argument("task"); s.add_argument("id"); s.add_argument("--title", required=True)
    s.add_argument("--parent", action="append", required=True, help="repeat for several parents")
    s.add_argument("--summary", default="To be written."); s.add_argument("--scope", default="Not run yet.")
    s.add_argument("--stage", default="Planned"); s.add_argument("--criterion"); s.add_argument("--edge"); s.add_argument("--why")
    s.set_defaults(fn=cmd_new_idea)
    s = sub.add_parser("set"); s.add_argument("task"); s.add_argument("idea"); s.add_argument("pairs", nargs="+"); s.set_defaults(fn=cmd_set)
    s = sub.add_parser("add-result")
    s.add_argument("task"); s.add_argument("idea"); s.add_argument("label"); s.add_argument("score")
    s.add_argument("--ref"); s.add_argument("--ref-name", default=""); s.add_argument("--wl", default="")
    s.add_argument("--p", default=""); s.add_argument("--delta")
    s.set_defaults(fn=cmd_add_result)
    s = sub.add_parser("best"); s.add_argument("task"); s.add_argument("idea"); s.set_defaults(fn=cmd_best)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
