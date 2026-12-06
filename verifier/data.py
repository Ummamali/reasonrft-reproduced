"""The saved answers, whether each one is right, and the ceiling: how often at least one of the 5 is right."""
import json

from improvement.report import final_answer
from improvement.settings import find_run
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions
from reason_rft.config import ROOT
from reason_rft.scoring import author_scorer, percent

from .settings import ALL_PASSES, FIRST_RUN, RESULTS, RUN, VOTE_PASSES, reply_file


def questions():
    job, benchmark = find_run(RUN)
    return core_questions(benchmark, job["method"])


def replies():
    """{pass: {question i: saved record}} for the six passes."""
    found = {name: read_predictions(reply_file(name)) for name in ALL_PASSES}
    for name, records in found.items():
        if len(records) != 1000:
            raise SystemExit(f"{name}.jsonl has {len(records)} answers, expected 1000.")
    return found


def answered():
    """Every answer that has an <answer> tag and finished, in a fixed order. Only these get an MLP score."""
    found = replies()
    return [{"i": i, "pass": name, "pred": found[name][i]["pred"], "answer": final_answer(found[name][i])}
            for name in ALL_PASSES for i in sorted(found[name]) if final_answer(found[name][i]) is not None]


def key(i, name):
    return f"{i}:{name}"


def labels():
    """{key: 1 if the answer is right else 0}, scored with the authors' function. Saved after the first time."""
    file = RESULTS / "labels.json"
    if file.exists():
        return json.loads(file.read_text(encoding="utf-8"))
    _, benchmark = find_run(RUN)
    scorer, truth, found = author_scorer(benchmark), {q["i"]: q["answer"] for q in questions()}, replies()
    out = {key(i, name): int(scorer(record["pred"], truth[i]))
           for name in ALL_PASSES for i, record in found[name].items()}
    RESULTS.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(out), encoding="utf-8")
    return out


def ceiling():
    """How much room is there? Scores of the baseline, the vote, and a perfect chooser among the 5 answers."""
    from improvement.report import vote
    right, found = labels(), replies()
    ids = sorted(found[VOTE_PASSES[0]])
    single = [right[key(i, "original")] for i in ids]
    voted = []
    for i in ids:
        chosen = vote([found[name][i] for name in VOTE_PASSES])
        name = next(n for n in VOTE_PASSES if found[n][i] is chosen)
        voted.append(right[key(i, name)])
    oracle = [max(right[key(i, name)] for name in VOTE_PASSES) for i in ids]
    out = {"questions": len(ids), "single answer": percent(single), "majority vote": percent(voted),
           "at least one of 5 right (ceiling)": percent(oracle)}
    print(json.dumps(out, indent=1))
    if RUN != FIRST_RUN:  # the same answers were scored by counting/: the two must agree
        report = ROOT / "counting" / "counting_out" / f"report_{RUN}_all.json"
        rows = {r["method"]: r["Overall"] for r in json.loads(report.read_text(encoding="utf-8"))["results"]["all 1000"]}
        expected = {"single answer": rows["Single answer (baseline)"], "majority vote": rows["Majority vote (5 saved answers)"]}
        if any(abs(out[k] - v) > 1e-9 for k, v in expected.items()):
            raise SystemExit(f"Scores differ from {report.name}: {expected}. Stop and check the saved answers.")
        print(f"Single answer and majority vote match {report.name}.")
    room = out["at least one of 5 right (ceiling)"] - out["majority vote"]
    print(f"Room above the vote: {room:.1f} points." +
          ("  Little room: the MLP cannot gain much here." if room < 5 else "  Enough room to continue."))
    (RESULTS / "ceiling.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
