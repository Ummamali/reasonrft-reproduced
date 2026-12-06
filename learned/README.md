# learned/: Learned attribute checker (cheap test for Spatial Transformation, ST-2B-RFT)

On top of Colour-matched objects (`colour/`). A small classifier (ResNet-18 on object crops) learns shape, size, colour
and material from Reason-RFT's own TRANCE training questions (centre view only), with labels taken from the listed
objects and the true answers. At test time it reads each paired object and checks Reason-RFT's attribute steps.

- `settings.py`: data, labels, classifier, rules, go-on rule. Read first.
- `data.py`: training questions, images read out of the dataset zip with range requests, detector boxes.
- `model.py`: crops with labels, the classifier, training.
- `report.py`: the check on the pilot, scored against `pair`.
- `run.py`: steps `prepare`, `detect`, `train`, `report`.
- Notebook: `learned.ipynb` (Kaggle, GPU T4 x2, pilot only). Output: `learned_out/`.
