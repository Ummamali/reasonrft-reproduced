"""What is used and how the MLP is trained. Read this file first."""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

# The run whose saved answers are scored. The notebook sets it with the environment variable VERIFIER_RUN.
# VC-2B-RFT-DS was the first run: its 6 answers per question were made by improvement/, and its majority vote was chosen
# on the 200 pilot questions, so it also reports the 800 test questions.
# VC-2B-RFT-ID reuses the 5 answers at T=0.7 made by counting/ and the reproduction's own answer as the single answer.
# Nothing is chosen on it: every setting below was fixed on the first run, so all 1000 questions are test questions.
# VC-7B-RFT-DS and VC-7B-RFT-ID (added 2026-12-08) are handled like VC-2B-RFT-ID: nothing is chosen on them.
FIRST_RUN = "VC-2B-RFT-DS"
RUNS = ["VC-2B-RFT-DS", "VC-2B-RFT-ID", "VC-7B-RFT-DS", "VC-7B-RFT-ID"]
RUN = os.environ.get("VERIFIER_RUN", FIRST_RUN)
if RUN not in RUNS:
    raise SystemExit(f"Unknown run {RUN}. Choose one of {RUNS}.")

# kept: labels, report. features/ is large and not committed. VERIFIER_OUT points elsewhere, e.g. verifier/verifier_out
_OUT = Path(os.environ.get("VERIFIER_OUT", OUT.parent / "verifier_out")).resolve()
RESULTS = _OUT if RUN == FIRST_RUN else _OUT / RUN  # the first run's files stay where they were
FEATURES = RESULTS / "features"


def reply_file(name):
    """The saved replies of one pass. First run: improvement/, in the repository (6 passes of 1000 answers).
    The other runs: the 5 answers at T=0.7 in counting/counting_out/<run>/ and the reproduction's answer (T=0.1)."""
    if RUN == FIRST_RUN:
        return ROOT / "improvement" / "improvement_out" / RUN / f"{name}.jsonl"
    if name == BASELINE_PASS:
        return ROOT / "reason_rft_out" / "preds" / f"{RUN}.jsonl"
    return ROOT / "counting" / "counting_out" / RUN / f"{name}.jsonl"


BASELINE_PASS = "original"  # one answer at T=0.1, as in the reproduction (other runs: the reproduction's own answer)
VOTE_PASSES = ["high0", "high1", "high2", "high3", "high4"]  # the 5 answers at T=0.7 that are voted on
ALL_PASSES = [BASELINE_PASS] + VOTE_PASSES  # the MLP learns from all six

# The MLP reads the model's hidden state at the last token before </answer>, i.e. at the answer itself.
# hidden_states[0] is the embedding layer. The last layer is 28 in the 2B model and 32 in the 7B model: the same four
# relative depths are read from both.
LAYERS = [8, 16, 24, 32] if "-7B-" in RUN else [7, 14, 21, 28]
CHUNK = 250  # answers per saved feature file, so a stopped session can continue

# Training. Fixed before running, not tuned on the results.
# The MLP learns to rank a right reply above a wrong one to the SAME question (pairwise loss). Questions whose replies
# are all right or all wrong teach nothing: choosing among the 5 answers only needs differences within a question.
FOLDS = 5  # cross-validation by question: the MLP never scores a question it was trained on
SPLITS = [0, 1, 2]  # the whole cross-validation is repeated with 3 different fold splits; scores are averaged
SEEDS = [0, 1]  # MLPs per fold, scores averaged
HIDDEN = 256
DROPOUT = 0.3
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-2
MAX_EPOCHS = 300
VALIDATION = 0.1  # share of the training questions used to decide when to stop

# Step "combine": one linear scorer reading all three signals at once (hidden states, the model's probability of its
# answer, and how many of the 5 answers agree with it). Uses the saved features only, so it runs on a CPU.
# Same cross-validation and training settings as above, fixed before running.
