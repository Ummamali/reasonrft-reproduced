# Project context

## Task
University GenAI course project: reproduce the results of a published paper.

- Topic: "Generative AI with LLMs or VLMs".
- The paper should come from a major machine learning conference.
- Training is not necessary. Evaluating a released pretrained model is enough.
- Prefer a paper whose authors have publicly shared the trained model(s).
- Target model size: 2B or 4B parameters.

## Status (2026-12-05)
- Switched away from the previous paper, Visual-RFT (arXiv 2503.01785).
- Chosen paper: Reason-RFT (NeurIPS 2025, arXiv 2503.20752), code at github.com/tanhuajie/Reason-RFT.
- Goal: reproduce the numbers possible with the released trained models (Qwen2-VL-2B and 7B checkpoints).
- Done: all 42 core runs (2B and 7B, the three tasks of Table 1) finished on Kaggle. 44 of the 48 headline
  numbers are within 2 points of the paper. The larger gaps (ST-7B-RFT DS-L and DS-R, VC-7B-RFT DS-M,
  SP-2B-RFT DS) were left as they are.
- Skipped: Table 7 (general benchmarks). Too heavy, and the paper does not give its prompts or scoring.
- Improvement (VC-2B-RFT DS): 5-answer vote at T=0.7 gains 2.75 points over a single answer on the 800 test
  questions (p 0.055). The verifier (hidden states at the answer token weight the vote) adds 2.0 over the majority
  vote on all 1000 (56.3 vs 54.3, p 0.029; 800 test: p 0.052). Passes all checks set in advance. A linear probe does
  as well as the MLP. Results in `verifier/verifier_out/`.
- Follow-up 1 (one linear scorer on hidden states + probability + agreement): no gain over hidden states alone
  (+0 -5, p 0.0625). Results in `verifier/verifier_out/combine.*`.
