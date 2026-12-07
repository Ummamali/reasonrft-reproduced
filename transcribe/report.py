"""Combine the saved replies, score them with the authors' function, and compare.

No model is needed here: it reads the saved replies.
  smoke  checks the format (the notebook stops if the transcriptions or the answers cannot be read)
  pilot  200 questions in two halves. The choose half (100) picks the final method from settings.CANDIDATES
         (saved in choice.json). The score half (100) scores it once against the single answer and the plain vote
         of 5: that is the main comparison. All 200 are also reported, not decided in advance.

A vote groups replies by their answer: a number that equals one of the options counts as that option's letter.
The vote returns one of the replies with the winning answer (preferring one that wrote it in that form), and that
reply is scored with the authors' function, like any single reply.
"""
import csv
import json
import re
import sys
from collections import defaultdict

from improvement.report import sign_test
from improvement.settings import find_run
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions, core_rows
from reason_rft.scoring import author_scorer, percent

from .generate import facts, read_pass
from .settings import BASELINE_FILE, CANDIDATES, PLAIN, RESULTS, RUN, SOLVED, in_split, passes_for

BASELINE = "Single answer (baseline)"
MAJORITY = "Majority vote (5 plain answers)"
MAJORITY_HALF = "Majority vote (5 plain answers), guesses count half"
T_LOW = "Transcribe, then solve (T=0.1)"
T_VOTE = "Transcribe, then solve, vote of 5"
T_VOTE_HALF = "Transcribe, then solve, vote of 5, guesses count half"
T_BOTH = "Transcribe, then solve + plain answers, vote of 10"
CEIL_PLAIN = "Ceiling: one of the 5 plain answers is right"
CEIL_T = "Ceiling: one of the 5 transcribe-then-solve answers is right"
METHODS = [BASELINE, MAJORITY, MAJORITY_HALF, T_LOW, T_VOTE, T_VOTE_HALF, T_BOTH, CEIL_PLAIN, CEIL_T]
assert all(c in METHODS for c in CANDIDATES)
CHOICE = RESULTS / "choice.json"
NUMBER = r"-?\d+(?:\.\d+)?"


# ---------------------------------------------------------------- reading answers
def options(problem):
    """{letter: value} of a multiple-choice question, e.g. {'A': 12.0, ...}; {} if there are none."""
    found = {}
    for letter, text in re.findall(r"\(([A-D])\)\s*([^\n]+)", problem.split("Choices:", 1)[-1] if "Choices:" in problem else ""):
        number = re.search(NUMBER, text.replace(",", ""))
        found[letter] = float(number.group()) if number else text.strip()
    return found


def raw_answer(record):
    """The text in the answer tags, or None if the reply was cut off or has none."""
    found = re.search(r"<answer>(.*?)</answer>", record["pred"], re.S)
    if record.get("finish") != "stop" or not found:
        return None
    return found.group(1).strip()


def close(a, b):
    return isinstance(a, float) and isinstance(b, float) and abs(a - b) <= 1e-6 + 0.005 * abs(b)


def answer_key(record, opts):
    """What a reply answers, for voting: a letter on choice questions when it can be told, else a number."""
    text = raw_answer(record)
    if text is None:
        return None
    clean = re.sub(r"\\circ|°|\$|\^|degrees?", "", text).strip()
    letter = re.fullmatch(r"\(?([A-Da-d])\)?(?:[\.\):]?\s.*)?", clean)
    if opts and letter:
        return letter.group(1).upper()
    number = re.search(NUMBER, clean.replace(",", ""))
    if number:
        value = float(number.group())
        for k, v in opts.items():
            if close(value, v):
                return k
        return f"{value:g}"
    return clean.lower()


