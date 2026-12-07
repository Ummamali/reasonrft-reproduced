# full/: full run of the Learned attribute checker (Spatial Transformation, ST-2B-RFT)

The 800 test questions of each of ID, DS-L and DS-R. Nothing is trained or tuned: detector, classifier, move threshold
and directions all come from the pilot.

- `settings.py`: what is frozen, the methods, the main comparison. Read first.
- `run.py`: steps `check` (rebuild the pilot scores first), `detect`, `report`.
- Notebook: `full.ipynb` (Kaggle, GPU T4 x2). Output: `full_out/`.
