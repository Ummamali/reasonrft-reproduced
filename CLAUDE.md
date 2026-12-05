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
- Next: the report.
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
- The finished core run used an earlier one-notebook version of the code.
  Keep run IDs and output files the same so its results stay usable.
- The current `reason_rft/` code has not finished a full run with the real models.
- Output: `reason_rft_out/` (downloaded from Kaggle).

## Rules for Claude
- Never run the 2B or 7B models on this laptop. Those run on Kaggle or Colab only.
- Do not run anything that requires a GPU here.
- Smaller models are allowed, but think before running.
- If something could be heavy, tell the user first and proceed only if they allow it.
