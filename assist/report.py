"""Score the saved replies with the authors' function and compare. No model is needed here.

  smoke  checks the format: readable replies, readable PRM scores (the notebook stops if they fail)
  pilot  200 questions. The choose half (100) picks how the PRM scores are used (settings.PRM_CANDIDATES, saved in
         choice.json); the score half (100) scores that choice once against the vote of 8 and the single answer.
         Theorem cards against the plain answer on all 200. All decided in advance (settings.py).

Voting and reading answers are the same as in transcribe/report.py: a number equal to an option counts as its letter.
"""
import csv
import json
import math
import sys
from collections import defaultdict

from improvement.report import sign_test
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions
from reason_rft.scoring import author_scorer, percent
from transcribe.report import answer_key, is_angle, options, vote

from .cards import chosen
from .generate import benchmark, read_pass, rows
from .prm import finite, read_scores, steps_of
from .settings import (BASELINE_FILE, CARDS_GO_ON, OTHER_RUN_METHOD, PRM_CANDIDATES, RESULTS, RUN, SAMPLES,
                       in_split, passes_for)

BASELINE = "Single answer (reproduction)"
PLAIN = "Plain answer (this session, T=0.1)"
CARDS = "Theorem cards (T=0.1)"
FIRST = "One sampled answer (T=0.7)"
VOTE = "Majority vote (8 answers)"
CEILING = "Ceiling: one of the 8 answers is right"
AGGREGATE = {
    "PRM pick (lowest step score)": min,
    "PRM pick (mean step score)": lambda p: sum(p) / len(p),
    "PRM pick (last step score)": lambda p: p[-1],
    "PRM pick (product of step scores)": lambda p: sum(math.log(max(x, 1e-9)) for x in p),
}
WEIGHTED = "PRM-weighted vote (lowest step score)"
assert set(PRM_CANDIDATES) == set(AGGREGATE) | {WEIGHTED}
METHODS = [BASELINE, PLAIN, CARDS, FIRST, VOTE, *PRM_CANDIDATES, CEILING]
CHOICE = RESULTS / "choice.json"


def prm_pick(records, scores, how):
    """The reply the PRM rates best (ties go to the earlier sample); the first reply if none was scored."""
    rated = [(how(s), -k) for k, s in enumerate(scores) if s]
    if not rated:
        return records[0]
    return records[-max(rated)[1]]


def prm_vote(records, scores, opts):
    weight = defaultdict(float)
    keys = [answer_key(r, opts) for r in records]
    for k, s in zip(keys, scores):
        if k is not None and s:
            weight[k] += min(s)
    if not weight:
        return vote(records, opts)
    best = max(weight.values())
    winner = next(k for k in keys if k is not None and weight[k] == best)
    return next(r for r, k in zip(records, keys) if k == winner)


def method_points(q, replies, scores, baseline, scorer):
    i = q["i"]
    opts = options(rows()[i]["problem"])
    score = lambda record: scorer(record["pred"], q["answer"])
    samples = [replies[n][i] for n in SAMPLES]
    rated = [scores.get((i, n)) for n in SAMPLES]
    cards = replies["cards"].get(i, replies["plain"][i])  # no card fits: the plain answer
    p = {BASELINE: score(baseline[i]), PLAIN: score(replies["plain"][i]), CARDS: score(cards),
         FIRST: score(samples[0]), VOTE: score(vote(samples, opts)), CEILING: max(score(r) for r in samples)}
    for name, how in AGGREGATE.items():
        p[name] = score(prm_pick(samples, rated, how))
    p[WEIGHTED] = score(prm_vote(samples, rated, opts))
    return p


def compare(points, questions, a, b):
    better = sum(points[q["i"]][a] > points[q["i"]][b] for q in questions)
    worse = sum(points[q["i"]][a] < points[q["i"]][b] for q in questions)
    return {"wins": better, "losses": worse, "p": round(sign_test(better, worse), 4)}


def overall(points, questions, method):
    return percent([points[q["i"]][method] for q in questions])


def summary(points, questions):
    groups = {"Overall": questions,
              "choice": [q for q in questions if q["group"] == "choice"],
              "non-choice": [q for q in questions if q["group"] != "choice"],
              "questions with a card": [q for q in questions if chosen(rows()[q["i"]]["problem"])],
              "angle questions": [q for q in questions if is_angle(rows()[q["i"]]["problem"])]}
    return {m: {g: percent([points[q["i"]][m] for q in qs]) for g, qs in groups.items() if qs} for m in METHODS}


def prm_separation(points, questions, replies, scores, scorer):
    """Within questions with both right and wrong sampled answers: how often a right answer gets a higher lowest-step
    score than a wrong one (0.5 = no better than chance)."""
    pairs = wins = 0
    for q in questions:
        rated = [(min(s), scorer(replies[n][q["i"]]["pred"], q["answer"])) for n in SAMPLES
                 if (s := scores.get((q["i"], n)))]
        right = [s for s, ok in rated if ok > 0]
        wrong = [s for s, ok in rated if ok == 0]
        for a in right:
            for b in wrong:
                pairs += 1
                wins += 1.0 if a > b else 0.5 if a == b else 0.0
    return {"pairs": pairs, "AUC (lowest step score)": round(wins / pairs, 3) if pairs else None}


