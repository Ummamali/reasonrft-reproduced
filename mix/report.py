"""Score the mixed vote against each model's own vote of 8. No model is needed (runs in the reproduction's venv).

  smoke  format only: readable InternVL replies (stops below 6 of 16), and one example
  pilot  200 questions, the comparisons fixed in settings.py

Voting and reading answers are those of assist/report.py (transcribe.report): a number equal to one of the options
counts as that option's letter. Each chosen reply is scored with the authors' function.
"""
import json
import sys
from collections import Counter

from improvement.report import sign_test
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions, core_rows
from reason_rft.scoring import author_scorer, percent
from transcribe.report import answer_key, options, raw_answer, vote

from .generate import benchmark, read_pass
from .settings import (ASSIST_PILOT, BASELINE_FILE, GO_ON, OTHER, OTHER_SAMPLES, REPLIES, RESULTS, RUN, ZERO_FILE,
                       in_split, passes_for)

SAMPLES = [f"s{k}" for k in range(8)]
BASE = "Reason-RFT single answer (reproduction)"
R1, I1 = "Reason-RFT one sampled answer (T=0.7)", "InternVL one sampled answer (T=0.7)"
R4, R8 = "Reason-RFT vote of 4", "Reason-RFT vote of 8"
I8 = "InternVL vote of 8"
MIX = "Mixed vote of 4 + 4"
MIX16 = "Mixed vote of 8 + 8"
CEIL = "Ceiling: one of the 16 answers is right"
METHODS = [BASE, R1, I1, R4, R8, I8, MIX, MIX16, CEIL]


def reason_rft_replies():
    out = {}
    for name in SAMPLES:
        found = {}
        for file in sorted(REPLIES.glob(f"{name}.part*.jsonl")):
            found.update(read_predictions(file))
        out[name] = found
    return out


def compare(points, qs, a, b):
    better = sum(points[q["i"]][a] > points[q["i"]][b] for q in qs)
    worse = sum(points[q["i"]][a] < points[q["i"]][b] for q in qs)
    return {"wins": better, "losses": worse, "p": round(sign_test(better, worse), 4)}


def smoke(qs):
    got = {n: read_pass(n) for n in passes_for("smoke")}
    records = [got[n][q["i"]] for n in got for q in qs if q["i"] in got[n]]
    readable = sum(raw_answer(r) is not None for r in records)
    print(json.dumps({"replies": len(records), "readable (answer tags, not cut off)": readable,
                      "cut off": sum(r.get("finish") == "length" for r in records)}, indent=1))
    if records:
        print("Example:", records[0]["pred"][:1500])
    if readable < 6:
        sys.exit(f"Only {readable} of {len(records)} replies can be read. Stopped: look at the example above.")


