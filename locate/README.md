# Locate and align: the moves of Spatial Transformation from boxes

Cheap test of the first half of "Locate, Align, Vote" (`../ideas/spatial_transformation.html`), on Reason-RFT
ST-2B-RFT. Nothing is trained.

## Why

The saved replies of the reproduction (ST-2B-RFT) almost never contain a correct `change_position`: 6 of 460 moves on
ID, 2 and 3 on DS-L and DS-R, while 78-94% of the attribute changes are found. 45% of the questions contain a move.
With the correct moves added to the saved attribute steps, the score would go from 74.9 to 91.2 on ID and from 64.0 to
77.6 on DS-L (all 1000 questions, the authors' scorer).

## How

1. **Boxes** (`queries.py`, `generate.py`). For every listed object, the model is asked for its box with Qwen2-VL's
   grounding prompt, "Output the bounding box of the large red rubber cylinder in the image", once in the starting
   image and once in the final image. In the final image the description is updated with the attribute steps of the
   saved answer, because a third of the moved objects also change an attribute. Two diagnostic versions are also
   asked: the listed description, and the description after the correct steps. A description shared by two objects
   is not used. The starting image is the same in all three test sets, so its boxes are shared.
   Two box finders are compared, each on its own GPU: the trained checkpoint and the base Qwen2-VL-2B-Instruct.
   3 passes: T=0.1, and T=0.7 twice; an object's box is the median of the 3.
2. **Program** (`geometry.py`). An object's point is the middle of the lower edge of its box. For ID the camera is the
   same. For DS-L and DS-R one floor mapping (homography) per test set takes final-image points onto the starting
   image; it is fitted on the objects of all questions, dropping points that are far off, so no answers are used.
   Each scene then removes its median offset. The object with the largest offset is the candidate; it is a move if
   the offset is above a threshold, and its direction is the closest of 8 direction vectors.
   Checked on simulated scenes with a perspective camera and box noise: the moved object is found in about 93% of
   scenes for all three views.
3. **Answer** (`report.py`). The attribute steps of the saved answer (its own moves dropped) + the program's move,
   scored with the authors' `get_score_trance`.

## Decided before running it

- **Smoke test:** 8 questions per test set, 1 pass. Stops if no box finder gives a readable box for 70% of queries.
  Draws the boxes of 4 scenes per box finder (`locate_out/smoke_draw/`).
- **Cheap test (pilot):** every 5th question, 200 per test set. The threshold and the direction vectors are chosen on
  one half of the pilot and scored on the other half, and the reverse. Reported per test set and pooled: the single
  answer, the method, the sign test between them, the ceiling with the correct move, and checks on the moves.
- **Go on** to the full method (5 answers voted on the attribute steps + moves, test 800) if the method beats the
  single answer on all three test sets on the pilot. The 800 test questions are not touched here.

## Files

| File | What it does |
|---|---|
| `settings.py` | Runs, box models, prompt, passes, splits. Read first. |
| `queries.py` | Box queries from the questions and the saved answers. |
| `generate.py` | One vLLM worker per box model. |
| `geometry.py` | Boxes, floor mapping, offsets, directions. |
| `report.py` | Scores and checks; smoke drawings. |
| `run.py` | Entry point: `python -m locate.run prepare|generate|report --split smoke|pilot`. |

Output (`locate_out/`): `boxes/<model>/b*.jsonl` (replies), `report_pilot.json`, `report_pilot_questions.jsonl`,
`smoke_draw/`.

## Result (run on Kaggle, 2026-12-06): negative

Interactive session, about 22 minutes. The base box finder was stopped after the smoke test (65% readable boxes,
7x slower than the trained checkpoint), so the pilot covers the trained checkpoint only (`rft`).

| Pilot, 200 questions each | ID | DS-L | DS-R | All 600 |
|---|---|---|---|---|
| Single answer (baseline) | 76.12 | 64.92 | 61.42 | 67.49 |
| Saved steps + program move, median of 3 boxes | 76.10 | 63.23 | 60.05 | 66.46 |
| Better / worse (sign test p) | 25 / 20 (0.55) | 20 / 36 (0.044) | 35 / 52 (0.086) | 80 / 108 (0.049) |
| Saved steps + correct move (ceiling) | 90.96 | 77.20 | 73.66 | 80.61 |

The decision rule (beat the single answer on all three test sets) is not met. The trained checkpoint gives a readable
box for every query and locates 96% of objects in both images, but the boxes are not precise enough: the moved object
has the largest offset in 101 of 255 moved scenes (93% in the simulation), the offset separates moved from unmoved
scenes weakly (AUC 0.73 ID, 0.55 DS-L, 0.60 DS-R), and the direction is right for 48 of the 101. The program adds
the exact move 11 times and a move where there is none 96 times. One box instead of the median of 3 is slightly
worse (65.83 overall). The 800 test questions were not used.
