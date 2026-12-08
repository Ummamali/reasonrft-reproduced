"""What is run, on which questions, and how it is judged. Read this file first.

Fixed 2026-12-08, before any diagram was read. Do not change after seeing results.

Measure the drawing (Structure Perception, SP-2B-RFT-DS, Geometry3K):
  The PRM pick failed because its judge reads only the text: it approves wrong final answers (final-step score > 0.9
  in 80-98% of its wrong picks) and knows less than the plain vote. Geometry3K diagrams are drawn to scale: with the
  Inter-GPS hand-annotated points, labelled angles match their drawn size (median error 0.5 degrees, 94% within 10)
  and labelled lengths match within 20% in 78% of cases. So a candidate answer can be checked against the picture,
  independently of how Reason-RFT read it.

  1. A separate VLM (READER) reads each diagram once: where every lettered point is, and which number or expression is
     written on which angle or segment.
  2. A program measures the drawing: angles from the point positions; lengths from the point positions and a scale
     taken from the labelled lengths.
  3. For each distinct answer among Reason-RFT's 8 saved replies (assist/assist_out/SP-2B-RFT-DS, T=0.7), the program
     checks whether the drawing agrees with it (the asked angle or length, or every label that contains the asked
     variable, evaluated at that answer). Replies whose answer the drawing contradicts are dropped from the vote.
     Questions the program cannot measure keep the plain vote.

No Reason-RFT reply is generated: the 8 replies of the PRM work are reused, so the vote is the same as there.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("MEASURE_OUT", OUT.parent / "measure_out")).resolve()
RUN = "SP-2B-RFT-DS"
REPLIES = ROOT / "assist" / "assist_out" / RUN  # s0..s7 .part*.jsonl, the 8 answers at T=0.7
SAMPLES = [f"s{k}" for k in range(8)]
BASELINE_FILE = ROOT / "reason_rft_out" / "preds" / f"{RUN}.jsonl"  # the reproduction's single answer (T=0.1)
ASSIST_PILOT = ROOT / "assist" / "assist_out" / "report_pilot.json"  # same single answer and vote: a check
FACTS = ROOT / "facts" / "g3k_facts.json"  # Inter-GPS points and facts for the 214 official-test questions

# ---------------------------------------------------------------- the diagram reader
# Qwen2.5-VL-7B-Instruct: a different and larger model than Reason-RFT 2B, trained for grounding (it answers with
# pixel positions in the image it was given). Split over both T4s with vLLM, greedy, one reading per diagram.
READER = os.environ.get("MEASURE_READER", "Qwen/Qwen2.5-VL-7B-Instruct")
READER_GPUS = int(os.environ.get("MEASURE_READER_GPUS", "2"))
# Geometry3K diagrams are small (often ~300 x 200): enlarge them so the letters and numbers are legible. Positions come
# back in the enlarged image and are mapped to the original pixels.
READER_MIN_PIXELS, READER_MAX_PIXELS = 512 * 28 * 28, 1280 * 28 * 28
READER_MAX_TOKENS = 1500
READER_PROMPT = """This is a geometry diagram. Read it carefully and answer with JSON only, no other text.

"points": every point that has a capital-letter name in the diagram, with the pixel position [x, y] of the point itself (the vertex, dot or line end it names, not the letter).
"labels": every number or expression written in the diagram that gives the size of an angle or the length of a segment (for example 12, 6.5, 40°, 3x + 2, 2y), each with what it measures:
  for an angle: {"text": "...", "type": "angle", "at": ["P", "V", "Q"]} with the vertex V in the middle and P, Q on its two arms;
  for a segment: {"text": "...", "type": "length", "at": ["P", "Q"]} for its two end points.
Leave out labels whose angle or segment cannot be named with the lettered points.

Format:
{"points": {"P": [x, y], "Q": [x, y], ...}, "labels": [{"text": "...", "type": "length", "at": ["P", "Q"]}, ...]}"""

# ---------------------------------------------------------------- checking an answer against the drawing
# A check compares a value the answer implies with the drawing: an angle in degrees (error |measured - implied|), or a
# length through the scale (error |log(measured / implied)|). Each error is divided by its tolerance; the answer's
# mismatch is the mean over its checks, and it is contradicted if the mismatch is above 1.
# Candidates (the choose half picks one, ties go to the earlier): (angle tolerance in degrees, length tolerance).
TOLERANCES = {"medium": (10.0, 0.25), "loose": (20.0, 0.5), "tight": (5.0, 0.15)}
METHODS = [f"Measured vote ({name})" for name in TOLERANCES] + ["Measured nearest"]
# "Measured nearest": the distinct answer with the smallest mismatch (medium tolerances), ties by votes; unmeasurable
# questions keep the vote.

# ---------------------------------------------------------------- reading the result (decided in advance)
# Questions: smoke = 8 (i % 100 == 0), format check only: stops if fewer than 6 of 8 readings are readable JSON.
# pilot = the same 200 as the PRM pilot (i % 4 == 0), in two halves: choose (i % 8 == 0) picks one of METHODS by its
#   overall score, score (i % 8 == 4) scores that choice once.
# Main comparison: the chosen method against the vote of 8 and against the single answer, overall, on the score half
#   (sign tests). Go on (ask the user before the other 600) only if it scores higher than both on the score half AND
#   higher than the vote of 8 on all 200.
# Also reported, to see whether each part works:
#   reading   readable share; points found; on the pilot questions with Inter-GPS hand annotation, the distance of the
#             reader's points from the annotated ones (share within 3% of the image diagonal) and the share of
#             annotated labels the reader also gives (same value on the same angle or segment)
#   coverage  share of questions the program can measure
#   validity  on measurable questions: share where the correct answer passes, share where a wrong vote answer is
#             contradicted; and the same method with the Inter-GPS readings (hand annotation = a ceiling for the
#             reader; Inter-GPS's own parser = another reader) on the questions that have them
GO_ON = "score half: chosen method > vote of 8 and > single answer; all 200: chosen method > vote of 8"
NEAR = 0.03  # share of the image diagonal for "a point in the right place"


def in_split(i, split):
    if split == "smoke":
        return i % 100 == 0
    if split == "pilot":
        return i % 4 == 0
    if split == "choose":
        return i % 8 == 0
    if split == "score":
        return i % 8 == 4
    raise ValueError(split)
