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
