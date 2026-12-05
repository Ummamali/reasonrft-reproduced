"""Answer every question with the program, combine, score with the authors' function, and compare.

No model is needed here: it reads the saved inventories and the saved replies of improvement/.
  pilot  scores every way of combining on the 200 pilot questions, and picks the final one (saved in choice.json)
  test   scores the final method once on the 800 test questions; the main comparison is decided by choice.json.
         Also reported: all 1000 questions (pilot + test), not decided in advance.
"""
import csv
import json
import sys
from collections import Counter

from improvement.report import final_answer, sign_test, vote
from improvement.settings import find_run
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions, core_rows
from reason_rft.scoring import author_scorer, percent

from .generate import passes_for
from .program import answer_from, consensus, execute, first_list, read_inventory, thinking
from .settings import CANDIDATES, LISTS, RESULTS, RUN, SAVED, SAVED_VOTE, VOTE_PASSES, in_split

BASELINE = "Single answer (baseline)"
MAJORITY = "Majority vote (5 saved answers)"
VOTE5 = "Inventory + program, vote of 5"
ROUTED = "Program on 2-step questions, saved vote on 1-step"
CONSENSUS = "Inventory + program, median list of 5"
BOTH = "Program answers + saved answers, vote of 10"
ONE = "Inventory + program, one list at T=0.1"
OWN_LISTS = "Program on the saved replies' own lists (exploratory)"
CEILING = "Ceiling: one of the 5 program answers is right"
METHODS = [BASELINE, MAJORITY, VOTE5, ROUTED, CONSENSUS, BOTH, ONE, OWN_LISTS, CEILING]
assert all(c in METHODS for c in CANDIDATES)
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


def score_questions(questions, names, inventories, saved, scorer):
    """Right (1) or wrong (0) for every method and question, and some checks on the lists."""
    def right(answer, q):
        return int(answer is not None and bool(scorer(f"<answer>{answer}</answer>", q["answer"])))

    points = {name: {} for name in METHODS}
    usable, dropped, total_matches, offsets, agreement = Counter(), Counter(), Counter(), Counter(), {}
    copied = Counter()  # lists starting with the example line of the question, which may be copied, not seen
    voters = [n for n in VOTE_PASSES if n in names]
    for q in questions:
        i = q["i"]
        saved_vote = vote([saved[n][i] for n in SAVED_VOTE])
        points[BASELINE][i] = int(bool(scorer(saved["original"][i]["pred"], q["answer"])))
        points[MAJORITY][i] = int(bool(scorer(saved_vote["pred"], q["answer"])))
        fallback = final_answer(saved_vote)  # used only when no list can be read

        lists = {n: read_inventory(inventories[n][i]["pred"]) if inventories[n][i]["finish"] == "stop" else None
                 for n in names}
        program = {n: execute(q["problem"], inv["objects"]) if inv else None for n, inv in lists.items()}
        for n, inv in lists.items():
            usable[n] += program[n] is not None
            items = first_list(thinking(inventories[n][i]["pred"]))
            copied[n] += bool(items) and items[0].strip(" .").lower() == "large red sedan"
            if inv:
                dropped[n] += inv["dropped"]
                total_matches[n] += final_answer(inventories[n][i]) == str(len(inv["objects"]) + inv["dropped"])

        voted = most_common([program[n] for n in voters])
        points[VOTE5][i] = right(str(voted) if voted is not None else fallback, q)
        points[ROUTED][i] = points[VOTE5][i] if two_steps(q["problem"]) else points[MAJORITY][i]
        good = [lists[n] for n in voters if program[n] is not None]
        merged = execute(q["problem"], consensus(good)) if good else None
        points[CONSENSUS][i] = right(str(merged) if merged is not None else fallback, q)
        both = [str(program[n]) if program[n] is not None else None for n in voters]
        both += [final_answer(saved[n][i]) for n in SAVED_VOTE]
        points[BOTH][i] = right(most_common(both) or fallback, q)
        low = program.get("inv_low")
        points[ONE][i] = right(str(low) if low is not None else final_answer(saved["original"][i]), q)
        own = [answer_from(saved[n][i]["pred"], q["problem"]) for n in SAVED_VOTE]
        own = [str(a) if a is not None else final_answer(saved[n][i]) for a, n in zip(own, SAVED_VOTE)]
        points[OWN_LISTS][i] = right(most_common(own), q)
        points[CEILING][i] = max([right(str(program[n]), q) for n in voters if program[n] is not None] or [0])

        for n in voters:
            if program[n] is not None and q["answer"].isdigit():
                offsets[program[n] - int(q["answer"])] += 1
        agree = Counter(program[n] for n in voters if program[n] is not None).most_common(1)
        agreement.setdefault(agree[0][1] if agree else 0, []).append(points[VOTE5][i])

    n = len(questions)
    checks = {"usable lists (program could answer)": {k: f"{v}/{n}" for k, v in usable.items()},
              "lines naming no vehicle, dropped": dict(dropped),
              "lists starting with the example line 'large red sedan'": {k: f"{v}/{n}" for k, v in copied.items()},
              "stated total = length of the list": {k: f"{v}/{n}" for k, v in total_matches.items()},
              "program answer minus truth (5 lists at T=0.7)": dict(sorted(offsets.items())),
              "agreement of the 5 program answers (questions, right with vote of 5)":
                  {k: {"questions": len(v), "right": percent(v)} for k, v in sorted(agreement.items())}}
    return points, checks


