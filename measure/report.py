"""Score the measured vote against the vote of 8 and the single answer, and check each part. No model is needed.

  smoke  format only: how many readings are readable JSON (stops below 6 of 8), and one example
  pilot  200 questions: the choose half picks one of settings.METHODS, the score half scores it once (settings.py)

Voting and reading answers are those of assist/report.py (transcribe.report), so "Majority vote (8 answers)" is the
same as in the PRM pilot; this is checked against assist's report_pilot.json.
"""
import json
import math
import re
import sys
from collections import Counter

from improvement.report import sign_test
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions, core_rows
from reason_rft.scoring import author_scorer, percent
from transcribe.report import answer_key, options, vote

from .geometry import from_logic_forms, mismatch, number, same_label, target
from .read import benchmark, read_readings
from .settings import (ASSIST_PILOT, BASELINE_FILE, FACTS, GO_ON, METHODS, NEAR, REPLIES, RESULTS, RUN, SAMPLES,
                       TOLERANCES, in_split)

BASELINE = "Single answer (reproduction)"
VOTE = "Majority vote (8 answers)"
CEILING = "Ceiling: one of the 8 answers is right"
NEAREST = "Measured nearest"
MEDIUM = TOLERANCES["medium"]


def read_replies():
    out = {}
    for name in SAMPLES:
        found = {}
        for file in sorted(REPLIES.glob(f"{name}.part*.jsonl")):
            found.update(read_predictions(file))
        out[name] = found
    return out


def option_values(problem):
    """{letter: value} of the choices, with \\sqrt and \\frac read; None where it is not a plain value."""
    part = problem.split("Choices:", 1)[1] if "Choices:" in problem else ""
    bits = re.split(r"\(([A-D])\)", part)
    return {bits[k]: number(bits[k + 1].strip().rstrip(",;")) for k in range(1, len(bits) - 1, 2)}


def value_of(key, values):
    if key is None:
        return None
    if key in values:
        return values[key]
    return number(key)


def measured_vote(samples, keys, opts, mm):
    """Vote among the replies whose answer the drawing does not contradict; the plain vote if none is left."""
    keep = [r for r, k in zip(samples, keys) if k is not None and (mm.get(k) is None or mm[k] <= 1)]
    return vote(keep, opts) if keep else vote(samples, opts)


def measured_nearest(samples, keys, opts, mm):
    counts = Counter(k for k in keys if k is not None)
    rated = [(m, -counts[k], k) for k, m in mm.items() if m is not None]
    if not rated:
        return vote(samples, opts)
    best = min(rated)[2]
    return next(r for r, k in zip(samples, keys) if k == best)


def question_points(q, problem, samples, baseline, reading, score):
    """{method: 0/1} and the facts needed for the checks, for one question and one reading."""
    opts, values = options(problem), option_values(problem)
    keys = [answer_key(r, opts) for r in samples]
    goal = target(problem)
    gold_value = value_of(q["answer"], values)
    mms = {}
    for name, tol in TOLERANCES.items():
        mms[name] = {k: mismatch(reading, goal, value_of(k, values), tol) for k in set(keys) if k is not None}
    right = [score(r) for r in samples]
    vote_record = vote(samples, opts)
    p = {BASELINE: score(baseline), VOTE: score(vote_record), CEILING: max(right)}
    for name in TOLERANCES:
        p[f"Measured vote ({name})"] = score(measured_vote(samples, keys, opts, mms[name]))
    p[NEAREST] = score(measured_nearest(samples, keys, opts, mms["medium"]))
    vote_key = answer_key(vote_record, opts)
    facts = {"goal": goal[0] if goal else None,
             "measurable": any(m is not None for m in mms["medium"].values()),
             "gold mismatch": mismatch(reading, goal, gold_value, MEDIUM),
             "vote mismatch": mms["medium"].get(vote_key), "vote right": p[VOTE]}
    return p, facts


def compare(points, qs, a, b):
    better = sum(points[q["i"]][a] > points[q["i"]][b] for q in qs)
    worse = sum(points[q["i"]][a] < points[q["i"]][b] for q in qs)
    return {"wins": better, "losses": worse, "p": round(sign_test(better, worse), 4)}


