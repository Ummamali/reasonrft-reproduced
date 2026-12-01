"""What is run and how the questions are split. Read this file first."""
from reason_rft.config import JOBS, OUT, WORK

VIEW_FOLDER = WORK / "views"              # temporary: changed copies of the images
RESULTS = OUT.parent / "improvement_out"  # kept: answers and the report

# Same as the reproduction, but with room for an image enlarged 2x. Otherwise the model would shrink it again.
LIMITS = {"images": 1, "pixels": 1300000, "ctx": 8192}

# One pass = every question answered once. Pass name: (view of the image, temperature, seed)
PASSES = {
    "original": ("original", 0.1, 0),  # the same settings as the reproduction
    "mirror": ("mirror", 0.1, 0),
    "zoom15": ("zoom15", 0.1, 0),
    "zoom20": ("zoom20", 0.1, 0),
    "bright": ("bright", 0.1, 0),
    # Controls: the same image asked again
    "low1": ("original", 0.1, 1),
    "low2": ("original", 0.1, 2),
    "low3": ("original", 0.1, 3),
    "low4": ("original", 0.1, 4),
    "high0": ("original", 0.7, 0),
    "high1": ("original", 0.7, 1),
    "high2": ("original", 0.7, 2),
    "high3": ("original", 0.7, 3),
    "high4": ("original", 0.7, 4),
}

VIEWS = ["original", "mirror", "zoom15", "zoom20", "bright"]
SAME_IMAGE_LOW = ["original", "low1", "low2", "low3", "low4"]
SAME_IMAGE_HIGH = ["high0", "high1", "high2", "high3", "high4"]

# Chosen on the pilot, before looking at the test questions: 5 answers on the same image at T=0.7, majority vote.
FINAL_PASSES = ["original"] + SAME_IMAGE_HIGH


def passes_for(split):
    """The pilot compares everything. The test only runs the final method and the single-answer baseline."""
    return FINAL_PASSES if split == "test" else list(PASSES)


def find_run(run_id):
    """The job and the benchmark of a run ID such as VC-2B-RFT-DS."""
    for job in JOBS.values():
        if run_id in job["runs"]:
            return job, job["runs"][run_id]
    raise SystemExit(f"Unknown run ID: {run_id}")


def in_split(i, split):
    """pilot: every 5th question (200). test: the other 800, only for the final numbers. smoke: 8 pilot questions."""
    if split == "smoke":
        return i % 125 == 0
    if split == "pilot":
        return i % 5 == 0
    return i % 5 != 0  # test
