"""Score the saved replies with the authors' function and compare the three arms. No model is needed here.

  smoke  checks the format (the notebook stops if fewer than 6 of 8 replies with facts can be read)
  g3k    the 214 questions: the main comparison (annotated facts against a plain answer, settings.py) and the rest
"""
import csv
import json
import re
import sys

from improvement.report import sign_test
from improvement.settings import find_run
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions
from reason_rft.scoring import author_scorer, percent

from .generate import facts_text, read_pass
from .settings import BASELINE_FILE, GO_ON, PASSES, RESULTS, RUN, STOP, in_split

ARMS = {"plain": "Plain answer (this session)", "gold": "Annotated facts (ceiling, not a method)",
        "pred": "Parser facts (Inter-GPS)", "baseline": "Single answer (reproduction)"}


def readable(record):
    return record.get("finish") == "stop" and bool(re.search(r"<answer>.*?</answer>", record["pred"], re.S))


def compare(points, questions, a, b):
    better = sum(points[q["i"]][a] > points[q["i"]][b] for q in questions)
    worse = sum(points[q["i"]][a] < points[q["i"]][b] for q in questions)
    return {"wins": better, "losses": worse, "p": round(sign_test(better, worse), 4)}


def summary(points, questions):
    groups = {"Overall": questions,
              "choice": [q for q in questions if q["group"] == "choice"],
              "non-choice": [q for q in questions if q["group"] != "choice"]}
    return {ARMS[a]: {g: percent([points[q["i"]][a] for q in qs]) for g, qs in groups.items() if qs} for a in ARMS}


def report(split):
    _, benchmark = find_run(RUN)
    questions = [q for q in core_questions(benchmark, "RFT") if in_split(q["i"], split)]
    replies = {name: read_pass(name) for name in PASSES}
    missing = {n: sum(q["i"] not in found for q in questions) for n, found in replies.items()}
    if any(missing.values()):
        sys.exit(f"Replies missing per pass: {missing}. Run the generate step again.")
    check = {n: {"n": len(questions), "readable answer": sum(readable(found[q["i"]]) for q in questions),
                 "cut off": sum(found[q["i"]].get("finish") == "length" for q in questions)}
             for n, found in replies.items()}
    check["facts"] = {s: {"mean chars": round(sum(len(facts_text(q["i"], s)) for q in questions) / len(questions))}
                      for s in ("annotated", "parser")}
    print(json.dumps(check, indent=1))

    if split == "smoke":
        n = len(questions)
        q = questions[0]
        print("\nExample facts (annotated):\n" + facts_text(q["i"], "annotated"))
        print("\nExample reply with them:\n" + replies["gold"][q["i"]]["pred"][:1200])
        worst = min(check["gold"]["readable answer"], check["pred"]["readable answer"])
        if worst < 0.75 * n:
            sys.exit(f"Format check failed: only {worst}/{n} replies with facts can be read. Look at the example.")
        print(f"\nFormat check passed ({worst}/{n} or more readable). The scores of 8 questions mean nothing.")
        return

    scorer = author_scorer(benchmark)
    baseline = read_predictions(BASELINE_FILE)
    points = {}
    for q in questions:
        p = {a: scorer(replies[a][q["i"]]["pred"], q["answer"]) for a in PASSES}
        p["baseline"] = scorer(baseline[q["i"]]["pred"], q["answer"])
        points[q["i"]] = p

    s = summary(points, questions)
    gain = s[ARMS["gold"]]["Overall"] - s[ARMS["plain"]]["Overall"]
    verdict = ("go on: run a diagram parser (PGDPNet) on all 800" if gain >= GO_ON else
               "stop: Reason-RFT 2B cannot use structure facts well enough" if gain < STOP else
               "in between: decide with the user")
    main = {"annotated facts minus plain answer (points)": round(gain, 2),
            "sign test": compare(points, questions, "gold", "plain"),
            "verdict (rule fixed in advance)": verdict}
    out = {
        "run": RUN, "split": split, "questions": len(questions),
        "main comparison (decided before running)": main,
        "scores": s,
        "parser facts against plain answer": compare(points, questions, "pred", "plain"),
        "annotated against parser facts": compare(points, questions, "gold", "pred"),
        "reproduction against this session's plain answer": compare(points, questions, "baseline", "plain"),
        "checks": check,
    }
    name = f"report_{split}"
    (RESULTS / f"{name}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    with open(RESULTS / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["arm", "Overall", "choice", "non-choice"])
        for arm, v in s.items():
            w.writerow([arm] + [v.get(g) for g in ["Overall", "choice", "non-choice"]])
    with open(RESULTS / f"{name}_questions.jsonl", "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps({"i": q["i"], "id": q["id"], "group": q["group"], "answer": q["answer"],
                                **points[q["i"]]}) + "\n")
    print(json.dumps({k: out[k] for k in list(out)[3:7]}, indent=1))
    print("\nSaved", RESULTS / f"{name}.json")