def scores(points, qs, methods):
    return {m: percent([points[q["i"]][m] for q in qs]) for m in methods}


def validity(facts, qs):
    f = [facts[q["i"]] for q in qs]
    measurable = [x for x in f if x["measurable"]]
    gold = [x["gold mismatch"] for x in f if x["gold mismatch"] is not None]
    wrong_vote = [x["vote mismatch"] for x in f if not x["vote right"] and x["vote mismatch"] is not None]
    right_vote = [x["vote mismatch"] for x in f if x["vote right"] and x["vote mismatch"] is not None]
    return {"questions": len(qs),
            "target found in the question": sum(x["goal"] is not None for x in f),
            "target kinds": dict(Counter(x["goal"] for x in f if x["goal"])),
            "measurable (some answer can be checked)": len(measurable),
            "correct answer checked / passes (medium)": f"{len(gold)} / {sum(m <= 1 for m in gold)}",
            "wrong vote answer checked / contradicted (medium)": f"{len(wrong_vote)} / {sum(m > 1 for m in wrong_vote)}",
            "right vote answer checked / contradicted (medium)": f"{len(right_vote)} / {sum(m > 1 for m in right_vote)}"}


def reading_quality(readings, qs, facts_file):
    """Readable share; and against the Inter-GPS hand annotation where there is one."""
    items, annotated = facts_file["items"], facts_file["annotated"]
    got = [readings.get(q["i"], {}).get("reading") for q in qs]
    out = {"readable": f"{sum(r is not None for r in got)} / {len(qs)}",
           "cut off (token limit)": sum(readings.get(q["i"], {}).get("finish") == "length" for q in qs),
           "mean points per diagram": round(sum(len(r["points"]) for r in got if r) / max(1, sum(r is not None for r in got)), 1),
           "mean labels per diagram": round(sum(len(r["labels"]) for r in got if r) / max(1, sum(r is not None for r in got)), 1)}
    seen, dists, found, total, lab_hit, lab_total = set(), [], 0, 0, 0, 0
    for q in qs:
        key = str(q["i"])
        if key not in items or str(items[key]) in seen:
            continue
        seen.add(str(items[key]))  # one diagram once
        r = readings.get(q["i"], {})
        reading = r.get("reading")
        gold = from_logic_forms(annotated[str(items[key])])
        w, h = r.get("size") or (1, 1)
        diag = math.hypot(w, h)
        for name, (x, y) in gold["points"].items():
            total += 1
            if reading and name in reading["points"]:
                found += 1
                gx, gy = reading["points"][name]
                dists.append(math.hypot(gx - x, gy - y) / diag)
        for lab in gold["labels"]:
            lab_total += 1
            lab_hit += bool(reading) and any(same_label(lab, mine) for mine in reading["labels"])
    dists.sort()
    out["diagrams with Inter-GPS hand annotation"] = len(seen)
    out["annotated points the reader names"] = f"{found} / {total}"
    out[f"of those, within {NEAR:.0%} of the image diagonal"] = (
        f"{sum(d <= NEAR for d in dists)} / {len(dists)}" if dists else None)
    out["median distance (share of diagonal)"] = round(dists[len(dists) // 2], 3) if dists else None
    out["annotated labels the reader also gives (same value, same angle or segment)"] = f"{lab_hit} / {lab_total}"
    return out


def smoke(readings, qs):
    ok = sum(readings.get(q["i"], {}).get("reading") is not None for q in qs)
    print(json.dumps({"readable": f"{ok} / {len(qs)}"}, indent=1))
    first = next((readings[q["i"]] for q in qs if q["i"] in readings), None)
    if first:
        print("Example (question", first["i"], "):", first["text"][:1500])
        print("Parsed and mapped to the original pixels:", json.dumps(first["reading"])[:800])
    if ok < 6:
        sys.exit(f"Only {ok} of {len(qs)} readings can be read. Stopped: look at the example above.")


def report(split):
    readings = read_readings()
    qs_all = core_questions(benchmark(), "RFT")
    rows = core_rows(benchmark())
    qs = [q for q in qs_all if in_split(q["i"], split)]
    if split == "smoke":
        return smoke(readings, qs)
    missing = [q["i"] for q in qs if q["i"] not in readings]
    if missing:
        sys.exit(f"{len(missing)} diagrams not read yet: run the read step first.")
    replies, baseline = read_replies(), read_predictions(BASELINE_FILE)
    scorer = author_scorer(benchmark())
    cache = {}

    def score(record):
        k = record["pred"]
        if k not in cache:
            cache[k] = scorer(record["pred"], gold_now[0])
        return cache[k]

    facts_file = json.loads(FACTS.read_text(encoding="utf-8"))
    arms = {"reader": {q["i"]: readings[q["i"]]["reading"] for q in qs}}
    for name, source in (("Inter-GPS hand annotation", "annotated"), ("Inter-GPS parser", "parser")):
        arms[name] = {q["i"]: from_logic_forms(facts_file[source][str(facts_file["items"][str(q["i"])])])
                      for q in qs if str(q["i"]) in facts_file["items"]}
    methods = [BASELINE, VOTE, *METHODS, CEILING]
    points, facts = {}, {}
    for arm, arm_readings in arms.items():
        points[arm], facts[arm] = {}, {}
        for q in qs:
            if q["i"] not in arm_readings:
                continue
            cache.clear()
            gold_now = [q["answer"]]
            samples = [replies[n][q["i"]] for n in SAMPLES]
            points[arm][q["i"]], facts[arm][q["i"]] = question_points(
                q, rows[q["i"]]["problem"], samples, baseline[q["i"]], arm_readings[q["i"]], score)

    P = points["reader"]
    choose = [q for q in qs if in_split(q["i"], "choose")]
    half = [q for q in qs if in_split(q["i"], "score")]
    on_choose = scores(P, choose, METHODS)
    chosen = max(METHODS, key=lambda m: (on_choose[m], -METHODS.index(m)))
    on_score = scores(P, half, [chosen, VOTE, BASELINE])
    all200 = scores(P, qs, methods)
    passed = (on_score[chosen] > on_score[VOTE] and on_score[chosen] > on_score[BASELINE]
              and all200[chosen] > all200[VOTE])
    check = {}
    if ASSIST_PILOT.exists():
        earlier = json.loads(ASSIST_PILOT.read_text(encoding="utf-8"))["scores, all 200"]
        check = {m: {"here": all200[m], "PRM pilot": earlier[m]["Overall"]} for m in (BASELINE, VOTE)}
        check["same"] = all(abs(v["here"] - v["PRM pilot"]) < 1e-6 for v in check.values())

    out = {
        "run": RUN, "split": split, "questions": len(qs),
        "main comparison (decided before running)": {
            "chosen on the choose half": chosen,
            "score half (100)": on_score,
            "against the vote of 8, score half": compare(P, half, chosen, VOTE),
            "against the single answer, score half": compare(P, half, chosen, BASELINE),
            "against the vote of 8, all 200": compare(P, qs, chosen, VOTE),
            "rule": GO_ON,
            "verdict": "go on: ask before running the other 600" if passed else "stop",
        },
        "scores, all 200 (reader)": all200,
        "choose half (100)": on_choose,
        "check: single answer and vote equal the PRM pilot": check,
        "reading": reading_quality(readings, qs, facts_file),
        "validity (reader)": validity(facts["reader"], qs),
    }
    for arm in ("Inter-GPS hand annotation", "Inter-GPS parser"):
        sub = [q for q in qs if q["i"] in points[arm]]
        out[f"{arm}, {len(sub)} pilot questions"] = {
            "scores": scores(points[arm], sub, methods),
            "reader on the same questions": scores(P, sub, [chosen, VOTE]),
            f"{chosen} against the vote of 8": compare(points[arm], sub, chosen, VOTE),
            "validity": validity(facts[arm], sub)}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"report_{split}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    with open(RESULTS / f"report_{split}_questions.jsonl", "w", encoding="utf-8") as f:
        for q in qs:
            f.write(json.dumps({"i": q["i"], "id": q["id"], "group": q["group"], "answer": q["answer"],
                                **P[q["i"]], **{k: v for k, v in facts["reader"][q["i"]].items()}},
                               ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    print("Saved", RESULTS / f"report_{split}.json")
