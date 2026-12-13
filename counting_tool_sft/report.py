"""Score completed predictions with the authors' Visual Counting scorer."""

import argparse
import csv
import json
from math import comb
from pathlib import Path
from statistics import mean

from counting.settings import in_split
from reason_rft.questions import core_rows
from reason_rft.scoring import author_scorer
from .protocol import ARMS, PRIMARY_ARMS


def paired(policy, baseline):
    wins = sum(a and not b for a, b in zip(policy, baseline))
    losses = sum(b and not a for a, b in zip(policy, baseline))
    n = wins + losses
    p = min(1, 2 * sum(comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n)
    return {"delta_pp": 100 * (mean(policy) - mean(baseline)), "wins": wins, "losses": losses, "p": p}


def report(output, arms=ARMS):
    evaluation = output / "evaluation"
    evaluation.mkdir(parents=True, exist_ok=True)
    benchmark = core_rows("VC-DS")
    indices = [i for i in range(len(benchmark)) if in_split(i, "test")]
    found = {}
    for arm in arms:
        found[arm] = {}
        for rank in range(2):
            path = evaluation / f"{arm}-{rank}.jsonl"
            if not path.exists():
                continue
            lines = path.read_bytes().splitlines(keepends=True)
            for line in lines:
                if line.endswith(b"\n"):
                    case = json.loads(line)
                    i = case["i"]
                    if i not in indices[rank::2] or i in found[arm] or case["id"] != benchmark[i]["id"]:
                        raise ValueError(f"Unexpected prediction at index {i} in {path}")
                    found[arm][i] = case
    coverage = {name: len(cases) for name, cases in found.items()}
    if any(n != len(indices) for n in coverage.values()):
        print(f"Incomplete evaluation. Resume before interpreting results. Coverage: {coverage}")
        (evaluation / "progress.json").write_text(json.dumps(coverage, indent=2))
        return
    manifests = [json.loads((evaluation / f"config-{rank}.json").read_text()) for rank in range(2)]
    if manifests[0] != manifests[1]:
        raise ValueError("Evaluation shards used different configurations.")
    if manifests[0].get("arms", list(ARMS)) != list(arms):
        raise ValueError("Requested report does not match the methods used for evaluation.")
    scorer = author_scorer("VC-DS")
    graded = {arm: [scorer(cases[i]["pred"], benchmark[i]["answer"]) for i in indices]
              for arm, cases in found.items()}
    if any(score not in (0, 1) for scores in graded.values() for score in scores):
        raise ValueError("Expected binary scores on Visual Counting.")
    groups = {i: "DS-M" if found["vanilla"][i]["group"] == "add-sub" else "DS-D" for i in indices}
    stats = {}
    for arm, cases in found.items():
        stats[arm] = {
            "accuracy_pct": 100 * mean(graded[arm]),
            "accuracy_pct_by_group": {group: 100 * mean(score for i, score in zip(indices, graded[arm])
                                                       if groups[i] == group) for group in sorted(set(groups.values()))},
            "tool_attempt_rate": mean(cases[i]["tool_attempt"] for i in indices),
            "tool_execution_rate": mean(cases[i]["tool_executed"] for i in indices),
            "invalid_tool_protocol_rate": None if arm == "vanilla" else mean(
                cases[i]["route"] == "invalid" for i in indices
            ),
            "avg_generated_tokens": mean(cases[i]["generated_tokens"] for i in indices),
            "one_model_completion_per_question": True,
        }
    comparisons = {arm: paired(graded["policy"], graded[arm]) for arm in arms if arm != "policy"}
    steps = [meta["steps"] for meta in manifests[0]["adapters"].values()]
    summary = {
        "split": "VC-2B-RFT-DS historical test (i % 5 != 0)", "n": len(indices), "config": manifests[0],
        "scores": stats, "policy_vs": comparisons,
        "primary_success": comparisons["vanilla"]["delta_pp"] >= 3 - 1e-9 and comparisons["vanilla"]["p"] < 0.05,
    }
    if len(steps) > 1:
        summary["sft_steps_matched"] = len(set(steps)) == 1
    (evaluation / "progress.json").unlink(missing_ok=True)
    (evaluation / "summary.json").write_text(json.dumps(summary, indent=2))
    with (evaluation / "scores.csv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(["i", "id", "group", "gold", *arms])
        for offset, i in enumerate(indices):
            writer.writerow([i, benchmark[i]["id"], groups[i], benchmark[i]["answer"],
                             *[graded[arm][offset] for arm in arms]])
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--primary-only", action="store_true")
    args = cli.parse_args()
    report(args.output, PRIMARY_ARMS if args.primary_only else ARMS)
