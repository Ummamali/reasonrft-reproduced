# Counts, then a program

An inference-time improvement for Reason-RFT on Visual Counting (VC-2B-RFT-DS). The frozen model answers only plain
counting questions about the image ("How many large buses are there?"); a short program turns those counts into the
answer to the real question. Nothing is trained.

So far: single answer 51.2, majority vote of 5 answers 54.3, hidden-state verifier 56.3 (all 1000 questions).

## Why

`../inventory/README.md` has the analysis. In short: on 2-step questions (add-sub, subtract twice) the model loses
most of its points after it has seen the objects, in the steps. A program run on the model's own object list beat
the model's answer on those questions (add-sub 54.4 against 22.1, on saved replies with a complete-looking list).

`inventory/` asked the model for a full object list in a fixed format. It failed the smoke test twice on format
alone: the model left sizes out, wrote "medium", or copied the example line. This module asks instead the kind of
question the model was trained on, a count, and so needs no new format.

## How

1. **Which counts** (`program.py`). Every VC-DS question is a final filter F (size and/or category) after "subtract
   all A", "subtract N" and "add N" steps. By inclusion-exclusion the objects of F left after removing all of A1 and
   A2 are count(F) - count(F and A1) - count(F and A2) + count(F and A1 and A2), and "F and A" is again a filter
   (or nothing: large and small). Added objects are counted directly; "Subtract N" removes N objects of F.
   Example: "Subtract all buses. Subtract all large objects. How many objects are left?" = objects - buses - large
   objects + large buses. The 1000 questions need 2076 counts: 1 for 424 questions, 2 for 326, 4 for 250.
   Checked against a direct simulation on 284310 random scenes: no difference.
2. **Counting.** Each count is asked as "How many [large|small] <category or objects> are there?", put into the
   authors' own prompt, with the same model, image size and sampling as the saved replies. 5 answers at T=0.7.
3. **Combining.** Four ways, fixed in `settings.py` (CANDIDATES) before any count was made:
   - for each of the 5 passes, the program's answer from that pass's counts; then a vote of the 5;
   - each count voted over the 5 passes first, then the program once;
   - program vote on 2-step questions, the saved majority vote on 1-step questions;
   - vote of 10: the 5 program answers and the 5 saved answers.

   If no answer can be computed (a count is not a whole number), the saved majority vote is used.

## Decided before running it

- **Smoke test:** 8 questions, 2 passes. The notebook stops if fewer than 6 of 8 questions per pass can be answered.
- **Pilot:** the same 200 questions as `improvement/`. The way of combining with the best overall pilot score becomes
  the final method (ties go to the one listed first), saved in `choice.json`. Nothing else is chosen.
- **Test:** the other 800 questions, run once. **Main comparison:** the final method against the majority vote of the
  5 saved answers, overall score, two-sided sign test, p below 0.05.
- Also reported: all 1000 questions, every way of combining, and checks on the counts (how many are whole numbers,
  pairs that contradict each other such as more large buses than buses, program answer minus truth).
- For comparison, the verifier scored 55.5 on the test 800 and 56.3 on all 1000. Its choices per question were not
  saved, so there is no sign test against it.

## Result (run on Kaggle, 2026-12-05)

The pilot chose **Program answers + saved answers, vote of 10** (69.5 on the pilot, against 57.5 for the majority vote).

| Method | Test 800 | All 1000 |
|---|---|---|
| Single answer (baseline) | 50.75 | 51.2 |
| Majority vote (5 saved answers) | 53.5 | 54.3 |
| Verifier (`../verifier/`) | 55.5 | 56.3 |
| **Final method: vote of 10** | **67.6** | **68.0** |

Main comparison, test 800, final method against the majority vote: +150 -37, p < 0.0001. Passed.

- On 2-step questions (DS-M) the score goes from 32.0 to 62.5 on the test; on 1-step (DS-D) from 60.7 to 69.3.
- Not chosen, reported only: each count voted over 5, then program, 69.9 on the test; counts + program, vote of 5,
  68.4; program on 2-step questions only, 64.9.
- Checks: 98.6 to 98.8% of questions could be answered by the program in each pass; 3 to 5 contradicting pairs of
  counts per pass. Program answers are mostly off by one when wrong (-1: 615, +1: 822, right: 3283, over 5 passes).
  One of the 5 program answers is right on 85.6% of all 1000 questions, so miscounting is now the main loss.

## Files

| File | What it does |
|---|---|
| `../counting.ipynb` | The notebook for Kaggle or Colab |
| `settings.py` | Passes, splits, the ways of combining. Read this first |
| `program.py` | Which counts a question needs, and its answer from them. No GPU, no model |
| `generate.py` | Asks the model the counting questions, one worker per GPU |
| `report.py` | Combines, scores with the authors' function, compares. No GPU |
| `run.py` | Entry point for the notebook |

Output: `counting_out/` with the counts (`VC-2B-RFT-DS/c*.jsonl`), `choice.json`, `report_*.json` and `report_*.csv`.
