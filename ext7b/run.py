"""Entry point, called by the notebook: python -m ext7b.run report

  report   checks on the 2B run (pilot scores, frozen settings, box coverage), then the 7B scores on all 3000 questions

Uses full/'s code unchanged: full.run.Scoring builds the 2B questions, detector boxes, classifier and mappings; the 7B
questions are the same questions with the 7B model's saved answer in place of the 2B one.
"""
import argparse
import json
import sys

import numpy as np

from full.run import KEY, Scoring, apply_frozen, freeze
from full.settings import PILOT_EXPECTED
from reason_rft.predictions import read_predictions

from .settings import COMPARISONS, FROZEN_2B, MAIN, METHODS, REFERENCE, RESULTS, RUNS, SINGLE_EXPECTED, answer_file

TO_7B = {run2: run7 for run7, run2 in RUNS.items()}


def with_7b(questions):
    """The 2B question tuples of one split with the 7B model's saved answer as the single answer. The other fields
    (listed objects, image hashes, Reason-RFT 2B boxes) depend only on the question and its images."""
    out = {}
    for run7, run2 in RUNS.items():
        saved = read_predictions(answer_file(run7))
        out[run2] = [(q, objects, hs, hf, names, saved[q["i"]]["pred"]) for q, objects, hs, hf, names, _ in questions[run2]]
    return out


def methods(s, questions, h):
    """{method: per-question rows}, with the same evaluate functions as the 2B run."""
    from colour.report import evaluate as colour_evaluate
    from learned.report import evaluate as learned_evaluate
    _, pooled, missing = colour_evaluate(questions, h, s.records, s.threshold, "pair", s.scorer)
    assert not missing, f"{missing} questions without both images"
    out = {"pair": pooled}
    for name in ["learned", "learned add"]:
        out[name] = learned_evaluate(questions, h, s.records, s.threshold, s.scorer, s.model, s.device,
                                     add=name == "learned add")[1]
    return out


def check_2b(s):
    """2B pilot scores and frozen thresholds as in the 2B full run. Returns {method: frozen settings}."""
    frozen = {}
    for name, (result, rows) in s.run("pilot").items():
        got = result["Pooled"]["scores"][KEY]
        ok = abs(got - PILOT_EXPECTED[name]) < 0.15
        print(f"2B pilot {name:18} {got:6.2f} (expected {PILOT_EXPECTED[name]}) {'OK' if ok else 'DIFFERS'}", flush=True)
        if not ok:
            sys.exit("The 2B pilot is not reproduced. Stop and look.")
        if name in METHODS:
            frozen[name] = freeze(rows, s.scorer)
            thresholds = {run: frozen[name][(run, "saved_steps")][1] for run in RUNS.values()}
            print(f"   frozen move thresholds {thresholds} (2B full run {FROZEN_2B[name]})", flush=True)
            if thresholds != FROZEN_2B[name]:
                sys.exit("The frozen settings differ from the 2B full run. Stop and look.")
    return frozen


def report():
    from colour.report import compare, floor_maps
    from locate.report import print_report
    s = Scoring()
    frozen = check_2b(s)

    rows = {name: [] for name in METHODS}
    for split in ["pilot", "test"]:
        questions = s.questions(split)
        lacking = sum(h not in s.records for items in questions.values() for _, _, hs, hf, _, _ in items for h in (hs, hf))
        print(f"{split}: {sum(map(len, questions.values()))} questions, images without detector boxes: {lacking}", flush=True)
        if lacking:
            sys.exit("Some images have no detector boxes.")
        h = floor_maps(questions, s.maps, s.records, s.threshold)  # depends on the images only: same as in the 2B run
        for name, r in methods(s, with_7b(questions), h).items():
            rows[name] += r
    for name in METHODS:
        rows[name].sort(key=lambda p: (list(RUNS.values()).index(p["run"]), p["i"]))
    n = {run2: sum(p["run"] == run2 for p in rows[MAIN]) for run2 in RUNS.values()}
    assert all(v == 1000 for v in n.values()), n

    results = {name: apply_frozen(rows[name], frozen[name], s.scorer) for name in METHODS}
    print_report({"results": results, "best": MAIN})

    columns = list(RUNS.values()) + ["Pooled"]
    out = {"split": "all", "model": "7B", "main comparison": f"{MAIN} vs {REFERENCE}, pooled over 3000",
           "results": {name: {TO_7B.get(c, c): r for c, r in res.items()} for name, res in results.items()},
           "frozen": {name: {TO_7B[run]: f[(run, "saved_steps")][1] for run in RUNS.values()} for name, f in frozen.items()},
           "single answer vs tracker": {}, "comparisons": {}}
    for run2 in RUNS.values():
        got = results[MAIN][run2]["scores"]["Single answer (baseline)"]
        out["single answer vs tracker"][TO_7B[run2]] = {"here": got, "tracker": SINGLE_EXPECTED[TO_7B[run2]]}
        print(f"Single answer {TO_7B[run2]}: {got} (tracker {SINGLE_EXPECTED[TO_7B[run2]]})"
              + ("" if abs(got - SINGLE_EXPECTED[TO_7B[run2]]) < 0.05 else "  DIFFERS"), flush=True)

    print(f"\n{'':34}" + "".join(f"{c.replace('ST-2B-RFT-', ''):>20}" for c in columns))
    for name, against in COMPARISONS:
        row = {}
        for column in columns:
            mine = [p for p in rows[name] if column in ("Pooled", p["run"])]
            other = [p for p in rows["pair" if against == "single" else against] if column in ("Pooled", p["run"])]
            assert [(p["run"], p["i"]) for p in mine] == [(p["run"], p["i"]) for p in other]
            a = [p["points"]["method"] for p in mine]
            b = [p["points"]["single" if against == "single" else "method"] for p in other]
            row[TO_7B.get(column, column)] = dict(compare(a, b), diff=round(100 * float(np.mean(a) - np.mean(b)), 2))
        out["comparisons"][f"{name} vs {against}"] = row
        print(f"{(name + ' vs ' + against)[:34]:34}" + "".join(
            f"{'%+.1f %d/%d p%.3f' % (c['diff'], c['better'], c['worse'], c['p']):>20}" for c in row.values()))
    main = out["comparisons"][f"{MAIN} vs {REFERENCE}"]["Pooled"]
    out["confirmed"] = bool(main["diff"] > 0 and main["p"] < 0.05)
    print(f"\nMAIN: {MAIN} vs {REFERENCE} over {len(rows[MAIN])} questions: {main['diff']:+.2f}, "
          f"+{main['better']} -{main['worse']}, p {main['p']}: " + ("CONFIRMED" if out["confirmed"] else "not confirmed"))

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "report_all.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for name, r in rows.items():
        (RESULTS / f"report_all_{name.replace(' ', '-')}_questions.jsonl").write_text(
            "".join(json.dumps(dict({k: p.get(k) for k in ["i", "program", "points", "dropped", "added"]},
                                    run=TO_7B[p["run"]]), default=str) + "\n" for p in r), encoding="utf-8")
    print("Saved", RESULTS / "report_all.json")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["report"])
    p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    report()


if __name__ == "__main__":
    main()
