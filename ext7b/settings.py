"""What is run and how. Read this file first.

The Learned attribute checker for Spatial Transformation, frozen on ST-2B-RFT (full/), applied unchanged to the 7B
Reason-RFT model: ST-7B-RFT-ID, -DSL and -DSR, all 1000 questions of each (3000). There is no pilot and nothing is
chosen here: every setting comes from the 2B run. Nothing is generated either: the 7B answers are the reproduction's own
(reason_rft_out/preds/ST-7B-RFT-*.jsonl), and the detector boxes depend only on the images, so the 2B boxes are reused.
Everything below was fixed before any 7B score was seen.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RESULTS = Path(os.environ.get("EXT7B_OUT", OUT.parent / "ext7b_out")).resolve()

# 7B run -> the 2B run of the same test set (same images, same camera). The 2B run's name is the key of every frozen
# setting below.
RUNS = {"ST-7B-RFT-ID": "ST-2B-RFT-ID", "ST-7B-RFT-DSL": "ST-2B-RFT-DSL", "ST-7B-RFT-DSR": "ST-2B-RFT-DSR"}


def answer_file(run):
    """The reproduction's own answer of the 7B model (T=0.1), the tracker's number."""
    return ROOT / "reason_rft_out" / "preds" / f"{run}.jsonl"


# Reused unchanged from the 2B full run (full/):
#   detector boxes      OWLv2 large, threshold 0.2 (detect/ pilot report): pilot images in
#                       detect/detect_out/detections/owlv2-large.jsonl, the other images in full/full_out/test_detections_*
#   Reason-RFT 2B boxes in the starting images (weak naming hint of pair): locate/locate_out (pilot) and
#                       full/locate_out (the other 800 per test set)
#   classifier          learned/learned_out/checker.pt, drop at 0.8, add at 0.9 (learned/settings.py)
#   floor mapping       the 2B pilot's Reason-RFT mapping, refit on the detector's boxes of the questions scored, exactly
#                       as in the 2B run: the 200 pilot questions of a test set and its 800 others are refit separately,
#                       so every question gets the same mapping as in the 2B run (no answers are used for it)
#   move threshold and  chosen on the 2B pilot rows of each test set and method (full.run.freeze), applied to all 1000
#   direction vectors   7B questions. The check step confirms they equal those in full/full_out/report_test.json.
#
# Methods: the single answer (7B reproduction), pair = Colour-matched objects (colour/), learned, learned add.
# MAIN COMPARISON: learned vs pair over all 3000, two-sided sign test on per-question points. Confirmed if learned
# scores higher and p < 0.05. Also reported: each test set (same test), and every method against the single answer.
METHODS = ["pair", "learned", "learned add"]
MAIN, REFERENCE = "learned", "pair"
COMPARISONS = [("learned", "pair"), ("learned add", "pair")] + [(m, "single") for m in METHODS]

# Checks before the 7B scores (the run stops if one of the first three fails):
#   the 2B pilot scores as in full/settings.py PILOT_EXPECTED (same code, same environment)
#   the frozen move thresholds equal those of the 2B full run
#   every image of the 3000 questions has detector boxes
# Shown with the results: the single answer of each 7B run against the tracker's number (reason_rft_out/results.js).
FROZEN_2B = {"pair": {"ST-2B-RFT-ID": 80, "ST-2B-RFT-DSL": 130, "ST-2B-RFT-DSR": 125},
             "learned": {"ST-2B-RFT-ID": 80, "ST-2B-RFT-DSL": 130, "ST-2B-RFT-DSR": 125},
             "learned add": {"ST-2B-RFT-ID": 80, "ST-2B-RFT-DSL": 130, "ST-2B-RFT-DSR": 125}}
SINGLE_EXPECTED = {"ST-7B-RFT-ID": 80.06, "ST-7B-RFT-DSL": 55.14, "ST-7B-RFT-DSR": 55.46}
