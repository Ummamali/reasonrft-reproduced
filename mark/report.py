"""Score both arms with the authors' function against the reproduction's saved answer (native images)."""
import json

from improvement.report import sign_test
from locate.queries import steps
from locate.report import MOVE
from locate.settings import RUNS, saved_answer_file
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions
from reason_rft.scoring import author_scorer

from .generate import answers_file
from .settings import ARMS, MAIN_ARM, RESULTS


def move_counts(items):
    """How the answers handle moves: correct moves given, moves given where the object did not move."""
    out = {"moves in the correct answers": 0, "correct move given (object and direction)": 0,
           "moved object named, wrong direction": 0, "move given for an object that did not move": 0}
    for pred, answer in items:
        gold = {k: v for f, k, v in steps(answer) if f == MOVE}
        given = {k: v for f, k, v in steps(pred) if f == MOVE}
        out["moves in the correct answers"] += len(gold)
        for k, v in given.items():
            if k not in gold:
                out["move given for an object that did not move"] += 1
            elif gold[k] == v:
                out["correct move given (object and direction)"] += 1
            else:
                out["moved object named, wrong direction"] += 1
    return out


def compare(a, b):
    better = sum(x > y + 1e-9 for x, y in zip(a, b))
    worse = sum(x < y - 1e-9 for x, y in zip(a, b))
    return {"better": better, "worse": worse, "p": round(sign_test(better, worse), 4)}


def report(split):
    scorer = author_scorer("ST-ID")
    out = {"split": split, "main arm": MAIN_ARM, "runs": {}}
    pooled = {name: [] for name in ["single"] + ARMS}
    for run, benchmark in RUNS.items():
        answers = {q["i"]: q["answer"] for q in core_questions(benchmark, "RFT")}
        single = read_predictions(saved_answer_file(run))
        preds = {arm: read_predictions(answers_file(arm, run)) for arm in ARMS}
        ids = sorted(set.intersection(*(set(p) for p in preds.values())))
        if not ids:
            print(f"{run}: no answers yet")
            continue
        texts = {"single": {i: single[i]["pred"] for i in ids}, **{a: {i: preds[a][i]["pred"] for i in ids} for a in ARMS}}
        points = {name: [scorer(t[i], answers[i]) for i in ids] for name, t in texts.items()}
        for name in points:
            pooled[name] += points[name]
        out["runs"][run] = {
            "questions": len(ids),
            "scores": {name: round(100 * sum(v) / len(v), 2) for name, v in points.items()},
            **{f"{arm} vs single": compare(points[arm], points["single"]) for arm in ARMS},
            "marks vs big": compare(points["marks"], points["big"]),
            "moves": {name: move_counts([(t[i], answers[i]) for i in ids]) for name, t in texts.items()},
        }
    if pooled["single"]:
        out["pooled"] = {"questions": len(pooled["single"]),
                         "scores": {n: round(100 * sum(v) / len(v), 2) for n, v in pooled.items()},
                         **{f"{arm} vs single": compare(pooled[arm], pooled["single"]) for arm in ARMS},
                         "marks vs big": compare(pooled["marks"], pooled["big"])}
    wins = [r["scores"][MAIN_ARM] > r["scores"]["single"] for r in out["runs"].values()]
    out["go on"] = len(wins) == len(RUNS) and all(wins)

    print(f"{'':28}" + "".join(f"{r.replace('ST-2B-RFT-', ''):>12}" for r in out["runs"]) + f"{'Pooled':>12}")
    for name in ["single"] + ARMS:
        print(f"{name + ' (score)':28}" + "".join(f"{r['scores'][name]:>12.2f}" for r in out["runs"].values())
              + f"{out['pooled']['scores'][name]:>12.2f}")
    for key in [f"{a} vs single" for a in ARMS] + ["marks vs big"]:
        print(f"{key + ' +/-/p':28}" + "".join(
            f"{'%d/%d/%.3f' % (r[key]['better'], r[key]['worse'], r[key]['p']):>12}"
            for r in list(out["runs"].values()) + [out["pooled"]]))
    print("\nMoves (all test sets):")
    for name in ["single"] + ARMS:
        total = {}
        for r in out["runs"].values():
            for k, v in r["moves"][name].items():
                total[k] = total.get(k, 0) + v
        out.setdefault("moves pooled", {})[name] = total
        print(f"  {name:8}", total)
    print(f"\nMain arm ({MAIN_ARM}) beats the single answer on {sum(wins)} of {len(RUNS)} test sets: "
          + ("GO ON" if out["go on"] else "stop"))
    (RESULTS / f"report_{split}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("Saved", RESULTS / f"report_{split}.json")
