"""Score all saved answers and write the result files.

results.json  every score              results.csv  paper vs ours (headline numbers)
results.js    read by the tracker page
"""
import csv
import json
import sys

from .config import JOBS, META, OUT, PREDS, TASKS
from .paper import PAPER
from .predictions import read_predictions
from .questions import load_questions
from .scoring import score_run


def write_results():
    if not PREDS.exists():
        sys.exit("No predictions yet.")
    results = collect()
    models = {file.stem: json.loads(file.read_text()) for file in sorted(META.glob("*.json"))}

    text = json.dumps({"results": results, "models": models}, indent=1)
    (OUT / "results.json").write_text(text, encoding="utf-8")

    text = "window.RRFT_RESULTS = " + json.dumps(for_tracker(results), indent=1) + ";\n"
    (OUT / "results.js").write_text(text, encoding="utf-8")

    rows = compare_with_paper(results)
    with (OUT / "results.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["run", "number", "paper", "ours", "diff", "checks"]] + rows)
    print(f"Saved results.json, results.js and results.csv in {OUT}")


def collect():
    """Status and scores for every run that has answers."""
    results = {}
    for job in JOBS.values():
        for run_id, benchmark in job["runs"].items():
            preds = read_predictions(PREDS / f"{run_id}.jsonl")
            if not preds:
                continue
            questions = load_questions(job, benchmark, light=True)
            if any(q["i"] not in preds for q in questions):
                results[run_id] = {"status": "running", "progress": f"{len(preds)}/{len(questions)}"}
            else:
                scores, checks = score_run(job, benchmark, questions, preds)
                results[run_id] = {"status": "done", "scores": scores, "checks": checks}
    return results


def for_tracker(results):
    """General benchmarks are run with three checkpoints, which share one row in the tracker."""
    out = {}
    for run_id, result in results.items():
        name, _, task = run_id.partition("@")
        if not task:
            out[run_id] = {"status": result["status"], "ours": result.get("scores", {})}
            continue
        row = out.setdefault(name, {"status": "running", "ours": {}})
        if result["status"] == "done":
            row["ours"][f"{task} checkpoint"] = result["scores"]["Overall"]
        if len(row["ours"]) == len(TASKS):
            row["status"] = "done"
    return out


def compare_with_paper(results):
    """Print the comparison and return it as table rows."""
    rows = []
    for run_id, result in results.items():
        if result["status"] != "done":
            print(f"{run_id:26} in progress {result['progress']}")
            continue
        paper = PAPER[run_id.partition("@")[0]]
        if isinstance(paper, tuple):
            expected_scores = {"DS-D": paper[0], "DS-M": paper[1]}
        else:
            expected_scores = {"Overall": paper}
        for label, expected in expected_scores.items():
            ours = result["scores"][label]
            rows.append([run_id, label, expected, ours, round(ours - expected, 2), json.dumps(result["checks"])])
            print(f"{run_id:26} {label:8} paper {expected:6.2f}  ours {ours:6.2f}  diff {ours - expected:+6.2f}  {result['checks']}")
    return rows
