"""What is run and how. Read this file first.

Cheap test "Numbered objects" (Set-of-Mark prompting) for Spatial Transformation, ST-2B-RFT. Reason-RFT finds about
1% of the moves. The images are only 160x120 pixels (about 24 visual tokens each), and the model has to match the
objects of the two images by eye. Here both images are upscaled and every object carries its listed id number in both
images, so the model can compare where object 3 is before and after. Fixed before any answer was generated.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, WORK

RESULTS = Path(os.environ.get("MARK_OUT", OUT.parent / "mark_out")).resolve()
IMAGES = WORK / "mark_images"  # drawn images (not kept; made again from the detections)

# ---------------------------------------------------------------- arms
# big    both images upscaled SCALE times, nothing else (control: is it only the resolution?)
# marks  upscaled, and each object labelled with its id in both images; one sentence added to the question
# The baseline is the reproduction's saved answer (native images, same prompt, T=0.1).
ARMS = ["big", "marks"]
SCALE = 4  # 160x120 -> 640x480 (307200 pixels, under the reproduction's limit of 480000 per image)
NOTE = ("\nIn both images, the objects are marked with their id numbers from the list above; "
        "the same number marks the same object.")
MAIN_ARM = "marks"
# Go on if MAIN_ARM beats the saved single answer on all three test sets (ID, DS-L, DS-R).

# ---------------------------------------------------------------- where the numbers go (no answers used)
# Detector: the main detector of detect/ if its pilot report is there (chosen without answers), else Grounding DINO
# tiny. Threshold: the one at which the number of boxes equals the number of listed objects in the most images.
FALLBACK_DETECTOR = "gdino-tiny"
# Starting image: listed objects and detector boxes are paired one to one. Cost = colour difference (the listed colour
# against the box's pixels) + distance to Reason-RFT's own box for the object (locate/, median of 3) / POSITION_SCALE,
# capped at 1. Reason-RFT's boxes alone were too far off (often more than 150 units).
# Final image: the final boxes are mapped onto the starting image (floor mapping of detect/, refitted on the
# detector's boxes) and paired one to one with the numbered starting boxes; cost = distance / POSITION_SCALE + colour
# difference of the two boxes. A pair costing more than the limit gets no number: a wrong number misleads more than
# none.
POSITION_SCALE = 300
MAX_COST = 1.0
GREY_SATURATION = 0.15  # below this saturation a colour counts as grey
INSIDE = 0.8  # a box with this share inside a better box is the same object (the tiny detector nests boxes)
