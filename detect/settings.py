"""What is run and how. Read this file first.

Cheap test: does an object detector find the moved object where Reason-RFT's own boxes failed (`locate/`)?
Fixed before any detection was made.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("DETECT_OUT", OUT.parent / "detect_out")).resolve()
DETECTIONS = RESULTS / "detections.jsonl"  # one line per image: boxes (0-1000), scores, labels

# Grounding DINO, open-vocabulary detector. Asked for the three CLEVR shapes; no description of single objects.
DETECTOR = "IDEA-Research/grounding-dino-tiny"
PROMPT = "a cube. a sphere. a cylinder."
SAVE_MIN_SCORE = 0.15  # every box above this is saved
MIN_SCORE = 0.30       # boxes used by the program (fixed in advance; the report also shows detection counts)
SAME_BOX_IOU = 0.6     # two boxes overlapping this much are one object (the detector can name it twice)

# Reason-RFT's own boxes from locate/ (trained checkpoint, 3 passes): used only to name the moved object (which listed
# object stood where the object left) and to fit the floor mapping of DS-L and DS-R.
RFT_BOXES = ROOT / "locate" / "locate_out" / "boxes" / "rft"
