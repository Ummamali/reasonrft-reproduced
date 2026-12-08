# A learned checker for Reason-RFT's answers

## The idea

Most of Reason-RFT's mistakes on Visual Counting are perception mistakes, usually a count off by one, and its own
reasoning does not catch them. When it answers 5 times, the right answer is often among the 5 but loses the vote:
only 357 of the 800 test questions had all 5 answers agree.

A small MLP reads the model's hidden state at the answer token of each reply and gives it a score. Each reply counts
in the vote with weight exp(score), so an answer wins by being common, trusted by the MLP, or both.
Only the MLP is trained. Reason-RFT is frozen and nothing new is generated: the replies are the 6000 already saved in
`improvement/improvement_out/VC-2B-RFT-DS/` (1000 VC-DS questions, the original answer at T=0.1 and 5 at T=0.7).

Reading at the answer token follows work on probing LLM hidden states for correctness, which finds the signal
strongest at the exact answer tokens (Orgad et al., 2024, "LLMs Know More Than They Show").

## Design choices, and the problems they avoid

| Problem | What we do |
|---|---|
| A scorer trained on "is this reply right?" mostly learns which questions are hard (DS-M 30% right, DS-D 60%). That is the same for all 5 replies, so it cannot help choose among them | Pairwise loss **within a question**: the MLP only learns to rank a right reply above a wrong one to the same question. Questions whose replies are all right or all wrong teach nothing |
| An AUC over all replies would look good for the same reason | We report the **within-question AUC**: among right and wrong replies to the same question, how often the right one scores higher |
| The model's own confidence may be enough | **Confidence-weighted vote** (weight = the model's probability of its answer tokens) as a baseline. Also agreement alone |
| A weak scorer could add noise and do worse than the plain vote | All scores start at 0 (the plain vote). Training keeps the point with the best loss on held-out questions, the start included |
| A lucky result | Same MLP trained on labels **shuffled within each question** as a control: it should gain nothing. Cross-validation repeated with 3 fold splits, each shown alone |
| 6144 inputs, ~1000 questions: overfitting | Dropout 0.3, weight decay, early stopping. A **linear** scorer as an ablation shows whether the MLP's extra layer helps |

## How it works

1. **Labels:** every saved reply is scored right or wrong with the authors' function.
2. **Features:** each reply goes through the model once with its question and image. Kept: the hidden state at the
   last token before `</answer>` at layers 7, 14, 21 and 28 (4 x 1536 numbers), and the log-probability of the answer
   tokens.
3. **MLP:** 6144 -> 256 -> 1, dropout 0.3, AdamW, pairwise loss -log sigmoid(s_right - s_wrong).
4. **Cross-validation:** the 1000 questions are split into 5 folds. Each fold is scored by MLPs trained on the other 4,
   so no reply is scored by an MLP that saw its question. Repeated with 3 fold splits x 2 seeds, scores averaged.
5. **Choosing:** among the 5 answers at T=0.7, the answer with the largest total exp(score) wins.

## Decided before running it

- **Main comparison:** MLP-weighted vote against majority vote, overall score on all 1000 questions, two-sided sign
  test. p below 0.05 counts as a real difference.
- **It only counts as the MLP's merit if** it also beats the confidence-weighted vote, and the shuffled-label control
  shows no gain.
- Also reported: against the single answer, the 800 test questions alone, the linear scorer, each layer alone.
- **Stop early** if the ceiling (at least one of the 5 answers right) is less than 5 points above the majority vote.
- No setting in `settings.py` is changed after seeing the results.

## Follow-up 1: one scorer on all three signals

The first run found three signals that each rank a right reply above a wrong one: hidden states (within-question AUC
0.66), agreement among the 5 answers (0.59) and the model's probability of its answer (0.55). Each was used alone.
`combine.py` trains one linear scorer on all three at once (6144 + 2 inputs). Linear, because in the first run the
linear scorer did as well as the MLP. Same folds, seeds, settings and loss as above. It reads the saved features, so it
runs without a GPU, but on a laptop CPU it takes hours: run it on Kaggle (Step 6 of the notebook, a few minutes).

Decided before running it:

- **Main comparison:** combined scorer against the hidden states alone (both linear, both trained here), overall score
  on all 1000 questions, two-sided sign test. p below 0.05 counts as a real difference.
- Also reported: probability + agreement alone (no hidden states), against the majority vote, the 800 test questions
  alone, the shuffled-label control, the within-question AUC, each fold split alone.
- The hidden-states scorer is trained again here (on a CPU), so its score may differ slightly from report.json.
- No setting is changed after seeing the results.

## VC-2B-RFT-ID

The same verifier, unchanged, on the in-domain run of the 2B model (`RUNS` in the notebook's Settings cell).

- **Replies:** the 5 answers at T=0.7 saved by `counting/` (`counting/counting_out/VC-2B-RFT-ID/high0-4.jsonl`) and, as
  the single answer, the reproduction's own answer (`reason_rft_out/preds/VC-2B-RFT-ID.jsonl`, the number in the tracker).
- **Nothing is chosen on this run.** Every setting was fixed on VC-2B-RFT-DS, so all 1000 questions are test questions
  and only "all 1000" is reported. The main comparison is the same: MLP-weighted vote against majority vote, sign test.
- **Check:** the ceiling step stops if the single answer or the majority vote differs from `counting/`'s report of the
  same answers.
- **Columns:** by question type (addition, adversarial, sub-multi, subtraction), as in the tracker.
- Output: `verifier_out/VC-2B-RFT-ID/` with the same files. Follow-up 1 (`combine`) is not run on it.

## VC-7B-RFT-DS and VC-7B-RFT-ID (decided 2026-12-08, before running)

Handled exactly like VC-2B-RFT-ID: the answers saved by `counting/`, all 1000 questions are test questions, same
training settings and main comparison. The one change: the 7B model has 32 layers, so layers 8, 16, 24 and 32 are read
(the same relative depths as 7, 14, 21, 28 of 28). Runs on Kaggle (T4 x2, the model split over both,
float16) or on one GPU with at least 22 GB.

## Files

| File | What it does |
|---|---|
| `../verifier.ipynb` | The notebook for Kaggle or Colab |
| `settings.py` | Which replies, which layers, training settings. Read this first |
| `data.py` | Reads the saved replies, scores them, computes the ceiling |
| `features.py` | Reads the hidden states and answer probabilities, one worker per GPU. Needs a GPU |
| `combine.py` | Follow-up 1: one linear scorer on hidden states, probability and agreement. No GPU |
| `train.py` | Trains the MLP with cross-validation, chooses answers, compares. Fast on a GPU |
| `run.py` | Entry point for the notebook |

Output: `verifier_out/` with `labels.json`, `ceiling.json`, `report.json`, `report.csv`, and `combine.json`, `combine.csv` from follow-up 1. `features/` (about 75 MB)
is not committed.