- Inventory method (`inventory/`): failed the smoke test twice on format (model leaves sizes out). Not run further.
- Counting method (`counting.ipynb`, `counting/`), done 2026-12-05: the model answers only plain counts ("How many
  large buses are there?"), a program combines them by inclusion-exclusion. Pilot (200) chose "program answers +
  saved answers, vote of 10". Test 800: 67.6 vs majority vote 53.5 (+150 -37, p < 0.0001); verifier was 55.5.
  All 1000: 68.0 (baseline 51.2). 2-step questions 32.0 -> 62.5 on test. Remaining errors are mostly off by one
  (miscounting). Results in `counting/counting_out/`.
- How we got there (the story, for the report): the reproduction showed Reason-RFT 2B is weak on VC-DS 2-step
  questions (DS-M 28.8). Voting (54.3) and the verifier (56.3) only reweight the model's own answers. Analysis of the
  saved replies showed the model usually sees the objects but loses points in the steps (add-sub: program on the
  model's own object list 54.4 vs its answer 22.1). Asking for a full object list (`inventory/`) failed on format, so
  `counting/` asks only plain counts, the question type the model was trained on, and lets a program do the steps.
  It is a fixed decomposition (program-aided), not agentic tool use: the model never decides to call anything.
- Extending the counting method to the other Reason-RFT VC runs (commit 181b1b5):
  - VC-2B-RFT-ID, VC-7B-RFT-DS, VC-7B-RFT-ID. The method is fixed in advance (`settings.FINAL`, the vote of 10), so
    there is no pilot and all 1000 questions are test questions (split "all").
  - Main comparison per run: the vote of 10 vs the majority vote of 5, overall on all 1000, sign test.
  - Baseline: the reproduction's own answer (`reason_rft_out/preds/<run>.jsonl`). Only `high0-4` (5 answers at
    T=0.7) and `c0-4` (counts) are generated.
  - `program.py` now also reads CLEVR (VC-ID) questions: size, color, material and shape, with synonyms. It plans 997
    of 1000, using 1804 counts. Checked against a simulation on random scenes with no mismatches. A bug found
    ("Subtract 1 X" then "Subtract all Y") was fixed; VC-DS plans and the 2B-DS reports are unchanged (byte-identical).
  - Notebook: set `RUN` in the Settings cell. Steps 5 and 6 are for VC-2B-RFT-DS only and are skipped for other runs.
  - Reports: `counting_out/report_<run>_all.json`.
  - In-domain baselines are already high (2B 96.5, 7B 95.2), so expect little gain there.
- VC-2B-RFT-ID, done 2026-12-05 (about 45 min on Kaggle). Vote of 10: 96.4 vs majority vote 97.0
  (+14 -20, p 0.39). No gain: the main comparison is not passed. The single answer is 96.5 and matches the tracker.
  - sub-multi drops (majority vote 92.4, vote of 10 89.2): counting objects with several attributes ("tiny purple
    matte spheres") is harder than the model's own reasoning on CLEVR.
  - All counts are whole numbers (1804/1804 per pass). The ceiling (one of the 5 program answers right) is only 96.9.
  - Results are in `counting/counting_out/VC-2B-RFT-ID/` and `report_VC-2B-RFT-ID_*`. Added to the tracker, including
    the majority vote on ID (97.0).
  - Story: the method helps where the model fails at the steps (out-of-domain 2-step questions). It does not help
    in-domain, where the model already scores 96.5.
- VC-7B-RFT-DS, done 2026-12-06 (4.9 h on Kaggle). Vote of 10: 68.9 vs majority vote 54.1 (+191 -43, p < 0.0001);
  single answer 51.4 (matches the tracker). DS-D 59.7 -> 69.6, DS-M 37.2 -> 66.8. The main comparison is passed: the
  method carries over to 7B. Best variant here is "each count voted over 5, then program" (70.9), but the vote of 10
  stays the reported method because it was fixed in advance. Counts are a whole number in about 97% of replies, and the
  program can answer 90-95% of questions per pass. Ceiling 86.7. Results in `counting/counting_out/VC-7B-RFT-DS/` and
  `report_VC-7B-RFT-DS_*`. Added to the tracker as 7B improvement rows (majority vote, counts + program).
- Verifier on VC-2B-RFT-ID (2026-12-06): `verifier.ipynb` has `RUNS = ["VC-2B-RFT-ID"]` in Settings. It uses the
  counting/ answers (high0-4) and the reproduction's answer as the single answer. All 1000 are test questions. The
  ceiling step checks single answer and majority vote against the counting report. Output `verifier_out/VC-2B-RFT-ID/`,
  download `verifier_out_small.zip`. The VC-2B-RFT-DS ceiling is unchanged. Not yet run on Kaggle.
  The user decided: no hidden-state verifier on the 7B models.
- Tracker charts: one bar chart per task, below the main table (paper, reproduction, improvements). A gray stub
  means not run. Colors were validated with the dataviz palette script.
- Next: VC-7B-RFT-ID, about 5-6 hours (set `RUN` in the Settings cell). Run each one in its own *Save Version → Save & Run All*
  session (12 h limit). If a session stops, attach its output as an input: finished replies are restored.
  GPU quota is 30 h a week.
- Kaggle tips:
  - Import an updated notebook with File → Import Notebook; it replaces the cells.
  - Download single output files with the "⋮" next to each file in the Output panel.
  - Open only one editor tab per notebook. A second tab disrupted the user's session.
- Tracker: `reason_rft_progress.html`. Reads `reason_rft_out/results.js`. The main results table has rows for our
  improvements under 2B Reason-RFT (IMPROVEMENTS list in the script). Unfilled cells show "not run".
- One-number summary so far (VC-2B-RFT DS, all 1000): baseline 51.2, counting method 68.0.
- Backup paper: Perception-R1 (NeurIPS 2025, arXiv 2504.07954).

## Why Visual-RFT was dropped
- The only released checkpoint found was `Zery/Qwen2-VL-7B_visual_rft_lisa_IoU_reward`
  (7B, LISA reasoning grounding). No 2B or classification checkpoints were found.
- Its few-shot results (Table 2) require training.

## Hardware and where to run
- All evaluations must run on Kaggle or Google Colab. Prefer Kaggle.
- This PC cannot run them: Intel HD Graphics 520, about 24 GB RAM, no NVIDIA GPU found.

## Evaluation code
- Repository: https://github.com/Ummamali/reasonrft-reproduced (public).
- Workflow: every notebook meant for Kaggle or Colab sits in the project root and clones the repository.
  Its helper code lives in a folder with the same name as the notebook. Changes must be pushed before they can run.
- `reason_rft.ipynb` and `reason_rft/`: the reproduction. `README.md` explains every file.
- `improvement.ipynb` and `improvement/`: multi-view voting for Visual Counting. Uses `reason_rft/`.
- `verifier.ipynb` and `verifier/`: an MLP on hidden states that weights the 5-answer vote. Uses the answers saved in
  `improvement/improvement_out/`.
- `inventory.ipynb` and `inventory/`: object list from the model, answer from a program. Failed on format.
- `counting.ipynb` and `counting/`: counts from the model, answer from a program. Uses `improvement/` and its saved
  answers.
- The finished core run used an earlier one-notebook version of the code.
  Keep run IDs and output files the same so its results stay usable.
- The current `reason_rft/` code has not finished a full run with the real models.
- Output: `reason_rft_out/` (downloaded from Kaggle).

## Rules for Claude
- Never run the 2B or 7B models on this laptop. Those run on Kaggle or Colab only.
- Do not run anything that requires a GPU here.
- Smaller models are allowed, but think before running.
- If something could be heavy, tell the user first and proceed only if they allow it.