def report(split):
    qs = [q for q in core_questions(benchmark(), "RFT") if in_split(q["i"], split)]
    if split == "smoke":
        return smoke(qs)
    rows = core_rows(benchmark())
    mine = {n: read_pass(n) for n in OTHER_SAMPLES}
    missing = sum(q["i"] not in mine[n] for n in OTHER_SAMPLES for q in qs)
    if missing:
        sys.exit(f"{missing} InternVL replies missing: run the generate step first.")
    rft, baseline = reason_rft_replies(), read_predictions(BASELINE_FILE)
    zero = read_predictions(ZERO_FILE) if ZERO_FILE.exists() else {}
    scorer = author_scorer(benchmark())
    points, facts = {}, []
    for q in qs:
        i, gold = q["i"], q["answer"]
        opts = options(rows[i]["problem"])
        score = lambda r: scorer(r["pred"], gold)
        s = [rft[n][i] for n in SAMPLES]
        o = [mine[n][i] for n in OTHER_SAMPLES]
        mixed4 = [r for pair in zip(s[:4], o[:4]) for r in pair]
        mixed8 = [r for pair in zip(s, o) for r in pair]
        p = {BASE: score(baseline[i]), R1: score(s[0]), I1: score(o[0]), R4: score(vote(s[:4], opts)),
             R8: score(vote(s, opts)), I8: score(vote(o, opts)), MIX: score(vote(mixed4, opts)),
             MIX16: score(vote(mixed8, opts))}
        right = [score(r) for r in s + o]
        p[CEIL] = max(right)
        points[i] = p
        keys = [answer_key(r, opts) for r in s]
        c = Counter(k for k in keys if k is not None)
        if c and not p[R8]:
            top, n_top = c.most_common(1)[0]
            if n_top >= 4:
                ik = [answer_key(r, opts) for r in o]
                facts.append({"InternVL first reply right": right[8] > 0,
                              "InternVL first reply same wrong answer": ik[0] == top,
                              "InternVL vote right": p[I8] > 0,
                              "InternVL vote same wrong answer": answer_key(vote(o, opts), opts) == top,
                              "InternVL replies with the right answer (of 8)": sum(right[8:]),
                              "Reason-RFT-Zero same wrong answer": i in zero and answer_key(zero[i], opts) == top,
                              "Reason-RFT-Zero right": i in zero and score(zero[i]) > 0})
    groups = {"Overall": qs, "choice": [q for q in qs if q["group"] == "choice"],
              "non-choice": [q for q in qs if q["group"] != "choice"]}
    table = {m: {g: percent([points[q["i"]][m] for q in sub]) for g, sub in groups.items()} for m in METHODS}
    passed = table[MIX]["Overall"] > table[R8]["Overall"] and table[MIX]["Overall"] > table[I8]["Overall"]
    check = {}
    if ASSIST_PILOT.exists():
        earlier = json.loads(ASSIST_PILOT.read_text(encoding="utf-8"))["scores, all 200"]
        check = {"single answer": [table[BASE]["Overall"], earlier["Single answer (reproduction)"]["Overall"]],
                 "vote of 8": [table[R8]["Overall"], earlier["Majority vote (8 answers)"]["Overall"]]}
        check["same"] = all(abs(a - b) < 1e-6 for a, b in check.values())
    readable = {n: sum(raw_answer(mine[n][q["i"]]) is not None for q in qs) for n in OTHER_SAMPLES}
    strong = {k: sum(f[k] for f in facts) if not k.endswith("(of 8)") else round(sum(f[k] for f in facts) / max(1, len(facts)), 2)
              for k in (facts[0] if facts else {})}
    out = {
        "run": RUN, "second model": OTHER, "split": split, "questions": len(qs),
        "main comparison (decided before running)": {
            "scores": {m: table[m]["Overall"] for m in (MIX, R8, I8)},
            "mixed 4 + 4 against Reason-RFT vote of 8": compare(points, qs, MIX, R8),
            "mixed 4 + 4 against InternVL vote of 8": compare(points, qs, MIX, I8),
            "rule": GO_ON,
            "verdict": "go on: ask before running the other 600" if passed else "stop"},
        "scores": table,
        "also reported": {
            "mixed 8 + 8 against Reason-RFT vote of 8": compare(points, qs, MIX16, R8),
            "mixed 8 + 8 against InternVL vote of 8": compare(points, qs, MIX16, I8),
            "InternVL vote of 8 against Reason-RFT vote of 8": compare(points, qs, I8, R8)},
        f"Reason-RFT strong wrong majorities (vote wrong, >= 4 of 8 agree): {len(facts)} questions": strong,
        "InternVL readable replies per pass (of 200)": readable,
        "InternVL cut off (token limit), all passes": sum(mine[n][q["i"]].get("finish") == "length"
                                                          for n in OTHER_SAMPLES for q in qs),
        "check: single answer and vote equal the PRM pilot": check,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"report_{split}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    with open(RESULTS / f"report_{split}_questions.jsonl", "w", encoding="utf-8") as f:
        for q in qs:
            f.write(json.dumps({"i": q["i"], "id": q["id"], "group": q["group"], "answer": q["answer"],
                                **points[q["i"]]}, ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    print("Saved", RESULTS / f"report_{split}.json")
