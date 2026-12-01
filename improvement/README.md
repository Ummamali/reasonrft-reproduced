# Multi-view voting for Visual Counting

An inference-time improvement for Reason-RFT. No training, and the reproduction code in `rrft/` is not changed.

## The idea

On VC-DS, about 70% of Reason-RFT's wrong counts are off by exactly one, and some replies loop and never give an answer.
So the same model sees 5 versions of each image that contain the same objects: original, mirrored, 1.5x, 2x and brighter.
Replies that loop or never finish are thrown away, and the most common answer wins.
Mirroring is safe because no Visual Counting question mentions left, right, front or behind.

## What is compared

| Method | Question it answers |
|---|---|
| Single answer | The baseline, same settings as the reproduction |
| Loop rejection only | How much comes from replacing looping replies? |
| Same image 5 times, T=0.1, vote | Does asking again help? |
| Same image 5 times, T=0.7, vote | Does plain self-consistency help? |
| **5 views, vote (ours)** | Does seeing the scene differently help more than that? |

It is an improvement only if **ours beats both same-image votes**. Beating the single answer alone is not enough.
`fixed` and `broken` count questions that changed against the baseline. `p` is a two-sided sign test.

## Rules that keep it fair

- The 5 views, the temperatures and the voting rule are fixed in `settings.py` before looking at results.
- Pilot: every 5th question (200). If something has to be changed, use only the pilot to decide.
- Test: the other 800. Run `all` once at the end and report the `test` numbers.
- The pilot and test images come from the same dataset, so this shows no more than performance on VC-DS.

## Files

| File | What it does |
|---|---|
| `improvement.ipynb` | The Kaggle notebook |
| `settings.py` | Passes, views, splits. Read this first |
| `views.py` | Makes the changed images |
| `generate.py` | Asks the model |
| `report.py` | Votes, scores and compares. Needs no GPU |
| `run.py` | Entry point for the notebook |
| `improvement_code.zip` | Upload this to Kaggle. Contains these files and `rrft/` |

After editing code here or in `rrft/`, rebuild the zip: `python improvement/build_zip.py`
