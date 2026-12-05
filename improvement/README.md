# Multi-view voting for Visual Counting

An inference-time improvement for Reason-RFT. No training, and the reproduction code in `reason_rft/` is not changed.

## The first idea

On VC-DS, about 70% of Reason-RFT's wrong counts are off by exactly one, and some replies loop and never give an answer.
So the same model sees 5 versions of each image that contain the same objects: original, mirrored, 1.5x, 2x and brighter.
Replies that loop or never finish are thrown away, and the most common answer wins.
Mirroring is safe because no Visual Counting question mentions left, right, front or behind.

## Pilot result (200 questions, VC-2B-RFT-DS)

| Method | Overall | Fixed / broken against single | p |
|---|---|---|---|
| Single answer | 53.0 | | |
| 5 views, vote | 53.5 | 9 / 8 | 1.00 |
| Same image 5 times, T=0.1, vote | 52.5 | 5 / 6 | 1.00 |
| Same image 5 times, T=0.7, vote | 57.5 | 21 / 12 | 0.16 |

Multi-view voting did not help, so it is a negative result. The enlarged views score 49.5 and 48.0 alone, and most
wrong counts of the original view are too low (68 against 25), an error all views share.

## Final test, decided before running it

- **Method:** 5 answers on the original image at T=0.7, majority vote.
- **Baseline:** one answer at T=0.1, as in the reproduction.
- **Data:** the 800 VC-DS questions that were not in the pilot, run once.
- **Main comparison:** overall score, with the two-sided sign test. p below 0.05 counts as a real difference.
- **Second question:** are answers more often right when all 5 agree? In the pilot: 79% right when all 5 agreed,
  about 44% when 3 or 4 did.

## Final test result (800 questions, VC-2B-RFT-DS)

| Method | Overall | DS-D | DS-M |
|---|---|---|---|
| Single answer, T=0.1 (baseline) | 50.75 | 57.50 | 30.50 |
| 5 answers, T=0.7, vote | **53.50** | **60.67** | **32.00** |

- **Main comparison:** +2.75 points. The vote fixed 71 questions and broke 49, p = 0.055. This is just above the
  0.05 line chosen before the run, so by our own rule the gain is **not proven**.
- No single T=0.7 answer beats the baseline clearly (50.0 to 53.25), so the gain comes from the vote, not the temperature.
- Pilot and test together (1000 questions, not decided in advance): fixed 92, broke 61, p = 0.015.
- **Second question, confirmed:** agreement predicts correctness.

  | Answers that agree | 1 | 2 | 3 | 4 | 5 |
  |---|---|---|---|---|---|
  | Questions | 8 | 75 | 181 | 179 | 357 |
  | Right | 0% | 28% | 45% | 41% | 71% |

## Files

| File | What it does |
|---|---|
| `../improvement.ipynb` | The notebook for Kaggle or Colab |
| `settings.py` | Passes, views, splits. Read this first |
| `views.py` | Makes the changed images |
| `generate.py` | Asks the model |
| `report.py` | Votes, scores and compares. Needs no GPU |
| `run.py` | Entry point for the notebook |
