"""Score summaries and result bundles shared between all runs."""
import csv
import json
from collections import Counter
from math import comb
from zipfile import ZIP_DEFLATED, ZipFile

from .settings import ARMS, BASELINES, CONTROLS, METHODS, MIN_GAIN_PP

def accuracy(cases):
    if not cases:
        return None
    return {method: 100 * sum(case["correct"][method] for case in cases) / len(cases) for method in METHODS}

def paired(cases, other):
    wins = sum(case["correct"]["prm_fallback"] and not case["correct"][other] for case in cases)
    losses = sum(case["correct"][other] and not case["correct"]["prm_fallback"] for case in cases)
    total = wins + losses
    p = min(1.0, 2 * sum(comb(total, k) for k in range(min(wins, losses) + 1)) / 2**total)
    return {"wins": wins, "losses": losses, "p": p}

def call_totals(cases, arm):
    replies = [case["responses"][arm] for case in cases if case["responses"][arm] is not None]
    current = [r for r in replies if not r.get("reused_from") and not r.get("reused_pilot")]
    return {"calls": len(replies), "reused_calls": len(replies) - len(current),
            "output_tokens": sum(r["output_tokens"] for r in replies),
            "generation_seconds": sum(r["seconds"] for r in current),
            "calls_by_gpu": dict(Counter(str(r.get("gpu_index", 0)) for r in current)),
            "batch_sizes": dict(Counter(str(r.get("batch_size", 1)) for r in current))}

def summarize(cases):
    scores = accuracy(cases)
    if scores is None:
        raise ValueError("No questions available for this report.")
    rft = max(BASELINES, key=scores.get)
    qwen = max(CONTROLS, key=scores.get)
    valid = [case for case in cases if case["direct_state"] == "valid"]
    retry_valid_accuracy = {}
    for method, state in (("qwen_retry", "retry_state"), ("qwen_compact_retry", "compact_state")):
        usable = [case for case in cases if case["direct_state"] == "valid" or case[state] == "valid"]
        retry_valid_accuracy[method] = accuracy(usable)[method] if usable else None
    return {
        "questions": len(cases), "accuracy_pct": scores,
        "by_type_pct": {g: accuracy([c for c in cases if c["group"] == g]) for g in ("choice", "non-choice")},
        "paired_prm_fallback": {m: paired(cases, m) for m in BASELINES + CONTROLS + ("vote_fallback",)},
        "strongest_reason_rft": rft, "strongest_qwen_only": qwen,
        "meets_3pp_margin": all(scores["prm_fallback"] - scores[m] + 1e-9 >= MIN_GAIN_PP for m in (rft, qwen)),
        "direct_valid_accuracy_pct": accuracy(valid)["direct"] if valid else None,
        "qwen_only_valid_accuracy_pct": retry_valid_accuracy,
        "answer_states": {arm: dict(Counter(c[arm + "_state"] for c in cases)) for arm in ARMS},
        "successful_prm_fallback_by_reason": dict(Counter(
            c["direct_state"] for c in cases if c["direct_state"] != "valid" and c["correct"]["prm_fallback"]
        )),
        "direct_correct_outside_pool": sum(c["correct"]["direct"] and not c["correct"]["pool_oracle"] for c in cases),
        "helper_generation": {arm: call_totals(cases, arm) for arm in ARMS},
    }

def write_report(target, cases, summary):
    target.mkdir(exist_ok=True)
    (target / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    with (target / "cases.jsonl").open("w", encoding="utf-8") as stream:
        for case in cases:
            stream.write(json.dumps(case, ensure_ascii=False) + "\n")
    fields = ["split", "i", "id", "group", "previous_pilot_diagram", "gold", "vote", "prm",
              "direct", "direct_state", "retry", "retry_state", "compact", "compact_state"]
    with (target / "scores.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields + [m + "_correct" for m in METHODS], extrasaction="ignore")
        writer.writeheader()
        for case in cases:
            writer.writerow({**case, **{m + "_correct": score for m, score in case["correct"].items()}})

def publish_zip(path, members):
    temporary = path.with_suffix(".tmp")
    with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as archive:
        for member in members:
            archive.write(member, member.name)
    temporary.replace(path)
