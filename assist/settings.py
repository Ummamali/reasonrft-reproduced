"""What is run, with which prompts, on which questions, and how it is judged. Read this file first.

Fixed before any reply was generated (2026-12-07). Do not change after seeing results.

Two ways of helping Reason-RFT 2B on Structure Perception (SP-2B-RFT-DS, Geometry3K, 35.5), tested on one pilot:
  Theorem cards  short textbook facts, chosen from the question text, in front of the question (cards.py)
  PRM pick       8 answers at T=0.7; a separately trained process reward model (Qwen-VL-PRM-3B) checks every step
                 of each and the best-rated answer is kept
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("ASSIST_OUT", OUT.parent / "assist_out")).resolve()

# The pilot and test were on SP-2B-RFT-DS. Other runs (set ASSIST_RUN in the notebook) use the PRM method frozen from
# that pilot (OTHER_RUN_METHOD) on all their questions (split "all"): no pilot, nothing chosen again.
RUN = os.environ.get("ASSIST_RUN", "SP-2B-RFT-DS")
BASELINE_FILE = ROOT / "reason_rft_out" / "preds" / f"{RUN}.jsonl"  # the reproduction's single answer (T=0.1)

# ---------------------------------------------------------------- Reason-RFT passes
# Pass name: (prompt, temperature, seed). The authors' prompt (COT_GEOMETRY_QUESTION_PROMPT); "cards" puts the
# chosen cards in front of it and is asked only where a card fits (elsewhere its answer is the plain answer).
SAMPLES = [f"s{k}" for k in range(8)]
PASSES = {"plain": ("plain", 0.1, 0), "cards": ("cards", 0.1, 0)}
PASSES.update({name: ("plain", 0.7, k) for k, name in enumerate(SAMPLES)})
SMOKE_PASSES = ["plain", "cards", "s0", "s1"]

# ---------------------------------------------------------------- the process reward model
# Qwen-VL-PRM-3B (arXiv 2509.23250; Qwen2.5-VL-3B fine-tuned on VL-PRM300K, whose sources are RAVEN, AI2D, DVQA,
# VQAv2, CLEVR-Math and InfoVQA: no Geometry3K). Used as its authors do (github.com/theogbrand/vlprm,
# eval/tts_eval/reward_guided_search/VisualPRMv2.py at commit 9607150): their system prompt, the image and
# "### Question:\n...\n\n### Solution Process:\n<step 1>" as the first user turn, each later step as a user turn,
# each step judged by the next assistant token, "+" (correct so far) or "-". The probability of "+" against "-" is
# the step score. Steps already judged are given a "+" turn, as in their code, so one forward pass scores all steps.
PRM = "ob11/Qwen-VL-PRM-3B"
PRM_REPO_COMMIT = "9607150b255106d05cde85d19c942edc886d7bee"
PRM_SYSTEM = """**You are a process supervision model for visual reasoning tasks. You will receive an image and an image-based problem statement, followed by solution steps to evaluate.**

First round: problem statement and first solution step.
Subsequent rounds: one new step per round.

Assess the cumulative correctness of the entire solution up to each step.

## Evaluation Criteria:

1. **Visual Accuracy**: Are visual elements from the image correctly identified (shapes, colors, positions, quantities, spatial relationships)?

2. **Logical Validity**: Do all inferences and calculations follow correctly from the image and previous steps?

## Response:
- **"+"** if correct up to this step
- **"-"** if any error exists up to this step

Only respond with "+" or "-". No explanations.

An error in any step invalidates all subsequent steps."""
PRM_MIN_PIXELS, PRM_MAX_PIXELS = 256 * 28 * 28, 1280 * 28 * 28  # as in their code
# T4 has no bfloat16. The smoke test stops if any score is not a number; then set PRM_DTYPE=float32 in the notebook's
# Settings cell (the model is then split over both GPUs and one worker scores everything). Format only, not results.
PRM_DTYPE = os.environ.get("PRM_DTYPE", "float16")
# Reason-RFT writes its reasoning as one paragraph. Steps: its lines, or else its sentences, merged evenly into at
# most MAX_STEPS steps; the final answer is the last step ("Final answer: ...").
MAX_STEPS = 8

# ---------------------------------------------------------------- reading the result (decided in advance)
# Questions: smoke = 8 (i % 100 == 0), format check only. pilot = every 4th question (200), in two halves:
#   choose (i % 8 == 0, 100) picks how the PRM scores are used, from PRM_CANDIDATES (best overall score; ties go to
#   the earlier one). score (i % 8 == 4, 100) scores that choice once. The other 600 are not run without asking.
PRM_CANDIDATES = [
    "PRM pick (lowest step score)",
    "PRM pick (mean step score)",
    "PRM pick (last step score)",
    "PRM pick (product of step scores)",
    "PRM-weighted vote (lowest step score)",
]
# PRM, main comparison: the chosen PRM method against the vote of 8 and against the single answer, overall, on the
#   score half. Go on (ask before the other 600) only if it scores higher than both. Sign tests are reported.
# Cards, main comparison: cards against the plain answer (both T=0.1, same session) on all 200 (no choice is made).
#   Go on (ask before the other 600) only if cards - plain >= CARDS_GO_ON points. The 106 questions that get a card
#   are reported separately.
CARDS_GO_ON = 3.0

# ---------------------------------------------------------------- test split (fixed 2026-12-07, after the pilot, before
# any test reply was generated). The pilot passed the PRM rule (score half: 48 vs vote 37 vs single 35); the cards
# failed theirs and are not run on the test split. test = the other 600 questions (i % 4 != 0). Only the 8 sampled
# answers are generated. The PRM method is the one chosen on the pilot's choose half (choice.json: product of step
# scores), nothing is chosen again.
# Main comparison: PRM pick against the majority vote of the same 8 answers, overall on the 600, two-sided sign test.
# It is confirmed if PRM pick scores higher and p < 0.05. Also reported: against the single answer, choice / free
# answer, the ceiling and the separation (AUC).
TEST_PASSES = SAMPLES

# ---------------------------------------------------------------- other runs (fixed 2026-12-07, before any reply of
# those runs was generated). Split "all": every question; only the 8 sampled answers, then the PRM. Method: the one the
# SP-2B-RFT-DS pilot chose. Main comparison: PRM pick against the vote of 8, overall, sign test; also against the
# single answer (the reproduction's answer of that run).
OTHER_RUN_METHOD = "PRM pick (product of step scores)"


def in_split(i, split):
    if split == "smoke":
        return i % 100 == 0
    if split == "pilot":
        return i % 4 == 0
    if split == "choose":
        return i % 8 == 0
    if split == "score":
        return i % 8 == 4
    if split == "test":
        return i % 4 != 0
    if split == "all":
        return True
    raise ValueError(split)


def passes_for(split):
    if split == "smoke":
        return SMOKE_PASSES if RUN == "SP-2B-RFT-DS" else SAMPLES[:2]
    if split == "all":
        return SAMPLES
    return TEST_PASSES if split == "test" else list(PASSES)
