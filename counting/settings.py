"""What is run and how the questions are split. Read this file first.

Fixed before any count was generated. Do not change after seeing results.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("COUNTING_OUT", OUT.parent / "counting_out")).resolve()

# ---------------------------------------------------------------- runs
# VC-2B-RFT-DS was the first run: a pilot of 200 questions chose the way of combining, then 800 test questions.
# The other Reason-RFT Visual Counting runs use the way of combining chosen there, fixed in advance (FINAL), and run
# once on all 1000 questions: nothing is chosen on them, so every question is a test question.
FIRST_RUN = "VC-2B-RFT-DS"
RUNS = ["VC-2B-RFT-DS", "VC-2B-RFT-ID", "VC-7B-RFT-DS", "VC-7B-RFT-ID"]
FINAL = "Program answers + saved answers, vote of 10"  # the choice of the VC-2B-RFT-DS pilot (counting_out/choice.json)


def counts_folder(run):
    return RESULTS / run


def answers_folder(run):
    """The 5 answers at T=0.7 that are voted on. VC-2B-RFT-DS reuses those of improvement/, kept in the repository."""
    return ROOT / "improvement" / "improvement_out" / run if run == FIRST_RUN else RESULTS / run


def baseline_file(run):
    """The single answer (T=0.1). VC-2B-RFT-DS: the one of improvement/. The others: the reproduction's own answer,
    the number shown in the tracker, kept in the repository."""
    if run == FIRST_RUN:
        return answers_folder(run) / "original.jsonl"
    return ROOT / "reason_rft_out" / "preds" / f"{run}.jsonl"


# ---------------------------------------------------------------- passes
# One pass = every question asked once. Pass name: (temperature, seed).
# Answers to the original question, same sampling as improvement/ (only made here for runs other than the first).
ANSWER_PASSES = {"high0": (0.7, 0), "high1": (0.7, 1), "high2": (0.7, 2), "high3": (0.7, 3), "high4": (0.7, 4)}
SAVED_VOTE = list(ANSWER_PASSES)
# Counting questions ('How many large buses are there?'), each put into the authors' own prompt, like any VC question.
PASSES = {"c0": (0.7, 0), "c1": (0.7, 1), "c2": (0.7, 2), "c3": (0.7, 3), "c4": (0.7, 4)}
SMOKE_PASSES = ["c0", "c1"]

# The ways of combining that the VC-2B-RFT-DS pilot chose from (names as in report.py). The one with the best overall
# score on its 200 pilot questions is the final method; ties go to the earlier one.
CANDIDATES = [
    "Counts + program, vote of 5",
    "Each count voted over 5, then program",
    "Program on 2-step questions, saved vote on 1-step",
    "Program answers + saved answers, vote of 10",
]


def splits_for(run):
    return ["smoke", "pilot", "test"] if run == FIRST_RUN else ["smoke", "all"]


def in_split(i, split):
    """smoke: 8 questions, to check the format. pilot: every 5th question (200), the same as improvement/.
    test: the other 800. all: all 1000, for runs whose method was fixed in advance."""
    if split == "smoke":
        return i % 125 == 0
    if split == "pilot":
        return i % 5 == 0
    if split == "all":
        return True
    return i % 5 != 0
