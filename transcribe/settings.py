"""What is run, with which prompts, and how the questions are split. Read this file first.

Fixed before any reply was generated. Do not change after seeing results.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("TRANSCRIBE_OUT", OUT.parent / "transcribe_base_out")).resolve()

RUN = "SP-2B-RFT-DS"  # Structure Perception, 2B Reason-RFT, Geometry3K (800 questions)
BASELINE_FILE = ROOT / "reason_rft_out" / "preds" / f"{RUN}.jsonl"  # the reproduction's single answer (T=0.1)

# Step 1 is done by the base model. Reason-RFT was tried first and failed the smoke test (2026-12-07): asked only to
# list the diagram, it opened <diagram> and solved the question in one paragraph. Its replies are not reused.
TRANSCRIBER = "Qwen/Qwen2-VL-2B-Instruct"

# ---------------------------------------------------------------- prompts
# Step 1: the base model only lists what is written or marked in the diagram. The question is shown so it knows what
# matters, without the options, and it is told not to answer it.
TRANSCRIBE_PROMPT = """Look carefully at the geometry diagram. Do not solve anything yet. List everything that is written or marked in the diagram, one fact per line:
- the names of the points;
- every number or expression written in the diagram, and the side, angle or arc it belongs to (for example "side AB = 12", "angle ABC = (3x - 11) degrees", "arc PQ = 70 degrees");
- small numbers that are only names of angles (for example "1 marks angle 1, it is a name, not a size");
- marks: right angles, parallel arrows, ticks for equal sides, arcs for equal angles, tangent lines, centres of circles.
The question about this diagram is: {Question}
Do not answer the question. Write only the list, inside <diagram> </diagram> tags."""

# Step 2: Reason-RFT, with the authors' own prompt (COT_GEOMETRY_QUESTION_PROMPT, filled in by reason_rft.questions), with the list
# put in front of the question. The image is shown again.
FACTS_PREFIX = "Facts read from the diagram (check them against the image):\n{Facts}\n\n"
MAX_FACTS_CHARS = 1500  # a looping list is cut here

# ---------------------------------------------------------------- passes
# One pass = every question asked once. Pass name: (kind, temperature, seed, transcription pass it uses).
#   plain       the original question with the authors' prompt (same as the reproduction, but sampled)
#   transcribe  step 1                       solve   step 2, using the list of the named transcription pass
PASSES = {
    "high0": ("plain", 0.7, 0, None), "high1": ("plain", 0.7, 1, None), "high2": ("plain", 0.7, 2, None),
    "high3": ("plain", 0.7, 3, None), "high4": ("plain", 0.7, 4, None),
    "tlow": ("transcribe", 0.1, 0, None), "slow": ("solve", 0.1, 0, "tlow"),
    "t0": ("transcribe", 0.7, 0, None), "t1": ("transcribe", 0.7, 1, None), "t2": ("transcribe", 0.7, 2, None),
    "t3": ("transcribe", 0.7, 3, None), "t4": ("transcribe", 0.7, 4, None),
    "s0": ("solve", 0.7, 0, "t0"), "s1": ("solve", 0.7, 1, "t1"), "s2": ("solve", 0.7, 2, "t2"),
    "s3": ("solve", 0.7, 3, "t3"), "s4": ("solve", 0.7, 4, "t4"),
}
PLAIN = ["high0", "high1", "high2", "high3", "high4"]
SOLVED = ["s0", "s1", "s2", "s3", "s4"]
SMOKE_PASSES = ["high0", "tlow", "slow", "t0", "s0"]

# The ways of combining that the choose half picks from (names as in report.py). The best overall score on the
# choose half is the final method; ties go to the earlier one.
CANDIDATES = [
    "Transcribe, then solve (T=0.1)",
    "Transcribe, then solve, vote of 5",
    "Transcribe, then solve, vote of 5, guesses count half",
    "Transcribe, then solve + plain answers, vote of 10",
]


def passes_for(split):
    return SMOKE_PASSES if split == "smoke" else list(PASSES)


def in_split(i, split):
    """smoke: 8 questions, to check the format. pilot: every 4th question (200), in two halves:
    choose (i % 8 == 0, 100 questions) picks the final method, score (i % 8 == 4, 100) scores it once.
    test: the other 600, not run without asking first."""
    if split == "smoke":
        return i % 100 == 0
    if split == "pilot":
        return i % 4 == 0
    if split == "choose":
        return i % 8 == 0
    if split == "score":
        return i % 8 == 4
    return i % 4 != 0  # test
