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

## Second cheap test: known object count (laptop only)

Keep the N best boxes per image (N = listed objects) and pair the objects one to one. Negative: the extra low-score
boxes are often on the wrong spot, so false moves rise (see `ideas/spatial_transformation.html`).

## Third cheap test: stronger detector, floor mapping from the detector

Two causes were left: the tiny detector finds the exact number of objects in only 16-22% of images (they are 160x120
pixels), and the floor mapping of DS-L and DS-R is fitted on Reason-RFT's imprecise boxes.

1. **Detectors** (`settings.DETECTORS`): Grounding DINO tiny and base, OWLv2 base and large, all run on the pilot. One file
   per detector in `detect_out/detections/`.
2. **Choice without answers**: per detector, the score threshold at which the number of boxes equals the number of
   listed objects in the most images; the main detector is the one with the highest such share.
3. **Floor mapping from the detector** (`refit_map`): starting from the mapping fitted on Reason-RFT's boxes, starting
   and final boxes that are each other's nearest neighbour after mapping are paired over all scenes, and the mapping is
   fitted again. No answers are used.
4. **Decision on the test split.** On the tiny detector's saved pilot detections, the detector mapping already beat the
   single answer on all three test sets (pilot pooled 71.9 vs 67.5). That variant was chosen after seeing the pilot,
   so the decision is made on the 800 test questions per test set: main detector, fixed, detector mapping; go on if it
   beats the single answer on all three. The test split reuses the pilot's detector and thresholds and the pilot's
   Reason-RFT mapping (cameras are fixed per test set); Reason-RFT boxes are made only for the starting images
   (`LOCATE_START_ONLY=1`, `LOCATE_MODELS=rft`), where they name the moved object.

Output: `detect_out/report_pilot_detectors.json`, `report_test_detectors.json`, per-question files, and
`locate_out/boxes/rft/` (test starting images).