def smoke(questions, replies, scores):
    n = len(questions)
    check = {}
    for name in passes_for("smoke"):
        found = replies[name]
        asked = [q for q in questions if q["i"] in found]
        check[name] = {"asked": len(asked), "readable": sum(steps_of(found[q["i"]]) is not None for q in asked)}
    scored = [(k, v) for k, v in scores.items() if k[0] in {q["i"] for q in questions}]
    check["prm"] = {"scored replies": len(scored), "all numbers": sum(finite(v) for _, v in scored),
                    "mean steps": round(sum(len(v) for _, v in scored) / max(1, len(scored)), 1)}
    print(json.dumps(check, indent=1))
    asked = [q for q in questions if q["i"] in replies.get("cards", {})]
    if asked:
        q = asked[0]
        print("\nExample cards:\n" + chosen(rows()[q["i"]]["problem"]).__repr__())
        print("Reply with them:\n" + replies["cards"][q["i"]]["pred"][:800])
    if scored:
        (i, name), plus = scored[0]
        print(f"\nExample PRM scores (question {i}, {name}):")
        for step, p in zip(steps_of(replies[name][i]), plus):
            print(f"  {p:.3f}  {step[:110]}")
    problems = []
    cards = check.get("cards", {"asked": 0, "readable": 0})
    unread = cards["asked"] - cards["readable"]
    if unread > max(1, 0.25 * cards["asked"]):  # only about 3 of the 8 get a card: one cut-off is allowed
        problems.append("replies with cards cannot be read")
    if not scored or check["prm"]["all numbers"] < len(scored):
        problems.append("PRM scores missing or not numbers (try PRM_DTYPE = 'float32' in Settings)")
    if problems:
        sys.exit("Format check failed: " + "; ".join(problems))
    print(f"\nFormat check passed. The scores of {n} questions mean nothing.")


def report(split):
    questions = [q for q in core_questions(benchmark(), "RFT") if in_split(q["i"], split)]
    replies = {name: read_pass(name) for name in passes_for(split)}
    scores = read_scores()
    if split == "smoke":
        return smoke(questions, replies, scores)
    if split in ("test", "all"):
        return test_report(questions, replies, scores, split)

    missing = {n: sum(q["i"] not in found for q in questions) for n, found in replies.items() if n != "cards"}
    missing["cards"] = sum(q["i"] not in replies["cards"] for q in questions if chosen(rows()[q["i"]]["problem"]))
    if any(missing.values()):
        sys.exit(f"Replies missing per pass: {missing}. Run the generate step again.")
    unscored = sum(1 for q in questions for n in SAMPLES
                   if steps_of(replies[n][q["i"]]) and (q["i"], n) not in scores)
    if unscored:
        sys.exit(f"{unscored} readable replies have no PRM score. Run the score step again.")

    scorer = author_scorer(benchmark())
    baseline = read_predictions(BASELINE_FILE)
    points = {q["i"]: method_points(q, replies, scores, baseline, scorer) for q in questions}
    choose = [q for q in questions if in_split(q["i"], "choose")]
    score_half = [q for q in questions if in_split(q["i"], "score")]

    # PRM: pick on the choose half, score once on the score half
    on_choose = {m: overall(points, choose, m) for m in PRM_CANDIDATES}
    pick = max(PRM_CANDIDATES, key=lambda m: (on_choose[m], -PRM_CANDIDATES.index(m)))
    CHOICE.write_text(json.dumps({"chosen": pick, "choose half": on_choose}, indent=1), encoding="utf-8")
    prm_score, vote_score, base_score = (overall(points, score_half, m) for m in (pick, VOTE, BASELINE))
    prm_main = {
        "chosen on the choose half": pick,
        "score half (100)": {pick: prm_score, VOTE: vote_score, BASELINE: base_score},
        "against the vote of 8": compare(points, score_half, pick, VOTE),
        "against the single answer": compare(points, score_half, pick, BASELINE),
        "verdict (rule fixed in advance)": ("go on: ask before running the other 600"
                                            if prm_score > vote_score and prm_score > base_score
                                            else "stop: the PRM pick does not beat both"),
    }
    # Theorem cards: all 200, against the plain answer of this session
    gain = overall(points, questions, CARDS) - overall(points, questions, PLAIN)
    with_card = [q for q in questions if chosen(rows()[q["i"]]["problem"])]
    cards_main = {
        "cards minus plain answer, all 200 (points)": round(gain, 2),
        "sign test, all 200": compare(points, questions, CARDS, PLAIN),
        f"questions with a card ({len(with_card)})": {CARDS: overall(points, with_card, CARDS),
                                                       PLAIN: overall(points, with_card, PLAIN)},
        "verdict (rule fixed in advance)": (f"go on: ask before running the other 600" if gain >= CARDS_GO_ON
                                            else f"stop: gain under {CARDS_GO_ON} points"),
    }
    out = {
        "run": RUN, "split": split, "questions": len(questions),
        "PRM, main comparison (decided before running)": prm_main,
        "Theorem cards, main comparison (decided before running)": cards_main,
        "scores, all 200": summary(points, questions),
        "also reported, all 200": {
            f"{pick} against the vote of 8": compare(points, questions, pick, VOTE),
            f"{pick} against the single answer": compare(points, questions, pick, BASELINE),
            "vote of 8 against the single answer": compare(points, questions, VOTE, BASELINE),
            "reproduction against this session's plain answer": compare(points, questions, BASELINE, PLAIN),
            "PRM separation": prm_separation(points, questions, replies, scores, scorer),
        },
        "choose half (100)": {m: overall(points, choose, m) for m in METHODS},
        "score half (100)": {m: overall(points, score_half, m) for m in METHODS},
    }
    name = f"report_{split}"
    (RESULTS / f"{name}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    with open(RESULTS / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        groups = ["Overall", "choice", "non-choice", "questions with a card", "angle questions"]
        w.writerow(["method"] + groups)
        for m, v in out["scores, all 200"].items():
            w.writerow([m] + [v.get(g) for g in groups])
    with open(RESULTS / f"{name}_questions.jsonl", "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps({"i": q["i"], "id": q["id"], "group": q["group"], "answer": q["answer"],
                                "cards": chosen(rows()[q["i"]]["problem"]), **points[q["i"]]}) + "\n")
    print(json.dumps({k: out[k] for k in list(out)[3:]}, indent=1, ensure_ascii=False))
    print("\nSaved", RESULTS / f"{name}.json")


