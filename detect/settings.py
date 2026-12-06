"""What is run and how. Read this file first.

Cheap tests: does an object detector find the moved object where Reason-RFT's own boxes failed (`locate/`)?
Each test was fixed before its detections were made.
"""
import os
from pathlib import Path

from locate.settings import RESULTS as LOCATE_RESULTS
from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("DETECT_OUT", OUT.parent / "detect_out")).resolve()

# ---------------------------------------------------------------- detectors
# The detectors are asked for the three CLEVR shapes; no description of single objects. One file per detector:
# one line per image, boxes (0-1000), scores, labels.
# First cheap test: Grounding DINO tiny only, saved in detect_out/detections.jsonl (kept, same content as "gdino-tiny").
# Third cheap test ("Stronger detector"): the images are only 160x120 pixels and the tiny detector found exactly the
# listed number of objects in 16-22% of them. Larger detectors, OWLv2 being built for small objects, are compared.
DETECTORS = {
    "gdino-tiny": {"model": "IDEA-Research/grounding-dino-tiny", "kind": "gdino"},
    "gdino-base": {"model": "IDEA-Research/grounding-dino-base", "kind": "gdino"},
    "owlv2-base": {"model": "google/owlv2-base-patch16-ensemble", "kind": "owlv2"},
    "owlv2-large": {"model": "google/owlv2-large-patch14-ensemble", "kind": "owlv2"},
}
GDINO_PROMPT = "a cube. a sphere. a cylinder."
OWL_QUERIES = ["a photo of a cube", "a photo of a sphere", "a photo of a cylinder"]
SAVE_MIN_SCORE = 0.05  # every box above this is saved (the first test saved from 0.15)
SAME_BOX_IOU = 0.6     # two boxes overlapping this much are one object (the detector can name it twice)


def detections_file(name):
    return RESULTS / "detections" / f"{name}.jsonl"


FIRST_TEST_DETECTIONS = RESULTS / "detections.jsonl"  # first cheap test (Grounding DINO tiny, boxes from 0.15)

# ---------------------------------------------------------------- choosing the detector without answers
# The question lists the objects, so their number N is known. For each detector, the score threshold is the one at which
# the number of boxes kept equals N in the most images (all pilot images, starting and final). The main detector is
# the one with the highest such share. No correct answer is used for either choice.
SCORE_GRID = [round(0.05 + 0.025 * k, 3) for k in range(23)]  # 0.05 ... 0.60
FIRST_TEST_MIN_SCORE = 0.30  # threshold of the first cheap test, shown for comparison

# ---------------------------------------------------------------- how the move is found (report.py)
# fixed: boxes above the threshold; the move is where an object left AND where one arrived (first cheap test).
# known: the N best boxes per image, paired one to one (second cheap test; failed with the tiny detector).
# Floor mapping for DS-L and DS-R: "rft" is fitted on Reason-RFT's boxes (as before); "detector" is fitted again on the
# main detector's own boxes, starting from the "rft" mapping.
# Main variant, the one the decision is about: main detector, fixed, detector mapping. Fixed after the tiny detector's
# saved pilot detections showed the "detector" mapping helps DS-L and DS-R (pilot pooled 71.9 vs 70.4 with "rft",
# single answer 67.5), and before any other detector was run. Because that choice saw the pilot, the decision is made
# on the 800 test questions: go on if the main variant beats the single answer on all three test sets.
# The test split reuses the pilot's main detector and thresholds; only the main detector and the tiny one are run on it.
MAIN_METHOD, MAIN_MAPPING = "fixed", "detector"
TEST_DETECTORS = ["gdino-tiny"]  # run on the test split besides the main detector
REFIT_RADIUS = 40  # starting and final boxes closer than this after mapping (0-1000 units) are paired for the refit

# Reason-RFT's own boxes from locate/ (trained checkpoint, 3 passes): used only to name the moved object (which listed
# object stood where the object left) and to fit the floor mapping of DS-L and DS-R (on the pilot only: the cameras are
# fixed per test set, so the test split starts from the pilot's mapping).
# Pilot: saved in the repository. Test split: only the starting images, made by this notebook into locate's output folder.
RFT_BOXES = [ROOT / "locate" / "locate_out" / "boxes" / "rft", LOCATE_RESULTS / "boxes" / "rft"]
