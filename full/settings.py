"""What is run and how. Read this file first.

Full run of the Learned attribute checker (learned/) for Spatial Transformation, ST-2B-RFT: the 800 test questions of
each of ID, DS-L and DS-R (2400), never used by any method of this line of ideas. Nothing is trained or tuned here.
Everything below was fixed before any test score was seen.
"""
import os
from pathlib import Path

from reason_rft.config import OUT

RESULTS = Path(os.environ.get("FULL_OUT", OUT.parent / "full_out")).resolve()

# Frozen from the pilot:
#   detector and score threshold       detect/detect_out/report_pilot_detectors.json (OWLv2 large)
#   classifier                         learned/learned_out/checker.pt (centre-view crops), drop at 0.8, add at 0.9
#   move threshold, direction vectors  chosen per test set on ALL 200 pilot questions of it, then applied to the 800
#   floor mapping of DS-L and DS-R     starts from the pilot's Reason-RFT mapping, refit on the detector's boxes of the
#                                      questions scored (as in detect/ and colour/; no answers used)
#
# Methods: the single answer (reproduction), Stronger detector (detect/), pair = Colour-matched objects (colour/),
# learned, learned add.
# MAIN COMPARISON: learned vs pair over all 2400 test questions, sign test. Confirmed if learned scores higher and
# p < 0.05. Also reported: each test set, and every method against the single answer.
METHODS = ["Stronger detector", "pair", "learned", "learned add"]
MAIN, REFERENCE = "learned", "pair"
COMPARISONS = [("learned", "pair"), ("learned add", "pair"), ("pair", "Stronger detector")] + [(m, "single") for m in METHODS]
# pilot scores (settings chosen on one half, scored on the other) that the check step must reproduce
PILOT_EXPECTED = {"Stronger detector": 72.32, "pair": 74.07, "learned": 75.49, "learned add": 76.23}
