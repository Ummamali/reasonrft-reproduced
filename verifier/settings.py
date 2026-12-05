"""What is used and how the MLP is trained. Read this file first."""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT

RUN = "VC-2B-RFT-DS"  # the only run with 5 answers per question, made by improvement/
REPLIES = ROOT / "improvement" / "improvement_out" / RUN  # in the repository: 1000 questions, 6 answers each
# kept: labels, report. features/ is large and not committed. VERIFIER_OUT points elsewhere, e.g. verifier/verifier_out
RESULTS = Path(os.environ.get("VERIFIER_OUT", OUT.parent / "verifier_out")).resolve()
FEATURES = RESULTS / "features"

BASELINE_PASS = "original"  # one answer at T=0.1, as in the reproduction
VOTE_PASSES = ["high0", "high1", "high2", "high3", "high4"]  # the 5 answers at T=0.7 that are voted on
ALL_PASSES = [BASELINE_PASS] + VOTE_PASSES  # the MLP learns from all six

# The MLP reads the model's hidden state at the last token before </answer>, i.e. at the answer itself.
# hidden_states[0] is the embedding layer, 28 is the last layer of the 2B model.
LAYERS = [7, 14, 21, 28]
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
