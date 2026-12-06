# colour/: Colour-matched objects (cheap test for Spatial Transformation, ST-2B-RFT)

Improves Stronger detector (`detect/`). Objects are identified by colour as well as position, with the labelling of
`mark/draw.py`, so the moved object gets the right id and the final boxes are paired with the right starting boxes.
No model is run: the saved OWLv2 large boxes of `detect/detect_out/` are scored again on CPU.

- `settings.py`: variants (`pair` main, `rename`), go-on rule. Read first.
- `report.py`: the colour pairing (`move_pair`), the variants, Stronger detector recomputed as the reference, sign tests,
  move breakdown.
- `run.py`: steps `prepare` (test data) and `report`.
- Notebook: `colour.ipynb` (Kaggle, CPU, pilot only). Output: `colour_out/` (`report_pilot.json`, per-question rows).