def is_guess(record, opts):
    """On a choice question: the reasoning ends on a number that is none of the options, so the letter is a guess."""
    numeric = {k: v for k, v in opts.items() if isinstance(v, float)}
    if len(numeric) < len(opts) or not numeric:
        return False
    numbers = re.findall(NUMBER, record["pred"].split("<answer>")[0].replace(",", ""))
    if not numbers:
        return True
    last = float(numbers[-1])
    return not any(close(last, v) for v in numeric.values())


def vote(records, opts, half_for_guesses=False):
    """The reply with the most common answer. Ties go to the earlier reply."""
    keys = [answer_key(r, opts) for r in records]
    weight = defaultdict(float)
    for r, k in zip(records, keys):
        if k is not None:
            weight[k] += 0.5 if half_for_guesses and opts and is_guess(r, opts) else 1.0
    if not weight:
        return records[0]
    best = max(weight.values())
    winner = next(k for k in keys if k is not None and weight[k] == best)
    same = [r for r, k in zip(records, keys) if k == winner]
    exact = [r for r in same if (raw_answer(r) or "").strip("() ").upper() == winner]
    return (exact or same)[0]


# ---------------------------------------------------------------- scoring
def method_points(q, opts, replies, baseline, scorer):
    """{method: 0 or 1} for one question."""
    gold = q["answer"]
    score = lambda record: scorer(record["pred"], gold)
    plain = [replies[n][q["i"]] for n in PLAIN]
    solved = [replies[n][q["i"]] for n in SOLVED]
    return {
        BASELINE: score(baseline[q["i"]]),
        MAJORITY: score(vote(plain, opts)),
        MAJORITY_HALF: score(vote(plain, opts, True)),
        T_LOW: score(replies["slow"][q["i"]]),
        T_VOTE: score(vote(solved, opts)),
        T_VOTE_HALF: score(vote(solved, opts, True)),
        T_BOTH: score(vote(solved + plain, opts)),
        CEIL_PLAIN: max(score(r) for r in plain),
        CEIL_T: max(score(r) for r in solved),
    }


def is_angle(problem):
    text = problem.split("Question:", 1)[-1]
    return bool(re.search(r"angle|∠|arc|degree", text, re.I)) and not re.search(r"area|perimeter|length|side", text, re.I)


def summary(points, questions, rows):
    """Overall score and per question type, for every method."""
    groups = {"Overall": questions,
              "choice": [q for q in questions if q["group"] == "choice"],
              "non-choice": [q for q in questions if q["group"] != "choice"],
              "angle questions": [q for q in questions if is_angle(rows[q["i"]]["problem"])]}
    return {m: {g: percent([points[q["i"]][m] for q in qs]) for g, qs in groups.items() if qs} for m in METHODS
            if all(m in points[q["i"]] for q in questions)}


def compare(points, questions, a, b):
    better = sum(points[q["i"]][a] > points[q["i"]][b] for q in questions)
    worse = sum(points[q["i"]][a] < points[q["i"]][b] for q in questions)
    return {"wins": better, "losses": worse, "p": round(sign_test(better, worse), 4)}


def checks(replies, questions):
    """How readable the replies are."""
    out = {}
    for name, found in replies.items():
        records = [found[q["i"]] for q in questions if q["i"] in found]
        if name.startswith("t"):
            lists = [facts(r) for r in records]
            out[name] = {"n": len(records),
                         "diagram_tag": sum("<diagram>" in r["pred"] for r in records),
                         "list_of_2_lines_or_more": sum(len([x for x in f.splitlines() if x.strip()]) >= 2 for f in lists),
                         "mean_chars": round(sum(len(f) for f in lists) / max(1, len(lists))),
                         "cut_off": sum(r.get("finish") == "length" for r in records)}
        else:
            out[name] = {"n": len(records), "answer": sum(raw_answer(r) is not None for r in records),
                         "cut_off": sum(r.get("finish") == "length" for r in records)}
    return out


