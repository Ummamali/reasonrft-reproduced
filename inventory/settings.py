"""What is run, the question asked, and the dataset's object types. Read this file first.

Fixed before any inventory was generated. Do not change after seeing results.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RUN = "VC-2B-RFT-DS"  # same model and questions as improvement/ and verifier/
SAVED = ROOT / "improvement" / "improvement_out" / RUN  # the replies the earlier methods vote on
SAVED_VOTE = ["high0", "high1", "high2", "high3", "high4"]
RESULTS = Path(os.environ.get("INVENTORY_OUT", OUT.parent / "inventory_out")).resolve()

# The model is asked to count the objects and to list each one in its thinking. The question is put into the
# authors' own prompt (COT_CLEVR_MATH_QUESTION_PROMPT), so the <think> / <answer> format the model was trained on
# is unchanged. The same text for every image: the inventory does not depend on the question.
INVENTORY_QUESTION = (
    "How many objects are there? In your thinking, first list every object, one per line, as: "
    "number. size color type. The size is large or small. The type is one of: sedan, SUV, wagon, minivan, truck, "
    "school bus, double bus, regular bus, articulated bus, jet, fighter, biplane, airliner, road bike, utility bike, "
    "mountain bike, tandem bike, chopper, dirt bike, scooter, cruiser."
)

# One pass = one inventory of every image. Pass name: (temperature, seed). Same sampling as the saved replies.
PASSES = {
    "inv_low": (0.1, 0),  # one inventory at the reproduction's temperature
    "inv0": (0.7, 0),
    "inv1": (0.7, 1),
    "inv2": (0.7, 2),
    "inv3": (0.7, 3),
    "inv4": (0.7, 4),
}
VOTE_PASSES = ["inv0", "inv1", "inv2", "inv3", "inv4"]

# Super-CLEVR's 21 object types and the 5 categories the questions use (Li et al., CVPR 2023). The words in the
# questions are: airplanes, bikes, buses, cars, motorcycles. A few common synonyms the model uses are added.
CATEGORIES = {
    "airplane": ["airliner", "biplane", "jet", "fighter", "airplane", "aeroplane", "plane"],
    "bike": ["utility bike", "tandem bike", "road bike", "mountain bike", "tandem", "bicycle", "bike"],
    "bus": ["articulated bus", "double bus", "regular bus", "school bus", "double-decker", "double decker", "bus"],
    "car": ["sedan", "suv", "wagon", "minivan", "truck", "pickup", "van", "car"],
    "motorcycle": ["chopper", "scooter", "cruiser", "dirt bike", "dirtbike", "dirt-bike", "motorcycle", "motorbike"],
}


# The ways of combining that the pilot chooses from (names as in report.py). The one with the best overall score on
# the 200 pilot questions is the final method; ties go to the earlier one. It is then run once on the 800 test questions.
CANDIDATES = [
    "Inventory + program, vote of 5",
    "Program on 2-step questions, saved vote on 1-step",
    "Inventory + program, median list of 5",
    "Program answers + saved answers, vote of 10",
]


def in_split(i, split):
    """Same split as improvement/. smoke: 8 pilot questions, to check the format. pilot: every 5th question (200),
    to choose the final method. test: the other 800, run once for the final numbers."""
    if split == "smoke":
        return i % 125 == 0
    if split == "pilot":
        return i % 5 == 0
    return i % 5 != 0
