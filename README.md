# Reason-RFT evaluation code

We ask the released models the paper's test questions, score the answers, and compare with the paper. Nothing is trained.

## What happens, in order

| Step | File | What it does |
|---|---|---|
| | `reason_rft.ipynb` | The notebook. Settings, then one short cell per step |
| | `run.py` | Receives the step name from the notebook and calls the right file |
| 1 | `rrft/environment.py` | Installs the authors' package versions |
| 2 | `rrft/download.py` | Downloads test data and models |
| 3 | `rrft/smoke.py` | Quick check on 16 questions per benchmark |
| 4 | `rrft/run_all.py` | Decides which model runs on which GPU, and starts one process per model |
| 5 | `rrft/run_job.py` | One model: load it, answer its questions, save after every batch |
| 6 | `rrft/results.py` | Compares with the paper and writes the result files |

## Files used by those steps

| File | What it holds |
|---|---|
| `rrft/config.py` | All settings. One table with everything that differs between the benchmarks, and the list of jobs |
| `rrft/questions.py` | Test rows to questions, with the authors' prompts |
| `rrft/general.py` | Questions and scoring for the optional Table 7 benchmarks. Skip it if you only need the three tasks |
| `rrft/models.py` | Loads a model on the GPU and generates answers |
| `rrft/predictions.py` | Saves and reads answers, continues an earlier session |
| `rrft/scoring.py` | Scores answers with the authors' functions |
| `rrft/gpu.py` | Finds the GPUs and picks the number format |
| `rrft/paper.py` | The paper's numbers |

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

## Run on Kaggle

1. Create a dataset named `reason-rft-code` and upload `reason_rft_code.zip`.
2. Import `reason_rft.ipynb` as a notebook and add that dataset as an input.
3. Set GPU T4 x2 and Internet On, then run.

To continue an earlier session, also add that notebook's output as an input.

After editing any `.py` file, rebuild the zip from this folder and upload a new version of the dataset:

```
python -m zipfile -c reason_rft_code.zip run.py rrft
```

`old_single_file/` is the earlier version, with everything in one notebook. Its results work with this code.
