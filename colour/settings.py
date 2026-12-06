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
VARIANTS = ["pair", "rename"]
MAIN = "pair"
# Go on if MAIN beats both the single answer and Stronger detector on all three test sets (pilot); then the 800 test
# questions, only if the user agrees.

# Detector, score threshold and floor mapping: those of detect/'s pilot report (chosen without answers).
# Colour and position costs: those of mark/settings.py.
