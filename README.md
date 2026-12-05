# Reason-RFT reproduction

Reproducing the results of Reason-RFT (NeurIPS 2025, [paper](https://arxiv.org/abs/2503.20752)) with the authors' released models, and trying improvements. Only a small MLP is trained (`verifier/`); the released models are not.

Every notebook in this folder has its code in a folder of the same name. Notebooks run on Kaggle or Colab and clone this repository themselves.

| Notebook | Code | What it does |
|---|---|---|
| `reason_rft.ipynb` | `reason_rft/` | Reproduces the paper's numbers |
| `improvement.ipynb` | `improvement/` ([README](improvement/README.md)) | Multi-view voting for Visual Counting |
| `verifier.ipynb` | `verifier/` ([README](verifier/README.md)) | An MLP on the model's hidden states that checks its answers |

Results: `reason_rft_out/` holds the answers and scores. Open `reason_rft_progress.html` to see them.

## Run a notebook

1. Push your changes to GitHub. The notebook runs what is on GitHub, not what is on your computer.
2. **Kaggle:** import the notebook, set GPU T4 x2 and Internet On, then run. **Colab:** open the notebook, choose a T4 GPU, then run. 7B models need two T4s, so they do not fit there.
3. To continue an earlier Kaggle session, add that notebook's output as an input.

# The reproduction

We ask the released models the paper's test questions, score the answers, and compare with the paper.

## What happens, in order

| Step | File | What it does |
|---|---|---|
| | `reason_rft.ipynb` | The notebook. Settings, then one short cell per step |
| | `reason_rft/run.py` | Receives the step name from the notebook and calls the right file |
| 1 | `reason_rft/environment.py` | Installs the authors' package versions |
| 2 | `reason_rft/download.py` | Downloads test data and models |
| 3 | `reason_rft/smoke.py` | Quick check on 16 questions per benchmark |
| 4 | `reason_rft/run_all.py` | Decides which model runs on which GPU, and starts one process per model |
| 5 | `reason_rft/run_job.py` | One model: load it, answer its questions, save after every batch |
| 6 | `reason_rft/results.py` | Compares with the paper and writes the result files |

## Files used by those steps

| File | What it holds |
|---|---|
| `reason_rft/config.py` | All settings. One table with everything that differs between the benchmarks, and the list of jobs |
| `reason_rft/questions.py` | Test rows to questions, with the authors' prompts |
| `reason_rft/general.py` | Questions and scoring for the optional Table 7 benchmarks. Skip it if you only need the three tasks |
| `reason_rft/models.py` | Loads a model on the GPU and generates answers |
| `reason_rft/predictions.py` | Saves and reads answers, continues an earlier session |
| `reason_rft/scoring.py` | Scores answers with the authors' functions |
| `reason_rft/gpu.py` | Finds the GPUs and picks the number format |
| `reason_rft/paper.py` | The paper's numbers |

**Where to start reading:** `config.py`, `questions.py`, `models.py`, `run_job.py`, `scoring.py`. The rest is plumbing. In most files the main function comes first and its helpers follow.

## Words used in the code

| Word | Meaning | Example |
|---|---|---|
| task | One of the paper's three tasks | `VC` |
| benchmark | One test set of a task | `VC-ID` |
| stage | `core` is the three tasks, `general` is Table 7 | `core` |
| job | One model, loaded once and run on all of its benchmarks | `core-2B-RFT-VC` |
| run | One model on one benchmark. Gives one file of answers | `VC-2B-RFT-ID` |

## Reading a run ID

`VC-2B-RFT-ID` means task, size, method, test set.

- **Task:** VC visual counting, SP structure perception, ST spatial transformation, GEN general benchmarks
- **Method:** ZS zero-shot base model, ZERO Reason-RFT-Zero, RFT Reason-RFT
- **Test set:** ID same kind of images as training, DS different kind (DSL left view, DSR right view)

## Output folder `reason_rft_out`

| File | Content |
|---|---|
| `preds/*.jsonl` | Every model answer, one line per question |
| `results.json` | All scores |
| `results.csv` | Paper vs ours |
| `results.js` | Read by the tracker page |
| `meta/*.json` | Exact model version and settings used |
| `logs/*.log` | Full log of each model |
