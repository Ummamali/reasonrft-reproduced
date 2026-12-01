"""Score the answers of one run. The three paper tasks use the authors' own scoring functions."""
import importlib.util
from collections import defaultdict

from .config import AUTHORS, CORE
from .general import score_general


def score_run(job, benchmark, questions, preds):
    """Returns (scores in percent, checks that help spot problems)."""
    if job["stage"] == "core":
        scores = core_scores(benchmark, questions, preds)
    else:
        points = [score_general(q, preds[q["i"]]["pred"]) for q in questions]
        scores = {"Overall": percent(points)}
    return scores, make_checks(job, questions, preds)


def core_scores(benchmark, questions, preds):
    """Overall score, and one score per question type."""
    scorer = author_scorer(benchmark)
    points, by_type = [], defaultdict(list)
    for q in questions:
        point = scorer(preds[q["i"]]["pred"], q["answer"])
        points.append(point)
        by_type[q["group"]].append(point)

    scores = {"Overall": percent(points)}
    for kind, values in by_type.items():
        scores[kind] = percent(values)
    if benchmark == "VC-DS":  # DS-M = mixed add-and-subtract questions, DS-D = the rest
        rest = [p for q, p in zip(questions, points) if q["group"] != "add-sub"]
        scores["DS-D"] = percent(rest)
        scores["DS-M"] = percent(by_type["add-sub"])
    return scores


def author_scorer(benchmark):
    """The authors' function for a benchmark. It takes (model output, correct answer)."""
    spec = importlib.util.spec_from_file_location("author_scoring", AUTHORS / "scoring.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, CORE[benchmark]["scorer"])


def percent(values):
    return round(100 * sum(values) / len(values), 2) if values else None


def make_checks(job, questions, preds):
    answers = [preds[q["i"]] for q in questions]
    no_tag = sum("<answer>" not in a["pred"] for a in answers)
    return {
        "n": len(questions),
        "empty": sum(not a["pred"].strip() for a in answers),
        "cut_off": sum(a.get("finish") == "length" for a in answers),  # hit the token limit
        "no_answer_tag": 0 if job["method"] == "ZS" else no_tag,  # the base model is not asked for tags
    }
