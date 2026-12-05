"""Answer every question from the model's counts, combine, score with the authors' function, and compare.

No model is needed here: it reads the saved counts and the saved replies.
VC-2B-RFT-DS (the first run):
  pilot  scores every way of combining on the 200 pilot questions, and picks the final one (saved in choice.json)
  test   scores the final method once on the 800 test questions; the main comparison is decided by choice.json.
         Also reported: all 1000 questions (pilot + test), not decided in advance.
The other runs:
  all    the final method was fixed in advance (settings.FINAL), so all 1000 questions are test questions.
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict

from improvement.report import final_answer, sign_test, vote
from improvement.settings import find_run
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions, core_rows
from reason_rft.scoring import author_scorer, percent

from .generate import counting_questions, passes_for
from .program import answer, both
from .settings import (CANDIDATES, FINAL, FIRST_RUN, PASSES, RESULTS, SAVED_VOTE, answers_folder, baseline_file,
                       counts_folder, in_split)

BASELINE = "Single answer (baseline)"
MAJORITY = "Majority vote (5 saved answers)"
VOTE5 = "Counts + program, vote of 5"
VOTED_COUNTS = "Each count voted over 5, then program"
ROUTED = "Program on 2-step questions, saved vote on 1-step"
BOTH = "Program answers + saved answers, vote of 10"
CEILING = "Ceiling: one of the 5 program answers is right"
METHODS = [BASELINE, MAJORITY, VOTE5, VOTED_COUNTS, ROUTED, BOTH, CEILING]
assert all(c in METHODS for c in CANDIDATES) and FINAL in CANDIDATES
CHOICE = RESULTS / "choice.json"


def most_common(answers):
    """The most common answer; ties go to the earlier one. None if there is none."""
    answers = [a for a in answers if a is not None]
    if not answers:
        return None
    counts = Counter(answers)
    return max(counts, key=lambda a: (counts[a], -answers.index(a)))


def two_steps(problem):
    """True for questions with two operations, e.g. 'Subtract all buses. Add 3 large cars. How many ...'."""
    return len([s for s in problem.split(".") if s.strip()]) > 2


def count_of(record):
    """The count in a reply, or None if it has no whole number answer."""
    answer_text = final_answer(record)
    return int(answer_text) if answer_text is not None and re.fullmatch(r"\d+", answer_text) else None


def score_questions(questions, names, replies, queries, saved, scorer, benchmark):
    """Right (1) or wrong (0) for every method and question, and some checks on the counts."""
    def right(value, q):
        return int(value is not None and bool(scorer(f"<answer>{value}</answer>", q["answer"])))

    points = {name: {} for name in METHODS}
    usable, counted, offsets, agreement = Counter(), Counter(), Counter(), {}
    inconsistent = Counter()  # e.g. more large buses than buses, within one pass
    for q in questions:
        i = q["i"]
        saved_vote = vote([saved[n][i] for n in SAVED_VOTE])
        points[BASELINE][i] = int(bool(scorer(saved["baseline"][i]["pred"], q["answer"])))
        points[MAJORITY][i] = int(bool(scorer(saved_vote["pred"], q["answer"])))
        fallback = final_answer(saved_vote)  # used only when the counts cannot give an answer

        counts = {n: {c["filter"]: count_of(replies[n][c["i"]]) for c in queries[i]} for n in names}
        program = {n: answer(q["problem"], counts[n], benchmark) for n in names}
        for n in names:
            usable[n] += program[n] is not None
            counted[n] += sum(v is not None for v in counts[n].values())
            for f, v in counts[n].items():
                for g, w in counts[n].items():
                    if v is not None and w is not None and f != g and both(f, g) == f and v > w:
                        inconsistent[n] += 1
        voted_counts = {c["filter"]: most_common([counts[n][c["filter"]] for n in names]) for c in queries[i]}

        voted = most_common([program[n] for n in names])
        points[VOTE5][i] = right(voted if voted is not None else fallback, q)
        merged = answer(q["problem"], voted_counts, benchmark)
        points[VOTED_COUNTS][i] = right(merged if merged is not None else fallback, q)
        points[ROUTED][i] = points[VOTE5][i] if two_steps(q["problem"]) else points[MAJORITY][i]
        ten = [str(program[n]) if program[n] is not None else None for n in names]
        ten += [final_answer(saved[n][i]) for n in SAVED_VOTE]
        points[BOTH][i] = right(most_common(ten) or fallback, q)
        points[CEILING][i] = max([right(program[n], q) for n in names if program[n] is not None] or [0])

        for n in names:
            if program[n] is not None and q["answer"].isdigit():
                offsets[program[n] - int(q["answer"])] += 1
        agree = Counter(program[n] for n in names if program[n] is not None).most_common(1)
        agreement.setdefault(agree[0][1] if agree else 0, []).append(points[VOTE5][i])

    n_q, n_c = len(questions), sum(len(queries[q["i"]]) for q in questions)
    checks = {"questions the program could answer": {k: f"{v}/{n_q}" for k, v in usable.items()},
              "counting replies with a whole number": {k: f"{v}/{n_c}" for k, v in counted.items()},
              "inconsistent pairs of counts (e.g. more large buses than buses)": dict(inconsistent),
              "program answer minus truth (all passes)": dict(sorted(offsets.items())),
              "agreement of the 5 program answers (questions, right with vote of 5)":
                  {k: {"questions": len(v), "right": percent(v)} for k, v in sorted(agreement.items())}}
    return points, checks


def columns(questions, benchmark):
    """{column: question numbers}: DS-D and DS-M on VC-DS, as in the paper; the 4 question types on VC-ID."""
    if benchmark == "VC-DS":
        mixed = {q["i"] for q in questions if q["group"] == "add-sub"}
        return {"DS-D": {q["i"] for q in questions} - mixed, "DS-M": mixed}
    return {g: {q["i"] for q in questions if q["group"] == g} for g in sorted({q["group"] for q in questions})}


def table(points, ids, questions, benchmark):
    groups = columns(questions, benchmark)
    rows = []
    for method, p in points.items():
        row = {"method": method, "Overall": percent([p[i] for i in ids])}
        row.update({name: percent([p[i] for i in ids if i in keep]) for name, keep in groups.items()})
        for against in (BASELINE, MAJORITY):
            better = sum(p[i] > points[against][i] for i in ids)
            worse = sum(p[i] < points[against][i] for i in ids)
            row[f"vs {against}"] = "" if method in (against, CEILING) else \
                f"+{better} -{worse} p {sign_test(better, worse):.4f}"
        rows.append(row)
    return rows


def report(run, split):
    job, benchmark = find_run(run)
    rows = core_rows(benchmark)
    every = [{**q, "problem": rows[q["i"]]["problem"]} for q in core_questions(benchmark, job["method"])]
    names = passes_for(split)
    replies = {n: read_predictions(counts_folder(run) / f"{n}.jsonl") for n in names}
    queries = defaultdict(list)
    for c in counting_questions(run):
        queries[c["question"]].append(c)
    saved = {n: read_predictions(answers_folder(run) / f"{n}.jsonl") for n in SAVED_VOTE}
    saved["baseline"] = read_predictions(baseline_file(run))

    def finished(qs):
        return all(c["i"] in replies[n] for n in names for q in qs for c in queries[q["i"]]) and \
            all(q["i"] in saved[n] for n in saved for q in qs)

    questions = [q for q in every if in_split(q["i"], split)]
    if not finished(questions):
        missing = {n: sum(c["i"] not in replies[n] for q in questions for c in queries[q["i"]]) for n in names}
        missing.update({n: sum(q["i"] not in saved[n] for q in questions) for n in saved})
        sys.exit(f"Not finished, replies missing: { {n: k for n, k in missing.items() if k} }. "
                 "Run the generate step again.")
    if split == "test" and finished(every):  # add the pilot questions, for the secondary 'all 1000' numbers
        questions = every
    points, checks = score_questions(questions, names, replies, queries, saved, author_scorer(benchmark), benchmark)

    ids = [q["i"] for q in questions if in_split(q["i"], split)]
    results = {f"{split} {len(ids)}": table(points, ids, questions, benchmark)}
    if len(questions) == 1000 and len(ids) != 1000:
        results["all 1000"] = table(points, [q["i"] for q in questions], questions, benchmark)

    data = {"run": run, "split": split, "passes": {n: PASSES[n] for n in names}, "results": results, "checks": checks}
    if split == "all":  # the method was fixed in advance; every question is a test question
        main = {}
        for against in (MAJORITY, BASELINE):
            better = sum(points[FINAL][i] > points[against][i] for i in ids)
            worse = sum(points[FINAL][i] < points[against][i] for i in ids)
            main[f"all {len(ids)}: {FINAL} vs {against}"] = f"+{better} -{worse} p {sign_test(better, worse):.4f}"
        data["final method (fixed in advance, chosen on the VC-2B-RFT-DS pilot)"] = FINAL
        data["main comparison (sign test)"] = main
    elif split == "pilot":
        scores = {c: percent([points[c][i] for i in ids]) for c in CANDIDATES}
        final = max(CANDIDATES, key=lambda c: (scores[c], -CANDIDATES.index(c)))
        data["choice"] = {"pilot scores": scores, "final method": final}
        CHOICE.write_text(json.dumps(data["choice"], indent=1), encoding="utf-8")
    elif split == "test":
        if not CHOICE.exists():
            sys.exit("Run the pilot report first: it chooses the final method.")
        final = json.loads(CHOICE.read_text(encoding="utf-8"))["final method"]
        main = {}
        for label, keep in ((f"test {len(ids)}", set(ids)), ("all 1000", {q["i"] for q in questions})):
            if label == "all 1000" and len(questions) != 1000:
                continue
            for against in (MAJORITY, BASELINE):
                better = sum(points[final][i] > points[against][i] for i in keep)
                worse = sum(points[final][i] < points[against][i] for i in keep)
                main[f"{label}: {final} vs {against}"] = f"+{better} -{worse} p {sign_test(better, worse):.4f}"
        data["final method (chosen on the pilot)"] = final
        data["main comparison (sign test)"] = main

    print(f"\n{run}, {split}")
    for label, table_rows in results.items():
        print(f"\n{label} questions:")
        for row in table_rows:
            print("  " + " | ".join(f"{k} {v}" for k, v in row.items() if v != ""))
    for name, value in checks.items():
        print(f"\n{name}: {value}")
    for key in ("choice", "final method (chosen on the pilot)",
                "final method (fixed in advance, chosen on the VC-2B-RFT-DS pilot)", "main comparison (sign test)"):
        if key in data:
            print(f"\n{key}: {json.dumps(data[key], indent=1)}")

    if split == "smoke":  # the stop rule in README.md, applied here so an unattended run stops too
        readable = {n: int(v.split("/")[0]) for n, v in checks["questions the program could answer"].items()}
        if min(readable.values()) < 6:
            sys.exit(f"STOP: too few questions can be answered ({readable}, need 6 of 8 per pass).")
        print("\nSmoke test passed: enough counts can be read.")

    name = f"report_{split}" if run == FIRST_RUN else f"report_{run}_{split}"
    (RESULTS / f"{name}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    with (RESULTS / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["questions"] + list(next(iter(results.values()))[0]))
        writer.writeheader()
        for label, table_rows in results.items():
            writer.writerows({"questions": label, **row} for row in table_rows)
    print(f"\nSaved {name}.json and {name}.csv in {RESULTS}")