def test_report(questions, replies, scores, split="test"):
    """The 600 test questions: the PRM method chosen on the pilot against the vote of 8 (settings.py)."""
    missing = {n: sum(q["i"] not in found for q in questions) for n, found in replies.items()}
    if any(missing.values()):
        sys.exit(f"Replies missing per pass: {missing}. Run the generate step again.")
    unscored = sum(1 for q in questions for n in SAMPLES
                   if steps_of(replies[n][q["i"]]) and (q["i"], n) not in scores)
    if unscored:
        sys.exit(f"{unscored} readable replies have no PRM score. Run the score step again.")
    if split == "all":  # another run: the method frozen from the SP-2B-RFT-DS pilot (settings.py)
        pick = OTHER_RUN_METHOD
    elif not CHOICE.exists():
        sys.exit("choice.json (from the pilot report) is missing: attach the pilot output or run the pilot report.")
    else:
        pick = json.loads(CHOICE.read_text(encoding="utf-8"))["chosen"]
    scorer = author_scorer(benchmark())
    baseline = read_predictions(BASELINE_FILE)
    points = {}
    for q in questions:
        i = q["i"]
        opts = options(rows()[i]["problem"])
        score = lambda record: scorer(record["pred"], q["answer"])
        samples = [replies[n][i] for n in SAMPLES]
        rated = [scores.get((i, n)) for n in SAMPLES]
        p = {BASELINE: score(baseline[i]), FIRST: score(samples[0]), VOTE: score(vote(samples, opts)),
             CEILING: max(score(r) for r in samples)}
        for name, how in AGGREGATE.items():
            p[name] = score(prm_pick(samples, rated, how))
        p[WEIGHTED] = score(prm_vote(samples, rated, opts))
        points[i] = p
    methods = [BASELINE, FIRST, VOTE, *PRM_CANDIDATES, CEILING]
    groups = {"Overall": questions,
              "choice": [q for q in questions if q["group"] == "choice"],
              "non-choice": [q for q in questions if q["group"] != "choice"]}
    scores_out = {m: {g: percent([points[q["i"]][m] for q in qs]) for g, qs in groups.items() if qs} for m in methods}
    main = compare(points, questions, pick, VOTE)
    better = overall(points, questions, pick) > overall(points, questions, VOTE)
    out = {
        "run": RUN, "split": split, "questions": len(questions), "PRM method (chosen on the pilot)": pick,
        "main comparison (decided before running)": {
            pick: overall(points, questions, pick), VOTE: overall(points, questions, VOTE),
            "sign test": main,
            "verdict": "confirmed" if better and main["p"] < 0.05 else "not confirmed"},
        "against the single answer": compare(points, questions, pick, BASELINE),
        "vote of 8 against the single answer": compare(points, questions, VOTE, BASELINE),
        "scores": scores_out,
        "PRM separation": prm_separation(points, questions, replies, scores, scorer),
    }
    file_name = "report_test" if split == "test" else f"report_{RUN}_{split}"
    (RESULTS / f"{file_name}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    with open(RESULTS / f"{file_name}_questions.jsonl", "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps({"i": q["i"], "id": q["id"], "group": q["group"], "answer": q["answer"],
                                **points[q["i"]]}) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    print("\nSaved", RESULTS / f"{file_name}.json")
