"""What is run and how the questions are split. Read this file first.

Fixed before any count was generated. Do not change after seeing results.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RUN = "VC-2B-RFT-DS"  # same model and questions as improvement/, verifier/ and inventory/
SAVED = ROOT / "improvement" / "improvement_out" / RUN  # the replies the earlier methods vote on
SAVED_VOTE = ["high0", "high1", "high2", "high3", "high4"]
RESULTS = Path(os.environ.get("COUNTING_OUT", OUT.parent / "counting_out")).resolve()
COUNTS = RESULTS / RUN

# One pass = every counting question asked once. Pass name: (temperature, seed). Same sampling as the saved replies.
# Each counting question ('How many large buses are there?') is put into the authors' own prompt, like any VC question.
PASSES = {"c0": (0.7, 0), "c1": (0.7, 1), "c2": (0.7, 2), "c3": (0.7, 3), "c4": (0.7, 4)}
SMOKE_PASSES = ["c0", "c1"]

# The ways of combining that the pilot chooses from (names as in report.py). The one with the best overall score on
# the 200 pilot questions is the final method; ties go to the earlier one. It is then run once on the 800 test questions.
CANDIDATES = [
    "Counts + program, vote of 5",
    "Each count voted over 5, then program",
    "Program on 2-step questions, saved vote on 1-step",
    "Program answers + saved answers, vote of 10",
]


def in_split(i, split):
    """Same split as improvement/. smoke: 8 pilot questions, to check the format. pilot: every 5th question (200),
    to choose the final method. test: the other 800, run once for the final numbers."""
    if split == "smoke":
        return i % 125 == 0
    if split == "pilot":
        return i % 5 == 0
    return i % 5 != 0
