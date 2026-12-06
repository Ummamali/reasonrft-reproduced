"""What is run and how. Read this file first.

Cheap test "Colour-matched objects" for Spatial Transformation, ST-2B-RFT. It improves the Stronger detector method
(detect/, pilot 72.3 vs single answer 67.5). Its weak point, from the pilot's own questions (85 moves per test set):
  ID      the moved box is found, but named after the nearest Reason-RFT box, which is often far off: wrong object in
          30 of 85 moves (20 of them with the right direction).
  DS-L/R  objects are paired by floor position only, so the move threshold has to be high: 41 and 33 moves missed,
          wrong object in 19 and 28, false moves 13 and 18.
Here objects are identified by colour as well as position (the labelling of mark/draw.py). Nothing new is generated:
the saved OWLv2 large boxes of detect/ are scored again, so it needs no GPU. Fixed before any score was seen.
"""
import os
from pathlib import Path

from reason_rft.config import OUT

RESULTS = Path(os.environ.get("COLOUR_OUT", OUT.parent / "colour_out")).resolve()

# ---------------------------------------------------------------- variants
# pair    (main) starting boxes get ids by colour + position; final boxes are paired with them by mapped floor position
#         and colour, using the colour each object should have after Reason-RFT's saved steps. The paired object with
#         the largest offset is the move, named by its id.
# rename  the move as in Stronger detector (box that left, box that arrived), named by the colour-matched id of the box
#         that left instead of the nearest Reason-RFT box. Shows how much is naming alone.
# The reference is Stronger detector's main variant (owlv2-large, fixed, detector map), computed again here.
VARIANTS = ["pair", "rename", "check", "check colour", "check size", "align", "robust"]
MAIN = "pair"
# Go on if MAIN beats both the single answer and Stronger detector on all three test sets (pilot); then the 800 test
# questions, only if the user agrees.

# ---------------------------------------------------------------- second cheap test: Check attribute steps
# After pair, Reason-RFT's own attribute steps cost more than the moves: on DS-L and DS-R it adds 134 and 151 steps that
# are not in the truth, mostly on objects that did not change. The pairs of pair are used to check its steps against
# the pixels; steps are only dropped, never added (rules in report.check_steps, fixed before any score was seen):
# check         colour and size steps checked (main)
# check colour  colour steps only (diagnostic)
# check size    size steps only (diagnostic)
# Moves are those of pair. Go on if check beats pair on DS-L and DS-R and is not worse on ID (pilot).
CHECK_MAIN = "check"

# ---------------------------------------------------------------- third cheap test: Per-scene alignment
# After pair, missed moves cost the most of the moves (3.3 points; DS-L 35 missed): one floor mapping per view leaves
# unmoved objects shifted by tens of units, so the move threshold is high (125-185 on DS-L). align: pairs of pair; each
# object's offset measured after an affine correction fitted on the other pairs of the scene (leave one out; with fewer
# than ALIGN_MIN_OTHERS other pairs, only their median shift). Fixed before any score was seen.
# Go on if align beats pair over all 600 and on DS-L and DS-R, and is not worse on ID (pilot).
ALIGN_MAIN = "align"
ALIGN_MIN_OTHERS = 4  # an affine map has 6 numbers: 4 pairs (8 numbers) is the fewest that are not fitted exactly

# ---------------------------------------------------------------- fourth cheap test: Robust per-scene alignment
# align failed (72.5): missed moves 57 -> 44, but wrong object 31 -> 82, because the moved object was inside the fit
# when other objects were measured, and the affine map was loose. robust: pairs of pair; one similarity correction per
# scene (scale, rotation, shift), fitted on all pairs, then the pair with the largest leftover dropped and the fit
# repeated (trimmed least squares); offsets against the last fit. Fixed before any score was seen.
# Go on if robust beats pair over all 600 and on DS-L and DS-R, and is not worse on ID (pilot).
ROBUST_MAIN = "robust"
ROBUST_MIN_PAIRS = 4  # fewer pairs: only the scene's median shift is removed, as in pair
ROBUST_TRIM = 2       # pairs dropped at most (the moved object, and one bad pair)
ROBUST_MIN_KEPT = 3   # pairs the fit keeps at least (a similarity has 4 numbers; 3 pairs give 6)

# Detector, score threshold and floor mapping: those of detect/'s pilot report (chosen without answers).
# Colour and position costs: those of mark/settings.py.
