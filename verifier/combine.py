"""One scorer that reads all three signals at once, and whether it beats the hidden states alone.

The three signals, each already shown to help on its own (within-question AUC in report.json):
  hidden states   at the answer token, layers 7, 14, 21, 28                      0.66
  agreement       how many of the 5 answers at T=0.7 give this reply's answer    0.59
  probability     the model's log-probability of its answer tokens               0.55

All scorers here are linear: in report.json the linear scorer did as well as the MLP. Same cross-validation, same
training settings, same pairwise loss. Nothing is generated and no GPU is needed: it reads the saved features.
"""
import csv
import json
from collections import Counter

from improvement.report import final_answer, sign_test
from improvement.settings import find_run
from reason_rft.questions import question_type
from reason_rft.scoring import percent

from .data import key, labels, replies
from .features import load_features
from .settings import RESULTS, RUN, VOTE_PASSES
from .train import (BASELINE, CEILING, MAJORITY, compare, cross_validated_scores, shuffled_within_questions,
                    weighted_vote, within_question_auc)

HIDDEN_ONLY = "Hidden states (linear, as in report.json)"
CHEAP = "Probability + agreement (linear, no hidden states)"
COMBINED = "Hidden states + probability + agreement (linear)"
CONTROL = "Combined, labels shuffled (control)"


def agreement(found, k):
    """How many of the 5 answers at T=0.7 equal the answer of reply k (k may be one of them, or the original)."""
    i, name = k.split(":")
    answer = final_answer(found[name][int(i)])
    return sum(final_answer(found[n][int(i)]) == answer for n in VOTE_PASSES)


def saved_questions(found):
    """Question number and type from the saved replies, so the test data need not be downloaded."""
    _, benchmark = find_run(RUN)
    return [{"i": i, "group": question_type(benchmark, record)} for i, record in sorted(found["original"].items())]


def combine_and_report():
    import numpy as np
    right, found = labels(), replies()
    keys, feats, logprob = load_features()
    y = np.array([right[k] for k in keys], dtype=np.float32)
    question_of = np.array([int(k.split(":")[0]) for k in keys])
    hidden = feats.reshape(len(keys), -1).astype(np.float32)
    cheap = np.stack([logprob, [agreement(found, k) for k in keys]], axis=1).astype(np.float32)
    inputs = {HIDDEN_ONLY: hidden, CHEAP: cheap, COMBINED: np.hstack([hidden, cheap])}

    print("Training linear scorers on", ", ".join(f"{n} ({x.shape[1]} inputs)" for n, x in inputs.items()), flush=True)
    runs = {name: cross_validated_scores(x, y, question_of, 0) for name, x in inputs.items()}
    runs[CONTROL] = cross_validated_scores(inputs[COMBINED], shuffled_within_questions(y, question_of), question_of, 0)
    score = {name: dict(zip(keys, s)) for name, (s, _) in runs.items()}

    all_q = saved_questions(found)
    vote_groups = [[key(q["i"], n) for n in VOTE_PASSES if key(q["i"], n) in score[COMBINED]] for q in all_q]
    signal = {name: within_question_auc(s, right, vote_groups) for name, s in score.items()}
    print("\nRanking a right reply above a wrong one to the same question (0.5 = no help, 1 = perfect):")
    for name, value in signal.items():
        print(f"  {name:55} {value}")

    def point(i, s):
        """Right or wrong, after a vote where each reply counts exp(its score). s=None: plain majority vote."""
        records = [found[n][i] for n in VOTE_PASSES]
        if s is None:
            return right[key(i, VOTE_PASSES[weighted_vote(records, [1.0] * len(records))])]
        values = [s.get(key(i, n), -np.inf) for n in VOTE_PASSES]  # replies without an answer get no weight
        top = max(values)
        weights = [float(np.exp(v - top)) if np.isfinite(v) else 0.0 for v in values]
        return right[key(i, VOTE_PASSES[weighted_vote(records, weights)])]

    points = {BASELINE: {q["i"]: right[key(q["i"], "original")] for q in all_q},
              MAJORITY: {q["i"]: point(q["i"], None) for q in all_q}}
    for name in runs:
        points[name] = {q["i"]: point(q["i"], score[name]) for q in all_q}
    points[CEILING] = {q["i"]: max(right[key(q["i"], n)] for n in VOTE_PASSES) for q in all_q}

    mixed = {q["i"] for q in all_q if q["group"] == "add-sub"}
    results, main = {}, {}
    for split, keep in (("all 1000", lambda i: True), ("test 800", lambda i: i % 5 != 0)):
        ids = [q["i"] for q in all_q if keep(q["i"])]
        results[split] = compare(points, ids, mixed)
        main[split] = {}
        for against in (HIDDEN_ONLY, CHEAP):  # the comparisons decided before running
            better = sum(points[COMBINED][i] > points[against][i] for i in ids)
            worse = sum(points[COMBINED][i] < points[against][i] for i in ids)
            main[split][f"Combined vs {against}"] = f"+{better} -{worse} p {sign_test(better, worse):.4f}"
        print(f"\n{split} questions:")
        for row in results[split]:
            print("  " + " | ".join(f"{k} {v}" for k, v in row.items()))
        for name, value in main[split].items():
            print(f"  {name}: {value}")

    stability = [percent([point(q["i"], dict(zip(keys, s))) for q in all_q]) for s in runs[COMBINED][1]]
    print(f"\n{COMBINED} on all 1000 questions, each fold split alone: {stability}")

    data = {"run": RUN, "replies": len(keys), "signal (within-question AUC)": signal,
            "main comparison (sign test)": main, "results": results, "fold splits alone (combined)": stability}
    (RESULTS / "combine.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    with (RESULTS / "combine.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["questions"] + list(results["all 1000"][2]))
        writer.writeheader()
        for split, rows in results.items():
            writer.writerows({"questions": split, **row} for row in rows)
    print(f"\nSaved combine.json and combine.csv in {RESULTS}")
