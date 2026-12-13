"""Replay the saved numeric outputs against the historical vote and PRM grades."""

import hashlib
import json
from fractions import Fraction
from math import comb
from pathlib import Path


EQUATION_PILOT = Path(__file__).resolve().parents[2] / "equation_check"


def diagram_hash(case):
    image = EQUATION_PILOT / "diagrams" / Path(case["image"]).name
    return hashlib.sha256(image.read_bytes()).digest()


def numeric_grade(case, arm, require_unique_option=False):
    """Return an exact-match grade, or None if the saved value cannot be used."""
    value = case[f"{arm}_value"]
    if value is None:
        return None
    answer = Fraction(value)
    if case["group"] == "choice":
        options = case["options"]
        if case["gold"] not in options:
            return None
        if require_unique_option:
            matches = sum(Fraction(option) == answer for option in options.values())
            if matches != 1:
                return None
        return answer == Fraction(options[case["gold"]])
    return answer == Fraction(case["gold"])


def sign_test(wins, losses):
    total = wins + losses
    return min(1.0, 2 * sum(comb(total, k) for k in range(min(wins, losses) + 1)) / 2**total)


def report(cases):
    print(f"{len(cases)} questions")
    for arm in ("geometry", "direct"):
        raw = [numeric_grade(case, arm) for case in cases]
        capped = sum(case["responses"][arm]["output_tokens"] >= 256 for case in cases)
        exact = sum(grade is True for grade in raw)
        comparable = sum(grade is not None for grade in raw)
        print(f"  {arm}: {exact}/{comparable} exact; {capped} at cap")

    print("  direct replay: require a unique numeric option on choice questions")
    grades = [numeric_grade(case, "direct", require_unique_option=True) for case in cases]
    standalone = sum(grade is True for grade in grades)
    accepted = sum(grade is not None for grade in grades)
    prm_rescues = [
        case for case, grade in zip(cases, grades)
        if grade is None and case["correct"]["prm"]
    ]
    capped_rescues = sum(case["responses"]["direct"]["output_tokens"] >= 256 for case in prm_rescues)
    print(f"    standalone: {standalone}/{len(cases)}, {accepted} accepted")
    print(f"    PRM rescues on unusable direct output: {len(prm_rescues)}, {capped_rescues} at cap")
    prm_only = sum(case["correct"]["prm"] and not case["correct"]["vote"] for case in prm_rescues)
    vote_only = sum(
        grade is None and case["correct"]["vote"] and not case["correct"]["prm"]
        for case, grade in zip(cases, grades)
    )
    print(
        f"    PRM fallback vs vote fallback: +{prm_only}/-{vote_only}, "
        f"p={sign_test(prm_only, vote_only):.4g}"
    )
    for support_floor in (0, 1, 2):
        for fallback in ("vote", "prm"):
            wins = losses = wins_outside_pool = correct = 0
            for case, override in zip(cases, grades):
                baseline = case["correct"][fallback]
                if override is None or case["support"].get(case["direct_value"], 0) < support_floor:
                    correct += baseline
                    continue
                correct += override
                win = override and not baseline
                wins += win
                losses += baseline and not override
                wins_outside_pool += win and not case["correct"]["pool_oracle"]
            print(
                f"    support >= {support_floor}, {fallback}: {correct}/{len(cases)}, "
                f"+{wins}/-{losses}, p={sign_test(wins, losses):.4g}, "
                f"{wins_outside_pool} wins outside pool"
            )


def main():
    with (EQUATION_PILOT / "cases.jsonl").open(encoding="utf-8") as stream:
        cases = [(case, diagram_hash(case)) for case in map(json.loads, stream)]
    choose_hashes = {digest for case, digest in cases if case["split"] == "choose"}
    score = [(case, digest) for case, digest in cases if case["split"] == "score"]
    print("All pilot questions")
    report([case for case, _ in cases])
    print("Historical score half")
    report([case for case, _ in score])
    print("Historical score half with diagrams absent from choose")
    report([case for case, digest in score if digest not in choose_hashes])


if __name__ == "__main__":
    main()
