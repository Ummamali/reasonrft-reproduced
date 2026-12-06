"""What is run and how the questions are split. Read this file first.

Cheap test of "Locate and align" (ideas/spatial_transformation.html): the model only draws a box around each listed
object, in the starting image and in the final image. A program finds the moved object and its direction.
Fixed before any box was generated.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT, model_name

RESULTS = Path(os.environ.get("LOCATE_OUT", OUT.parent / "locate_out")).resolve()

# ---------------------------------------------------------------- runs
# One trained model (ST-2B-RFT) on its three test sets. The scenes are the same in all three; only the final image
# changes: centre camera (ID), left camera (DS-L), right camera (DS-R).
RUNS = {"ST-2B-RFT-ID": "ST-ID", "ST-2B-RFT-DSL": "ST-DSL", "ST-2B-RFT-DSR": "ST-DSR"}
SAME_VIEW = {"ST-2B-RFT-ID"}  # final image taken by the same camera as the starting image


def saved_answer_file(run):
    """The reproduction's own answer (T=0.1), the tracker's number. Its attribute steps are kept."""
    return ROOT / "reason_rft_out" / "preds" / f"{run}.jsonl"


# ---------------------------------------------------------------- box finders
# Both are compared. The trained checkpoint is the one the method should use; the base model is the fallback in
# case training on <think>/<answer> replies broke its grounding.
BOX_MODELS = {"rft": model_name("2B", "RFT", "ST"), "base": model_name("2B", "ZS", None)}

# Optional switches used by detect/ (not set by locate.ipynb): only some box models, and only the starting images
# (detect/ needs Reason-RFT's boxes only to name the object that left a spot in the starting image).
if os.environ.get("LOCATE_MODELS"):
    BOX_MODELS = {k: v for k, v in BOX_MODELS.items() if k in os.environ["LOCATE_MODELS"].split(",")}
START_ONLY = os.environ.get("LOCATE_START_ONLY") == "1"

# Qwen2-VL's grounding format: the model answers <|box_start|>(x1,y1),(x2,y2)<|box_end|>, coordinates 0-1000.
BOX_PROMPT = "Output the bounding box of <|object_ref_start|>{object}<|object_ref_end|> in the image."

# One pass = every box query asked once. Pass name: (temperature, seed). The final point of an object is the median
# of the passes' boxes; the report also shows b0 alone.
PASSES = {"b0": (0.1, 0), "b1": (0.7, 1), "b2": (0.7, 2)}
SMOKE_PASSES = ["b0"]
MAX_TOKENS = 768  # same as the reproduction; a box needs about 20, but the trained model may think first


def passes_for(split):
    return SMOKE_PASSES if split == "smoke" else list(PASSES)


def boxes_file(model, name):
    return RESULTS / "boxes" / model / f"{name}.jsonl"


# ---------------------------------------------------------------- splits
def in_split(i, split):
    """smoke: 8 questions per test set. pilot: every 5th question (200 per test set): the cheap test.
    test: the other 800, kept for later."""
    if split == "smoke":
        return i % 125 == 0
    if split == "pilot":
        return i % 5 == 0
    return i % 5 != 0


def fold(i):
    """The pilot is scored in two halves: settings chosen on one half are scored on the other, and the reverse."""
    return (i // 5) % 2


# ---------------------------------------------------------------- program
THRESHOLDS = list(range(0, 401, 5))  # smallest offset (0-1000 image units) that counts as a move; chosen per half
SMOKE_MIN_BOXES = 0.7  # the smoke test stops if no box finder gives a readable box for this share of queries
