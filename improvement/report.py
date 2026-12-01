"""Combine the passes, score each combination with the authors' function, and compare.

No model is needed here. Everything is computed from the saved answers.
"""
import csv
import json
import re
import sys
from collections import Counter
from math import comb

from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions
from reason_rft.scoring import author_scorer, percent

from .settings import PASSES, RESULTS, SAME_IMAGE_HIGH, SAME_IMAGE_LOW, VIEWS, find_run, in_split


# ---------------------------------------------------------------- combining answers
def final_answer(record):
    """The answer in a reply, or None if the model looped or never finished."""
    found = re.search(r"<answer>(.*?)</answer>", record["pred"], re.S)
    if record["finish"] != "stop" or not found:
        return None
    text = found.group(1).strip()
    return str(int(text)) if re.fullmatch(r"\d+", text) else text.lower()


def only(records):
    return records[0]


def first_finished(records):
    """The first reply that has an answer."""
    for record in records:
        if final_answer(record) is not None:
            return record
    return records[0]


def vote(records):
    """The most common answer. Ties go to the earlier reply, so the original image wins them."""
    answers = [final_answer(r) for r in records]
    counts = Counter(a for a in answers if a is not None)
    if not counts:
        return records[0]
    most = max(counts.values())
    for record, answer in zip(records, answers):
        if answer is not None and counts[answer] == most:
            return record


BASELINE = "Single answer (baseline)"
OURS = "5 views, vote (ours)"
COMBINATIONS = {  # name: (passes, how to combine them)
    BASELINE: (["original"], only),
    "Loop rejection only": (VIEWS, first_finished),
    "Same image 5 times, T=0.1, vote": (SAME_IMAGE_LOW, vote),
    "Same image 5 times, T=0.7, vote": (SAME_IMAGE_HIGH, vote),
    OURS: (VIEWS, vote),
}


# ---------------------------------------------------------------- scoring
def sign_test(better, worse):
    """Chance of a difference at least this uneven if both methods were equally good (two-sided)."""
    n, k = better + worse, min(better, worse)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, j) for j in range(k + 1)) / 2 ** n)


def scores(points, questions, benchmark):
    """Overall, and DS-D / DS-M for VC-DS, as in the reproduction."""
    out = {"Overall": percent([points[q["i"]] for q in questions])}
    if benchmark == "VC-DS":
        out["DS-D"] = percent([points[q["i"]] for q in questions if q["group"] != "add-sub"])
        out["DS-M"] = percent([points[q["i"]] for q in questions if q["group"] == "add-sub"])
    return out


def report(run_id, split):
    job, benchmark = find_run(run_id)
    preds = {name: read_predictions(RESULTS / run_id / f"{name}.jsonl") for name in PASSES}
    questions = [q for q in core_questions(benchmark, job["method"]) if in_split(q["i"], split)]
    missing = {name: sum(q["i"] not in p for q in questions) for name, p in preds.items()}
    missing = {name: n for name, n in missing.items() if n}
    if missing:
        sys.exit(f"Not finished, answers missing: {missing}. Run the generate step again.")

    scorer, known = author_scorer(benchmark), {}

    def point(question, record):
        key = (question["i"], record["pred"])
        if key not in known:
            known[key] = scorer(record["pred"], question["answer"])
        return known[key]

    def points_of(passes, combine):
        return {q["i"]: point(q, combine([preds[name][q["i"]] for name in passes])) for q in questions}

    results = {name: points_of(passes, combine) for name, (passes, combine) in COMBINATIONS.items()}
    singles = {name: points_of([name], only) for name in VIEWS}

    print(f"\n{run_id}, {split} questions: {len(questions)}")
    rows = []
    for name, points in results.items():
        better = sum(points[i] > results[BASELINE][i] for i in points)
        worse = sum(points[i] < results[BASELINE][i] for i in points)
        row = {"method": name, **scores(points, questions, benchmark),
               "fixed": better, "broken": worse, "p": round(sign_test(better, worse), 4)}
        rows.append(row)
        print("  " + " | ".join([f"{name:34}"] + [f"{k} {v}" for k, v in row.items() if k != "method"]))

    print("  Ours against the other votes (the fair comparison):")
    against = {}
    for name in ("Same image 5 times, T=0.1, vote", "Same image 5 times, T=0.7, vote"):
        better = sum(results[OURS][i] > results[name][i] for i in results[OURS])
        worse = sum(results[OURS][i] < results[name][i] for i in results[OURS])
        against[name] = {"ours better": better, "ours worse": worse, "p": round(sign_test(better, worse), 4)}
        print(f"    {name}: ours better {better}, worse {worse}, p {against[name]['p']}")

    print("  Each view alone:")
    alone = {}
    for name in VIEWS:
        unfinished = sum(final_answer(preds[name][q["i"]]) is None for q in questions)
        alone[name] = {**scores(singles[name], questions, benchmark), "no answer": unfinished}
        print(f"    {name:10} {alone[name]}")
    best = {q["i"]: max(singles[name][q["i"]] for name in VIEWS) for q in questions}
    print("  Upper limit (at least one view is right):", scores(best, questions, benchmark))

    folder = RESULTS / run_id
    data = {"run": run_id, "split": split, "questions": len(questions), "methods": rows, "ours against": against,
            "views alone": alone, "upper limit": scores(best, questions, benchmark)}
    (folder / f"report_{split}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    with (folder / f"report_{split}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"  Saved report_{split}.json and report_{split}.csv in {folder}")
