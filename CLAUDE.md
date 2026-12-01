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
- Tracker: `reason_rft_progress.html`. Reads `results.js` next to it.
- Backup paper: Perception-R1 (NeurIPS 2025, arXiv 2504.07954).

## Why Visual-RFT was dropped
- The only released checkpoint found was `Zery/Qwen2-VL-7B_visual_rft_lisa_IoU_reward`
  (7B, LISA reasoning grounding). No 2B or classification checkpoints were found.
- Its few-shot results (Table 2) require training.

## Hardware and where to run
- All evaluations must run on Kaggle or Google Colab. Prefer Kaggle.
- This PC cannot run them: Intel HD Graphics 520, about 24 GB RAM, no NVIDIA GPU found.

## Evaluation code
- `reason_rft.ipynb`: short notebook, one cell per step. Needs the code dataset as a Kaggle input.
- `run.py` and `rrft/`: the code. `README.md` explains every file.
- `reason_rft_code.zip`: upload as Kaggle dataset `reason-rft-code`. After editing code, rebuild it:
  `python -m zipfile -c reason_rft_code.zip run.py rrft`
- `old_single_file/`: the earlier one-notebook version. The finished core run used it.
  Keep run IDs and output files the same so its results stay usable.
- The simplified `rrft/` code has not finished a full run with the real models.
- Output: `reason_rft_out/` (downloaded from Kaggle). A copy of its `results.js` is next to the tracker.

## Rules for Claude
- Never run the 2B or 7B models on this laptop. Those run on Kaggle or Colab only.
- Do not run anything that requires a GPU here.
- Smaller models are allowed, but think before running.
- If something could be heavy, tell the user first and proceed only if they allow it.