# ---------------------------------------------------------------- report
def report(split):
    _, benchmark = find_run(RUN)
    rows = core_rows(benchmark)
    questions = [q for q in core_questions(benchmark, "RFT") if in_split(q["i"], split)]
    replies = {name: read_pass(name) for name in passes_for(split)}
    missing = {n: sum(q["i"] not in found for q in questions) for n, found in replies.items()}
    if any(missing.values()):
        sys.exit(f"Replies missing per pass: {missing}. Run the generate step again.")
    baseline = read_predictions(BASELINE_FILE)
    check = checks(replies, questions)
    print(json.dumps(check, indent=1))

    if split == "smoke":
        n = len(questions)
        lists = check["tlow"]["list_of_2_lines_or_more"]
        answers = check["slow"]["answer"]
        example = replies["tlow"][questions[0]["i"]]["pred"]
        print("\nExample transcription:\n" + example[:1200])
        if lists < 0.75 * n or answers < 0.75 * n:
            sys.exit(f"Format check failed: {lists}/{n} transcriptions are a list of 2 lines or more, "
                     f"{answers}/{n} answers that use a transcription can be read. Look at the example above.")
        print(f"\nFormat check passed: {lists}/{n} lists, {answers}/{n} readable answers. "
              "The scores of 8 questions mean nothing.")
        return

    scorer = author_scorer(benchmark)
    points = {}
    for q in questions:
        opts = options(rows[q["i"]]["problem"])
        points[q["i"]] = method_points(q, opts, replies, baseline, scorer)

    halves = {h: [q for q in questions if in_split(q["i"], h)] for h in ("choose", "score")}
    choose_scores = {m: percent([points[q["i"]][m] for q in halves["choose"]]) for m in CANDIDATES}
    final = max(CANDIDATES, key=lambda m: (choose_scores[m], -CANDIDATES.index(m)))
    CHOICE.write_text(json.dumps({"final": final, "choose_half": choose_scores}, indent=1), encoding="utf-8")

    scored = halves["score"]
    main = {
        "final method (chosen on the choose half)": final,
        "score half": {m: percent([points[q["i"]][m] for q in scored]) for m in [BASELINE, MAJORITY, final]},
        f"vs {BASELINE}": compare(points, scored, final, BASELINE),
        f"vs {MAJORITY}": compare(points, scored, final, MAJORITY),
    }
    s = main["score half"]
    main["go on"] = s[final] > s[BASELINE] and s[final] > s[MAJORITY]
    out = {
        "run": RUN, "split": split, "questions": len(questions),
        "main comparison (decided before running)": main,
        "choose half (100)": summary(points, halves["choose"], rows),
        "score half (100)": summary(points, scored, rows),
        "all 200 (not decided in advance)": summary(points, questions, rows),
        "all 200, against the single answer": {m: compare(points, questions, m, BASELINE) for m in METHODS[1:7]},
        "all 200, transcription arms against the plain vote": {
            m: compare(points, questions, m, MAJORITY) for m in [T_LOW, T_VOTE, T_VOTE_HALF, T_BOTH]},
        "checks": check,
    }
    name = f"report_{split}"
    (RESULTS / f"{name}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    with open(RESULTS / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["part", "method", "Overall", "choice", "non-choice", "angle questions"])
        for part in ["choose half (100)", "score half (100)", "all 200 (not decided in advance)"]:
            for m, v in out[part].items():
                w.writerow([part, m] + [v.get(g) for g in ["Overall", "choice", "non-choice", "angle questions"]])
    with open(RESULTS / f"{name}_questions.jsonl", "w", encoding="utf-8") as f:
        for q in questions:
            half = "choose" if in_split(q["i"], "choose") else "score"
            f.write(json.dumps({"i": q["i"], "id": q["id"], "half": half, "group": q["group"],
                                "answer": q["answer"], **points[q["i"]]}) + "\n")

    print(json.dumps(main, indent=1))
    print("\nAll 200 (not decided in advance):")
    for m, v in out["all 200 (not decided in advance)"].items():
        print(f"  {m:58s} {v}")
    print("\nSaved", RESULTS / f"{name}.json")
