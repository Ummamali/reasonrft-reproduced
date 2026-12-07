"""What is run and how. Read this file first.

Learned checker, all views: the Learned attribute checker (learned/) retrained on all three cameras. Its weakness: it
was trained only on centre-view crops, but in DS-L and DS-R it checks final images taken by the left or right camera.
Reason-RFT's training images are centre view only, so the side-view crops come from the original TRANCE dataset
(Hong et al., CVPR 2021; Kaggle dataset silverhugh/trance, CC BY-NC 4.0), its TRAIN split only.
Everything below was fixed before any test score was seen.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, WORK

RESULTS = Path(os.environ.get("VIEWS_OUT", OUT.parent / "views_out")).resolve()

# ---------------------------------------------------------------- TRANCE (attach silverhugh/trance as a Kaggle input)
# The folder that holds data.jsonl and image/ is searched for under these roots.
TRANCE_ROOTS = [Path("/kaggle/input"), WORK]
TRAIN_SPLIT = 500000     # TRANCE's own split: the first 500k samples of data.jsonl are train (then 10k val, 20k test)
EVERY = 300              # use every 300th train sample (spread over the whole split) ...
SAMPLES = 1500           # ... the first 1500 of those that are usable; 2 images each (final L and R): 3000 images,
                         # the same detection time as learned/ (about 1.5 h on two T4)
VALID_EVERY = 10         # every 10th sample is held out, to report accuracy per view
VIEWS = ["L", "R"]       # final images taken from the left and right cameras (file names *-fin.L.png, *-fin.R.png)
# Samples whose image file name (img_<idx>) appears in any Reason-RFT Spatial Transformation file (test or training)
# are skipped, so no test scene can be in the training data.

# ---------------------------------------------------------------- labels (no manual work)
# TRANCE's metadata gives every object's final shape, size, colour and material. Objects whose colour no other object
# in the final state shares are tied to detector boxes by colour (mark/draw.start_labels, as in learned/), and get
# their metadata attributes as labels. Centre-view crops: the 7234 crops of learned/ (Reason-RFT's training images and
# detections, restored from the repository), so the three views have similar numbers of crops.

# ---------------------------------------------------------------- classifier and rules: as in learned/settings.py
# Same ResNet-18, crop, epochs and learning rate; same rules (learned: drop at 0.8; learned add: add at 0.9).
# Go on (pilot only, fixed in advance), both needed:
#   1. as in learned/: learned beats pair over all 600 and on DS-L and DS-R, and is not worse on ID;
#   2. the retraining helped: held-out accuracy on L and R crops is higher than learned/'s checker on the same crops.
