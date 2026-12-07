# views/: Learned checker, all views (cheap test for Spatial Transformation, ST-2B-RFT)

The Learned attribute checker (`learned/`) retrained on all three cameras. learned/'s checker saw only centre-view
crops, but in DS-L and DS-R it reads final images from the left or right camera. Side-view crops come from the original
TRANCE dataset (Kaggle `silverhugh/trance`, train split only), labelled from its metadata.

- `settings.py`: data, labels, go-on rule. Read first.
- `data.py`: TRANCE samples (skipping every scene in Reason-RFT's ST files), detector boxes, labelled side-view crops.
- `run.py`: steps `prepare`, `detect`, `train` (plus accuracy per view against learned/'s checker), `report`.
- Classifier, rules and report code are learned/'s (`learned/model.py`, `learned/report.py`).
- Notebook: `views.ipynb` (Kaggle, GPU T4 x2, TRANCE attached as an input, pilot only). Output: `views_out/`.
