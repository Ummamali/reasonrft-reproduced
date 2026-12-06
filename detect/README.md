# Detect: the moves of Spatial Transformation from an object detector

Cheap test after `../locate/` failed. There, Reason-RFT drew a box around each listed object; about 30% of the objects
that did not move still got a box that jumped between the two images (the model boxed a different object), and those
false jumps hid the real move. Here a dedicated open-vocabulary detector (Grounding DINO tiny, asked for
"a cube. a sphere. a cylinder.") finds the objects instead, with no description of single objects.

## How

1. **Detections** (`detect.py`): every starting image (shared by the three test sets) and every final image of the
   split. Boxes above 0.15 are saved; the program uses those above 0.30, one per object.
2. **Move** (`report.py`): final detections are mapped onto the starting image (DS-L and DS-R: the floor mapping of
   `locate/`, fitted on Reason-RFT's boxes; ID: same camera), and the scene's median shift is removed. The starting
   detection farthest from every final detection is where an object left; the final detection farthest from every
   starting detection is where it arrived. The size of the move is the smaller of the two distances, so a detection
   missed in one image does not look like a move.
3. **Name**: the listed object whose Reason-RFT box (median of 3, saved in `locate/locate_out/`) is closest to where
   the object left. No new Reason-RFT calls.
4. **Score**: exactly as `locate/`: saved attribute steps + the move; threshold and direction vectors chosen on one half
   of the pilot and scored on the other; authors' scorer.

## Decided before running it

- Pilot only (200 questions per test set, the same as `locate/`). Go on if *Saved steps + program move* beats the single
  answer on all three test sets.
- Checked offline on simulated scenes (fake detections with 5% missed objects): the report runs end to end.

Output (`detect_out/`): `detections.jsonl`, `report_pilot.json`.