def table(points, ids, questions):
    mixed = {q["i"] for q in questions if q["group"] == "add-sub"}
    rows = []
    for method, p in points.items():
        row = {"method": method, "Overall": percent([p[i] for i in ids]),
               "DS-D": percent([p[i] for i in ids if i not in mixed]),
               "DS-M": percent([p[i] for i in ids if i in mixed])}
        for against in (BASELINE, MAJORITY):
            better = sum(p[i] > points[against][i] for i in ids)
            worse = sum(p[i] < points[against][i] for i in ids)
            row[f"vs {against}"] = "" if method in (against, CEILING) else \
                f"+{better} -{worse} p {sign_test(better, worse):.4f}"
        rows.append(row)
    return rows


def report(split):
    job, benchmark = find_run(RUN)
    rows = core_rows(benchmark)
    every = [{**q, "problem": rows[q["i"]]["problem"]} for q in core_questions(benchmark, job["method"])]
    names = passes_for(split)
    inventories = {n: read_predictions(LISTS / f"{n}.jsonl") for n in names}
    questions = [q for q in every if in_split(q["i"], split)]
    missing = {n: sum(q["i"] not in found for q in questions) for n, found in inventories.items()}
    missing = {n: k for n, k in missing.items() if k}
    if missing:
        sys.exit(f"Not finished, lists missing: {missing}. Run the generate step again.")
    if split == "test":  # add the pilot questions, for the secondary 'all 1000' numbers
        done = [q for q in every if all(q["i"] in found for found in inventories.values())]
        if len(done) == len(every):
            questions = every
    saved = {n: read_predictions(SAVED / f"{n}.jsonl") for n in ["original"] + SAVED_VOTE}
    points, checks = score_questions(questions, names, inventories, saved, author_scorer(benchmark))

    ids = [q["i"] for q in questions if in_split(q["i"], split)]
    results = {f"{split} {len(ids)}": table(points, ids, questions)}
    if len(questions) == 1000:
        results["all 1000"] = table(points, [q["i"] for q in questions], questions)

    data = {"run": RUN, "split": split, "results": results, "checks": checks}
    if split == "pilot":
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

    print(f"\n{RUN}, {split}")
    for label, rows in results.items():
        print(f"\n{label} questions:")
        for row in rows:
            print("  " + " | ".join(f"{k} {v}" for k, v in row.items() if v != ""))
    for name, value in checks.items():
        print(f"\n{name}: {value}")
    for key in ("choice", "final method (chosen on the pilot)", "main comparison (sign test)"):
        if key in data:
            print(f"\n{key}: {json.dumps(data[key], indent=1)}")

    if split == "smoke":  # the stop rule in README.md, applied here so an unattended run stops too
        readable = {n: int(v.split("/")[0]) for n, v in checks["usable lists (program could answer)"].items()}
        if min(readable.values()) < 6:
            sys.exit(f"STOP: too few lists can be read ({readable}, need 6 of 8 per pass). The prompt does not work.")
        print("\nSmoke test passed: enough lists can be read.")

    (RESULTS / f"report_{split}.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    with (RESULTS / f"report_{split}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["questions"] + list(next(iter(results.values()))[0]))
        writer.writeheader()
        for label, rows in results.items():
            writer.writerows({"questions": label, **row} for row in rows)
    print(f"\nSaved report_{split}.json and report_{split}.csv in {RESULTS}")
