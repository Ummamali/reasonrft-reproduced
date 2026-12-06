"""Read the boxes, find the moves, score with the authors' function. No model is needed here.

The answer of the method = the attribute steps of the saved answer (its own moves dropped) + the move the program
finds. Two settings are learned: the smallest offset that counts as a move, and the vector of each direction. On the
pilot they are chosen on one half and scored on the other, then the reverse, so no question is scored with settings
chosen on it.

smoke  checks that boxes can be read, draws a few, and stops the notebook if no box finder works.
pilot  the cheap test: 200 questions per test set.
"""
import json
import sys
from collections import Counter

import numpy as np

from improvement.report import sign_test
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions
from reason_rft.scoring import author_scorer

from . import geometry as geo
from .queries import VERSIONS, build, split_queries, steps
from .settings import (BOX_MODELS, RESULTS, RUNS, SAME_VIEW, SMOKE_MIN_BOXES, THRESHOLDS, boxes_file, fold, in_split,
                       passes_for, saved_answer_file)

MOVE = "change_position"


def report(split):
    names = passes_for(split)
    queries = {q["i"]: q for q in split_queries(split)}
    replies = {m: {n: read_predictions(boxes_file(m, n)) for n in names} for m in BOX_MODELS}
    checks = box_checks(replies, queries, names)
    if split == "smoke":
        smoke(replies, checks)
        return

    scorer = author_scorer("ST-ID")
    kinds = ["b0", "median"] if len(names) > 1 else ["b0"]
    out = {"split": split, "box_checks": checks, "results": {}}
    rows = []
    for model in BOX_MODELS:
        if checks[model]["b0"]["replies"] < len(queries):
            print(f"{model}: boxes missing, skipped")
            continue
        boxes = {n: {i: geo.parse_box(r["pred"]) for i, r in replies[model][n].items()} for n in names}
        for kind in kinds:
            name = f"{model} / {'b0 alone' if kind == 'b0' else 'median of ' + str(len(names))}"
            result, questions = evaluate(split, boxes, kind, scorer)
            out["results"][name] = result
            rows += [{"setting": name, **q} for q in questions]
    best = max(out["results"], key=lambda n: out["results"][n]["Pooled"]["scores"]["Saved steps + program move"])
    out["best"] = best
    print_report(out)
    (RESULTS / f"report_{split}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    with (RESULTS / f"report_{split}_questions.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print("\nSaved", RESULTS / f"report_{split}.json")


# ---------------------------------------------------------------- boxes
def box_checks(replies, queries, names):
    """Per model and pass: replies, readable boxes, boxes with a coordinate above 1000, replies that think first."""
    checks = {}
    for model in BOX_MODELS:
        checks[model] = {}
        for n in names:
            got = [replies[model][n][i]["pred"] for i in queries if i in replies[model][n]]
            boxes = [geo.parse_box(t) for t in got]
            checks[model][n] = {
                "queries": len(queries), "replies": len(got),
                "readable": round(sum(b is not None for b in boxes) / max(len(got), 1), 3),
                "above_1000": sum(b is not None and max(b) > 1000 for b in boxes),
                "thinks": sum("<think>" in t for t in got),
            }
    return checks


def point_table(boxes, kind):
    """{query i: foot point} from b0 alone or from the median box of all passes."""
    out = {}
    for i in boxes["b0"]:
        box = boxes["b0"][i] if kind == "b0" else geo.median_box([boxes[n].get(i) for n in boxes])
        if box:
            out[i] = geo.foot(box)
    return out


def scenes(split, points):
    """{(run, i): {"init": {k: point}, version: {k: point}}} for the split's questions."""
    _, uses = build()
    out = {}
    for (run, i), use in uses.items():
        if in_split(i, split):
            out[(run, i)] = {part: {k: points[qi] for k, qi in use[part].items() if qi in points}
                             for part in ["init"] + VERSIONS}
    return out


# ---------------------------------------------------------------- scoring
def answer_text(items):
    return "<answer>" + ", ".join(f"{f}({k}, {v})" for f, k, v in items) + "</answer>"


def evaluate(split, boxes, kind, scorer):
    """Scores and move checks per test set and pooled, and one row per question."""
    points = point_table(boxes, kind)
    found = scenes(split, points)
    result, rows = {}, []
    for run, benchmark in RUNS.items():
        saved = read_predictions(saved_answer_file(run))
        questions = [q for q in core_questions(benchmark, "RFT") if in_split(q["i"], split)]
        maps = {}
        for version in VERSIONS:
            pairs = [(s[version][k], s["init"][k]) for (r, _), s in found.items() if r == run
                     for k in s["init"] if k in s[version]]
            maps[version] = None if run in SAME_VIEW else geo.floor_map(pairs)
        per_q = []
        _, uses = build()
        for q in questions:
            s = found[(run, q["i"])]
            offs = {v: geo.offsets(s["init"], s[v], maps[v]) for v in VERSIONS}
            gold = steps(q["answer"])
            own = steps(saved[q["i"]]["pred"])
            per_q.append({
                "run": run, "i": q["i"], "answer": q["answer"], "single": saved[q["i"]]["pred"],
                "saved_steps": [x for x in own if x[0] != MOVE], "gold_steps": [x for x in gold if x[0] != MOVE],
                "moves": {k: v for f, k, v in gold if f == MOVE}, "objects": len(uses[(run, q["i"])]["init"]),
                "located": len(offs["pred"]), "top": {v: geo.largest(offs[v]) for v in VERSIONS},
            })
        result[run] = score_set(per_q, scorer)
        rows += [{"run": p["run"], "i": p["i"], "moves": p["moves"], "objects": p["objects"],
                  "top": None if not p["top"]["pred"] else [p["top"]["pred"][0], [round(float(x), 1) for x in p["top"]["pred"][1]], round(p["top"]["pred"][2], 1)],
                  "program": p["program"], "single_points": p["points"]["single"], "method_points": p["points"]["method"]}
                 for p in per_q]
        result.setdefault("_all", []).extend(per_q)
    pooled = result.pop("_all")
    result["Pooled"] = summarise(pooled, scorer, already_chosen=True)
    return result, rows


def predicted_move(p, version, centres, threshold):
    top = p["top"][version]
    if top and top[2] > threshold:
        return (MOVE, top[0], geo.direction(top[1], centres))
    return None


def choose(train, scorer, attributes):
    """Direction vectors and the move threshold that do best on these questions."""
    pairs = [(p["top"]["pred"][1], p["moves"][p["top"]["pred"][0]]) for p in train
             if p["top"]["pred"] and p["top"]["pred"][0] in p["moves"]]
    centres = geo.calibrate(pairs)
    with_move, without, size = [], [], []
    for p in train:
        move = predicted_move(p, "pred", centres, -1)
        without.append(scorer(answer_text(p[attributes]), p["answer"]))
        with_move.append(scorer(answer_text(p[attributes] + [move]), p["answer"]) if move else without[-1])
        size.append(p["top"]["pred"][2] if p["top"]["pred"] else -1)
    totals = [sum(w if s > t else o for w, o, s in zip(with_move, without, size)) for t in THRESHOLDS]
    return centres, THRESHOLDS[int(np.argmax(totals))]


def score_set(per_q, scorer):
    """Choose on one half, score the other, for each question; then summarise."""
    for attributes, key in [("saved_steps", "program"), ("gold_steps", "program_gold")]:
        for half in (0, 1):
            train = [p for p in per_q if fold(p["i"]) != half]
            centres, threshold = choose(train, scorer, attributes)
            for p in per_q:
                if fold(p["i"]) == half:
                    move = predicted_move(p, "pred", centres, threshold)
                    p[key] = list(move) if move else None
                    p.setdefault("chosen", {})[f"{attributes} half {half}"] = threshold
                    if attributes == "saved_steps":
                        p["prior_direction"] = geo.direction(p["top"]["pred"][1]) if p["top"]["pred"] else None
                        p["calibrated_direction"] = (geo.direction(p["top"]["pred"][1], centres)
                                                     if p["top"]["pred"] else None)
    return summarise(per_q, scorer)


def summarise(per_q, scorer, already_chosen=False):
    def score(items, p):
        return scorer(answer_text(items), p["answer"])

    columns = {
        "Single answer (baseline)": lambda p: scorer(p["single"], p["answer"]),
        "Saved steps, moves dropped": lambda p: score(p["saved_steps"], p),
        "Saved steps + program move": lambda p: score(p["saved_steps"] + ([tuple(p["program"])] if p["program"] else []), p),
        "Correct attribute steps, no move (diagnostic)": lambda p: score(p["gold_steps"], p),
        "Correct attribute steps + program move (diagnostic)":
            lambda p: score(p["gold_steps"] + ([tuple(p["program_gold"])] if p["program_gold"] else []), p),
        "Saved steps + correct move (ceiling)": lambda p: score(p["saved_steps"] + [(MOVE, k, v) for k, v in p["moves"].items()], p),
    }
    points = {name: [f(p) for p in per_q] for name, f in columns.items()}
    for p, single, method in zip(per_q, points["Single answer (baseline)"], points["Saved steps + program move"]):
        p["points"] = {"single": round(single, 4), "method": round(method, 4)}
    better = sum(m > s + 1e-9 for s, m in zip(points["Single answer (baseline)"], points["Saved steps + program move"]))
    worse = sum(m < s - 1e-9 for s, m in zip(points["Single answer (baseline)"], points["Saved steps + program move"]))

    moved = [p for p in per_q if p["moves"]]
    still = [p for p in per_q if not p["moves"]]
    found = {v: sum(bool(p["top"][v]) and p["top"][v][0] in p["moves"] for p in moved) for v in VERSIONS}
    hits = [p for p in moved if p["top"]["pred"] and p["top"]["pred"][0] in p["moves"]]
    exact = sum(bool(p["program"]) and p["moves"].get(p["program"][1]) == p["program"][2] for p in moved)
    return {
        "questions": len(per_q),
        "scores": {name: round(100 * sum(v) / len(v), 2) for name, v in points.items()},
        "method vs single": {"better": better, "worse": worse, "p": round(sign_test(better, worse), 4)},
        "moves": {
            "questions with a move": len(moved),
            "moved object has the largest offset (final description: saved steps)": found["pred"],
            "... with the listed description": found["orig"],
            "... with the correct description (diagnostic)": found["gold"],
            "direction right, fixed vectors": sum(p["prior_direction"] == p["moves"][p["top"]["pred"][0]] for p in hits),
            "direction right, calibrated on the other half": sum(p["calibrated_direction"] == p["moves"][p["top"]["pred"][0]] for p in hits),
            "program adds the exact move": exact,
            "program adds a move where there is none": sum(bool(p["program"]) for p in still),
            "program adds no move where there is one": sum(not p["program"] for p in moved),
            "separation of largest offset, move vs none (AUC)": auc([p["top"]["pred"][2] if p["top"]["pred"] else 0 for p in moved],
                                                                    [p["top"]["pred"][2] if p["top"]["pred"] else 0 for p in still]),
        },
        "objects located in both images": round(sum(p["located"] for p in per_q) / max(sum(p["objects"] for p in per_q), 1), 3),
        "thresholds chosen": dict(Counter(json.dumps(p.get("chosen", {}), sort_keys=True) for p in per_q)) if not already_chosen else None,
    }


def auc(positives, negatives):
    """Chance that a random question with a move has a larger offset than one without (ties count half)."""
    if not positives or not negatives:
        return None
    wins = sum((a > b) + 0.5 * (a == b) for a in positives for b in negatives)
    return round(wins / (len(positives) * len(negatives)), 3)


# ---------------------------------------------------------------- output
def print_report(out):
    for name, result in out["results"].items():
        print(f"\n==== {name}" + ("   <- best" if name == out["best"] else ""))
        cols = list(RUNS) + ["Pooled"]
        print(f"{'':52}" + "".join(f"{c.replace('ST-2B-RFT-', ''):>16}" for c in cols))
        for score in result["Pooled"]["scores"]:
            print(f"{score[:52]:52}" + "".join(f"{result[c]['scores'][score]:>16.2f}" for c in cols))
        print(f"{'method vs single: better / worse / p':52}" + "".join(
            f"{'%d/%d/%.3f' % (result[c]['method vs single']['better'], result[c]['method vs single']['worse'], result[c]['method vs single']['p']):>16}"
            for c in cols))
        for m in result["Pooled"]["moves"]:
            print(f"{m[:52]:52}" + "".join(f"{str(result[c]['moves'][m]):>16}" for c in cols))


def smoke(replies, checks):
    print(json.dumps(checks, indent=1))
    for model in BOX_MODELS:
        first = next(iter(replies[model]["b0"].values()), None)
        if first:
            print(f"\n{model}, example reply to '{first['id'].split('|')[1]}':\n{first['pred'][:600]}")
    draw(replies)
    best = max(checks[m]["b0"]["readable"] for m in BOX_MODELS)
    if best < SMOKE_MIN_BOXES:
        sys.exit(f"No box finder gives readable boxes for {SMOKE_MIN_BOXES:.0%} of queries. Read the replies above.")
    print("\nSmoke test passed: at least one box finder gives readable boxes.")


def draw(replies):
    """Starting image with its boxes next to the final image with its boxes (saved-steps description), labelled by
    object id. A few smoke questions, per box model."""
    from PIL import Image, ImageDraw
    _, uses = build()
    queries = {q["i"]: q for q in build()[0]}
    folder = RESULTS / "smoke_draw"
    folder.mkdir(parents=True, exist_ok=True)
    for model in BOX_MODELS:
        boxes = {i: geo.parse_box(r["pred"]) for i, r in replies[model]["b0"].items()}
        for run in ["ST-2B-RFT-ID", "ST-2B-RFT-DSL"]:
            for i in [0, 125]:
                use = uses[(run, i)]
                panels = []
                for part in ["init", "pred"]:
                    ids = use[part]
                    if not ids:
                        continue
                    image = Image.open(queries[next(iter(ids.values()))]["images"][0]).convert("RGB")
                    pen = ImageDraw.Draw(image)
                    w, h = image.size
                    for k, qi in ids.items():
                        b = boxes.get(qi)
                        if b:
                            xy = [b[0] * w / 1000, b[1] * h / 1000, b[2] * w / 1000, b[3] * h / 1000]
                            pen.rectangle(xy, outline=(255, 0, 0), width=2)
                            pen.text((xy[0] + 2, xy[1] + 1), k, fill=(255, 255, 0))
                    panels.append(image)
                if len(panels) == 2:
                    both = Image.new("RGB", (panels[0].width + panels[1].width, max(p.height for p in panels)))
                    both.paste(panels[0], (0, 0))
                    both.paste(panels[1], (panels[0].width, 0))
                    both.save(folder / f"{model}-{run}-{i}.png")
    print("Drawings saved in", folder)
