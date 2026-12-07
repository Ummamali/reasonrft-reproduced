# ext7b/: Learned attribute checker on the 7B model (Spatial Transformation, ST-7B-RFT)

The method frozen on ST-2B-RFT (`full/`: Colour-matched objects + Learned attribute checker) applied unchanged to
ST-7B-RFT-ID, -DSL and -DSR, all 1000 questions each. Nothing is generated, trained or tuned: the 7B answers are the
reproduction's, the detector boxes, Reason-RFT 2B starting-image boxes, classifier, floor mappings, move thresholds and
directions are those of the 2B run. No file of the 2B code is changed.

- `settings.py`: what is reused, the methods, the main comparison, the checks. Read first.
- `run.py`: step `report` (checks on the 2B run, then the 7B scores).
- Notebook: `ext7b.ipynb` (Google Colab, CPU runtime). Output: `ext7b_out/`.
