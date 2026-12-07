"""What is run, with which prompts, on which questions, and how it is judged. Read this file first.

Fixed before any reply was generated (2026-12-07). Do not change after seeing results.

Question asked: can Reason-RFT 2B use correct facts about a diagram's structure (right angles, parallels, which label
belongs to which segment or angle)? This decides whether a diagram parser (PGDPNet) is worth the effort.
"""
import json
import os
from functools import lru_cache
from pathlib import Path

from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("FACTS_OUT", OUT.parent / "facts_out")).resolve()

RUN = "SP-2B-RFT-DS"  # Structure Perception, 2B Reason-RFT, Geometry3K (800 questions)
BASELINE_FILE = ROOT / "reason_rft_out" / "preds" / f"{RUN}.jsonl"  # the reproduction's single answer (T=0.1)

# The 214 of the 800 questions whose diagram is in the official Geometry3K test split (matched by image hash, 108
# diagrams). Only for those does Inter-GPS publish parser output, and its parser never saw them in training.
# g3k_facts.json: {"items": {question number: Geometry3K id}, "annotated": {...}, "parser": {...}}
FACTS_FILE = Path(__file__).resolve().parent / "g3k_facts.json"

# ---------------------------------------------------------------- prompt
# Reason-RFT with the authors' own prompt (COT_GEOMETRY_QUESTION_PROMPT, filled in by reason_rft.questions), with the
# facts put in front of the question. Same wording for both kinds of facts, so only the facts differ.
FACTS_PREFIX = ("Facts about the diagram (points without a label in the picture have been given names):\n{Facts}\n\n")
MAX_FACTS_CHARS = 1500

# ---------------------------------------------------------------- passes
# Pass name: (facts used, temperature, seed). Same sampling settings as the reproduction (T=0.1).
#   none       the original question (a fresh single answer in the same session, as a control)
#   annotated  facts from the hand annotation of Geometry3K (diagnostic ceiling: what perfect reading would give;
#              not a method)
#   parser     facts from the Inter-GPS automatic diagram parser (what an imperfect real parser gives)
PASSES = {
    "plain": ("none", 0.1, 0),
    "gold": ("annotated", 0.1, 0),
    "pred": ("parser", 0.1, 0),
}

# ---------------------------------------------------------------- reading the result (decided in advance)
# Main comparison: gold against plain, overall score on the 214 questions, two-sided sign test.
#   gold - plain >= 10 points: Reason-RFT can use structure facts; running PGDPNet on all 800 is worth it.
#   gold - plain <  5 points:  it cannot use them well enough; stop the parser line for this task.
#   in between: report it and decide with the user.
# Also reported, not decided in advance: pred against plain, the reproduction's answer against plain (a check that
# the fresh run matches), multiple choice / free answer, and checks on the facts.
GO_ON = 10.0
STOP = 5.0


@lru_cache(maxsize=1)
def facts_data():
    return json.loads(FACTS_FILE.read_text(encoding="utf-8"))


def in_split(i, split):
    """g3k: the 214 questions with Geometry3K test diagrams. smoke: the first 8 of them, to check the format."""
    items = facts_data()["items"]
    if str(i) not in items:
        return False
    if split == "smoke":
        return i in sorted(map(int, items))[:8]
    return split == "g3k"
