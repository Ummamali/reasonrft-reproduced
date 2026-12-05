# Project context

## Task
University GenAI course project: reproduce the results of a published paper.

- Topic: "Generative AI with LLMs or VLMs".
- The paper should come from a major machine learning conference.
- Training is not necessary. Evaluating a released pretrained model is enough.
- Prefer a paper whose authors have publicly shared the trained model(s).
- Target model size: 2B or 4B parameters.

## Status (2026-12-01)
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
- Tracker: `reason_rft_progress.html`. Reads `reason_rft_out/results.js`.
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
