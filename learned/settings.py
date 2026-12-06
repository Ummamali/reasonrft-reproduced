"""What is run and how. Read this file first.

Cheap test "Learned attribute checker" for Spatial Transformation, ST-2B-RFT, on top of Colour-matched objects (colour/,
pilot 74.1). After it, the largest loss is Reason-RFT's invented attribute changes on the other camera views (about 7
points; DS-L 134 and DS-R 151 extra steps). Fixed pixel rules (Check attribute steps) were too noisy. Here a small
classifier learns the objects' look from training images, and its reading of each paired object checks the steps.
Everything below was fixed before any test score was seen.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, WORK

RESULTS = Path(os.environ.get("LEARNED_OUT", OUT.parent / "learned_out")).resolve()
TRAIN_IMAGES = WORK / "train_images"

# ---------------------------------------------------------------- training data (never the test questions)
# Reason-RFT's own Spatial Transformation training file for TRANCE (3000 questions, centre camera only, as in the
# paper's training). Images are read straight out of the dataset's 14.6 GB zip with HTTP range requests.
DATASET = "tanhuajie2001/Reason-RFT-CoT-Dataset"
TRAIN_JSON = "train_jsons/Trance-train-3000-cot.json"
TRAIN_ZIP = "images/train_images.zip"
TRAIN_QUESTIONS = 1500   # the first 1500 by id: 3000 images (detection about 1.5 h on two T4)
VALID_EVERY = 10         # every 10th training question is held out to report the classifier's accuracy
FETCH_THREADS = 16

# Detector and threshold: those of detect/'s pilot report (OWLv2 large, 0.2), so training and test boxes look alike.

# ---------------------------------------------------------------- labels (no manual work)
# Starting image: listed objects tied to detector boxes by colour only (no Reason-RFT boxes for training images), and
# only objects whose colour no other listed object shares, so the tie is unambiguous. Final image: the boxes paired with
# them (colour + position, as in colour/), labelled with the attributes after the true answer's steps.

# ---------------------------------------------------------------- classifier
ATTRIBUTES = {"shape": ["cube", "sphere", "cylinder"], "size": ["small", "medium", "large"],
              "color": ["gray", "red", "blue", "green", "brown", "purple", "cyan", "yellow"],
              "material": ["rubber", "metal", "glass"]}
FUNCTION = {"shape": "change_shape", "size": "change_size", "color": "change_color", "material": "change_material"}
CROP = 64          # crop side in pixels after resizing
PAD = 0.15         # box enlarged by this share on each side before cropping
EPOCHS = 8
BATCH = 128
LR = 1e-3
# Backbone ResNet-18 (ImageNet weights); the box's height, width and bottom (0-1000 units) are added to the features,
# because resizing the crop hides the object's size.

# ---------------------------------------------------------------- how the checker is used (pilot only)
# learned      (main) Reason-RFT's attribute step f(k, v) is dropped if the classifier gives k's listed value of that
#              attribute probability >= CONF_DROP in the final image (it sees no change).
# learned add  learned, plus a step f(k, v) is added when the classifier gives v != listed value probability >=
#              CONF_ADD in the final image and the listed value probability >= START_AGREE in the starting image;
#              at most 4 steps in all, most confident first.
# Moves: those of colour/'s pair. For the attribute check, objects are paired by floor position only (as in Check
# attribute steps: the colours of the saved steps would bias it).
# Go on if learned beats pair over all 600 and on DS-L and DS-R, and is not worse on ID.
CONF_DROP = 0.8
CONF_ADD = 0.9
START_AGREE = 0.5
MAIN = "learned"
VARIANTS = ["learned", "learned add"]
