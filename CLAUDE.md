# Project context

## Task
University GenAI course project: reproduce the results of a published paper.

- Topic: "Generative AI with LLMs or VLMs".
- The paper should come from a major machine learning conference.
- Training is not necessary. Evaluating a released pretrained model is enough.
- Prefer a paper whose authors have publicly shared the trained model(s).
- Target model size: 2B or 4B parameters.

## Status (2026-12-05)
- Switched away from the previous paper, Visual-RFT (arXiv 2503.01785).
- Chosen paper: Reason-RFT (NeurIPS 2025, arXiv 2503.20752), code at github.com/tanhuajie/Reason-RFT.
- Goal: reproduce the numbers possible with the released trained models (Qwen2-VL-2B and 7B checkpoints).
- Done: all 42 core runs (2B and 7B, the three tasks of Table 1) finished on Kaggle. 44 of the 48 headline
  numbers are within 2 points of the paper. The larger gaps (ST-7B-RFT DS-L and DS-R, VC-7B-RFT DS-M,
  SP-2B-RFT DS) were left as they are.
- Skipped: Table 7 (general benchmarks). Too heavy, and the paper does not give its prompts or scoring.
- Improvement (VC-2B-RFT DS): 5-answer vote at T=0.7 gains 2.75 points over a single answer on the 800 test
  questions (p 0.055). The verifier (hidden states at the answer token weight the vote) adds 2.0 over the majority
  vote on all 1000 (56.3 vs 54.3, p 0.029; 800 test: p 0.052). Passes all checks set in advance. A linear probe does
  as well as the MLP. Results in `verifier/verifier_out/`.
- Follow-up 1 (one linear scorer on hidden states + probability + agreement): no gain over hidden states alone
  (+0 -5, p 0.0625). Results in `verifier/verifier_out/combine.*`.
- Inventory method (`inventory/`): failed the smoke test twice on format (model leaves sizes out). Not run further.
- Counting method (`counting.ipynb`, `counting/`), done 2026-12-05: the model answers only plain counts ("How many
  large buses are there?"), a program combines them by inclusion-exclusion. Pilot (200) chose "program answers +
  saved answers, vote of 10". Test 800: 67.6 vs majority vote 53.5 (+150 -37, p < 0.0001); verifier was 55.5.
  All 1000: 68.0 (baseline 51.2). 2-step questions 32.0 -> 62.5 on test. Remaining errors are mostly off by one
  (miscounting). Results in `counting/counting_out/`.
- How we got there (the story, for the report): the reproduction showed Reason-RFT 2B is weak on VC-DS 2-step
  questions (DS-M 28.8). Voting (54.3) and the verifier (56.3) only reweight the model's own answers. Analysis of the
  saved replies showed the model usually sees the objects but loses points in the steps (add-sub: program on the
  model's own object list 54.4 vs its answer 22.1). Asking for a full object list (`inventory/`) failed on format, so
  `counting/` asks only plain counts, the question type the model was trained on, and lets a program do the steps.
  It is a fixed decomposition (program-aided), not agentic tool use: the model never decides to call anything.
- Extending the counting method to the other Reason-RFT VC runs (commit 181b1b5):
  - VC-2B-RFT-ID, VC-7B-RFT-DS, VC-7B-RFT-ID. The method is fixed in advance (`settings.FINAL`, the vote of 10), so
    there is no pilot and all 1000 questions are test questions (split "all").
  - Main comparison per run: the vote of 10 vs the majority vote of 5, overall on all 1000, sign test.
  - Baseline: the reproduction's own answer (`reason_rft_out/preds/<run>.jsonl`). Only `high0-4` (5 answers at
    T=0.7) and `c0-4` (counts) are generated.
  - `program.py` now also reads CLEVR (VC-ID) questions: size, color, material and shape, with synonyms. It plans 997
    of 1000, using 1804 counts. Checked against a simulation on random scenes with no mismatches. A bug found
    ("Subtract 1 X" then "Subtract all Y") was fixed; VC-DS plans and the 2B-DS reports are unchanged (byte-identical).
  - Notebook: set `RUN` in the Settings cell. Steps 5 and 6 are for VC-2B-RFT-DS only and are skipped for other runs.
  - Reports: `counting_out/report_<run>_all.json`.
  - In-domain baselines are already high (2B 96.5, 7B 95.2), so expect little gain there.
- VC-2B-RFT-ID, done 2026-12-05 (about 45 min on Kaggle). Vote of 10: 96.4 vs majority vote 97.0
  (+14 -20, p 0.39). No gain: the main comparison is not passed. The single answer is 96.5 and matches the tracker.
  - sub-multi drops (majority vote 92.4, vote of 10 89.2): counting objects with several attributes ("tiny purple
    matte spheres") is harder than the model's own reasoning on CLEVR.
  - All counts are whole numbers (1804/1804 per pass). The ceiling (one of the 5 program answers right) is only 96.9.
  - Results are in `counting/counting_out/VC-2B-RFT-ID/` and `report_VC-2B-RFT-ID_*`. Added to the tracker, including
    the majority vote on ID (97.0).
  - Story: the method helps where the model fails at the steps (out-of-domain 2-step questions). It does not help
    in-domain, where the model already scores 96.5.
- VC-7B-RFT-DS, done 2026-12-06 (4.9 h on Kaggle). Vote of 10: 68.9 vs majority vote 54.1 (+191 -43, p < 0.0001);
  single answer 51.4 (matches the tracker). DS-D 59.7 -> 69.6, DS-M 37.2 -> 66.8. The main comparison is passed: the
  method carries over to 7B. Best variant here is "each count voted over 5, then program" (70.9), but the vote of 10
  stays the reported method because it was fixed in advance. Counts are a whole number in about 97% of replies, and the
  program can answer 90-95% of questions per pass. Ceiling 86.7. Results in `counting/counting_out/VC-7B-RFT-DS/` and
  `report_VC-7B-RFT-DS_*`. Added to the tracker as 7B improvement rows (majority vote, counts + program).
- Verifier on VC-2B-RFT-ID (2026-12-06): `verifier.ipynb` has `RUNS = ["VC-2B-RFT-ID"]` in Settings. It uses the
  counting/ answers (high0-4) and the reproduction's answer as the single answer. All 1000 are test questions. The
  ceiling step checks single answer and majority vote against the counting report. Output `verifier_out/VC-2B-RFT-ID/`,
  download `verifier_out_small.zip`. The VC-2B-RFT-DS ceiling is unchanged.
  Earlier decision: no verifier on 7B; reversed 2026-12-08, code prepared for VC-7B-RFT-ID and DS (`verifier.ipynb`,
  Kaggle T4 x2 with the model split over both, same layers 7/14/21/28 as 2B; Colab did not give an L4).
  VC-7B-RFT-ID done 2026-12-08 (Kaggle, interactive, about 1 h extraction + 20 min training): MLP-weighted vote 96.0 vs
  majority vote 96.1 (+6 -7, p 1.0): no gain, as on 2B ID. Only 63 of 1000 questions have both right and wrong replies;
  ceiling 98.4. AUC MLP 0.46, probability 0.63, agreement 0.62. Results in `verifier/verifier_out/VC-7B-RFT-ID/`;
  tracker row "Hidden-state verifier" under 7B (ID cell).
  VC-7B-RFT-DS NOT finished: the Kaggle quota ran out. Ceiling 76.1 vs majority vote 54.1 (room 22 points).
  17 of 23 feature chunks (chunk_000-016, about 5 min each on T4 x2) are saved locally in
  `verifier/verifier_out/VC-7B-RFT-DS/features/` (115 MB, not committed). To finish: upload that folder as a Kaggle
  dataset, attach it as input (the notebook restores chunk_*.npz), set RUNS = ["VC-7B-RFT-DS"] and run all
  (about 30 min extraction + about 20 min training).
  Done 2026-12-06 (about 35 min on Kaggle, T4 x2, run by Claude through Chrome in an interactive session). The checks
  against the counting report passed (single answer 96.5, majority vote 97.0). Ceiling only 98.4 (1.4 above the vote).
  Only 58 of 1000 questions have both right and wrong replies. MLP-weighted vote 96.8 vs majority vote 97.0 (+2 -4,
  p 0.69): no gain, main comparison not passed. Linear 96.7, shuffled control 96.7, confidence vote 96.9. Within-question
  AUC: MLP 0.54, own probability 0.63, agreement 0.74 (on VC-DS: 0.66, 0.55, 0.59). Results in
  `verifier/verifier_out/VC-2B-RFT-ID/`; added to the tracker (verifier row, ID column). Same story as counting:
  nothing to gain where the model is already at 96.5.
- Tracker charts: one bar chart per task, below the main table (paper, reproduction, improvements). A gray stub
  means not run. Colors were validated with the dataviz palette script.
- Spatial Transformation idea, 2026-12-06: "Locate, Align, Vote" (`ideas/spatial_transformation.html`). Analysis of the
  saved replies: ST-2B-RFT finds about 1% of moves (`change_position`, 45% of questions have one); with the correct
  moves the score would be 91.2 instead of 74.9 (ID) and 77.6 instead of 64.0 (DS-L). Cheap test of the move half
  (`locate.ipynb`, `locate/`, commit 893b6e9): boxes per object from the RFT model and the base Qwen2-VL-2B (one per
  GPU), a floor mapping per view, and the largest offset gives the move. Pilot 200 per test set, settings chosen on one
  half and scored on the other. Run 2026-12-06 on Kaggle (interactive session, about 22 min; base box finder stopped
  after the smoke test: 65% readable, 7x slower). Result: negative. Saved steps + program move 66.5 vs single answer
  67.5 on all 600 (ID 76.1 = 76.1, DS-L 63.2 vs 64.9, DS-R 60.1 vs 61.4; +80 -108, p 0.049). The RFT model gives a
  readable box 100% of the time, but boxes are too imprecise: moved object has the largest offset in 101/255, exact
  move added 11/255, false moves 96/345. Idea page marked Unpromising. Results in `locate/locate_out/`.
- Detector tests for ST moves (`detect.ipynb`, `detect/`, all on the 200-per-set pilot of ST-2B-RFT):
  - Grounding DINO tiny: 69.8 vs single answer 67.5 on all 600 (ID +5.5, DS-L flat). Known object count: worse (68.1).
  - Stronger detector + floor mapping refit on the detector's boxes (commit 7621e9b, Kaggle 2026-12-06): main detector
    chosen without answers = OWLv2 large (exact object count 59.6%, tiny 25.6%). Pilot: ID 86.1 vs 76.1, DS-L 67.4 vs
    64.9 (p 0.24), DS-R 63.5 vs 61.4 (p 0.08), all 600 72.3 vs 67.5 (+151 -57). Most of the gain is the refit mapping;
    every detector gives 71.6-72.3, Grounding DINO base equals OWLv2 large and is 4.5x faster. Caveat: the refit
    variant was chosen after seeing the tiny pilot, so the pilot is optimistic.
  - I (Claude) started the 800-question test split without being asked; the user stopped it. Run only what the user
    asks (pilot), and ask before adding a larger run. Results in `detect/detect_out/` (`report_pilot_detectors.json`).
- Numbered objects / Set-of-Mark (`mark.ipynb`, `mark/`), run 2026-12-06 on Kaggle (pilot only, about 23 min): negative.
  Arms `big` (upscaled 4x) and `marks` (upscaled + object ids from OWLv2 large boxes, restored from `detect/detect_out/`
  in the repo). All 600: single answer 67.5, big 61.7, marks 58.3 (+96 -245 vs single); marks lose on all three sets.
  Upscaling alone hurts (off the training distribution); marks find 3 of 261 moves, false moves 16 -> 30. Idea page
  marked Unpromising. Results in `mark/mark_out/`.
- Colour-matched objects (`colour.ipynb`, `colour/`, CPU only, run 2026-12-06): improves Stronger detector by naming and
  pairing the detector boxes by colour + position (`mark/draw.py` labelling). Pilot, main variant `pair`: all 600 74.1 vs
  Stronger detector 72.3 (+106 -57, p 0.0002) vs single answer 67.5; ID 87.4, DS-L 67.9, DS-R 66.9; beats both on all three
  sets (GO ON). Exact moves 82 -> 135. Colour naming alone (`rename`) 73.0. Test split not run (ask first).
  Results in `colour/colour_out/`.
- Check attribute steps (variants `check`, `check colour`, `check size` in `colour/`, CPU, run 2026-12-06): drop
  Reason-RFT colour/size steps the paired boxes contradict. Negative: all 600 74.0 vs pair 74.1 (+50 -44); ID 86.6 vs
  87.4, DS-L 68.6 vs 67.9, DS-R 66.6 vs 66.9. One in three dropped steps was a real change (42 of 122). Idea page:
  Unpromising.
- Per-scene alignment (variant `align` in `colour/`, CPU, run 2026-12-06): leave-one-out affine correction per scene.
  Negative: all 600 72.5 vs pair 74.1 (+35 -78); ID 84.2, DS-L 67.1, DS-R 66.2. Missed moves 57 -> 44, but wrong object
  31 -> 82: the moved object is inside the fit when other objects are measured. Idea page: Unpromising.
- Robust per-scene alignment (variant `robust` in `colour/`, CPU, run 2026-12-06): trimmed similarity fit per scene.
  Negative: all 600 72.8 vs pair 74.1 (+34 -53); ID 84.4, DS-L 68.3, DS-R 65.7. Per-scene fits add more noise than they
  remove (AUC 0.877 -> 0.834). Idea page: Unpromising. Colour-matched objects (`pair`, 74.1) is still the best.
- Learned attribute checker (`learned.ipynb`, `learned/`, Kaggle GPU T4 x2, 2026-12-06, about 1.5 h): ResNet-18 on object
  crops from 1500 TRANCE training questions (centre view, labels from the true answers), drops Reason-RFT attribute steps
  it contradicts (p >= 0.8). Pilot, all 600: `learned` 75.5 vs pair 74.1 (+85 -39, p < 0.001); ID 86.9 (-0.4, +12 -12),
  DS-L 69.6, DS-R 70.0. `learned add` 76.2. Go-on rule fixed in advance NOT met (ID slightly worse), so idea page:
  Neutral; best marker left on Colour-matched. Drops 158 invented steps vs 25 real. Results in `learned/learned_out/`.
- Learned checker on 7B (`ext7b.ipynb`, `ext7b/`, Colab CPU, 2026-12-07, about 25 min): the 2B-frozen method (`full/`)
  unchanged on ST-7B-RFT, all 3000 (no pilot; 2B boxes, classifier, mappings and thresholds reused). 2B checks passed.
  `learned` 76.8 vs pair 73.5 (+511 -164, p < 0.001): confirmed. Single answer 63.6; ID 89.2 (+0.5, p 0.18), DS-L
  65.6, DS-R 75.6. `learned add` 76.7. Results in `ext7b/ext7b_out/`; 7B rows in idea `learned`; tracker 7B row.
- Structure Perception weakness (analysis of saved replies, 2026-12-07): 2B on DS (Geometry3K) 35.5; errors come from
  reading the diagram and choosing the relation, not from calculation (find-x: 2 of 103 wrong from solving). Idea
  "Transcribe, then solve" (`transcribe.ipynb`, `transcribe/`): the model lists the diagram's facts, then solves with
  them. First smoke test (Colab T4, 2026-12-07): Reason-RFT would not list, it solved instead; transcriptions now come
  from the base Qwen2-VL-2B (results in `transcribe_base_out`). Pilot 200 (choose half i%8==0, score half i%8==4); go on only
  if the chosen method beats the single answer and the plain vote of 5 on the score half. Ask before the other 600.
- SP offline analysis, 2026-12-07 (saved replies + authors' scorer, CPU): Transcribe has little room (questions with
  numbers in the text score 37.3 vs 33.6). Ruled out: calculation/answer form, image size, relation choice on the
  model's own expressions, 3-model vote (36.5 vs 35.1). New idea "Theorem cards" (ideas page, no code yet): textbook
  facts chosen from the question text; 2B trails 7B by 16 points on questions naming a figure type. Data: the authors'
  `Geometry3K-train-3794-cot.json` contains all 800 SP-DS test questions (never use it); 64 test images also appear in
  the SP training file (no score inflation); only 214 of 800 come from the official Geometry3K test split.
- Structure facts diagnostic (`facts.ipynb`, `facts/`, commit 8490c65), run 2026-12-07 on Kaggle by Claude through
  Chrome (about 15 min, T4 x2). 214 SP-DS questions with official Geometry3K test diagrams; Inter-GPS logic forms turned
  into sentences before the question. Plain 39.7 (reproduction 39.3), hand-annotated facts 32.2 (+21 -37, p 0.048),
  Inter-GPS parser facts 30.8 (+21 -40, p 0.020). Rule fixed in advance: stop. Even perfect structure facts hurt
  Reason-RFT 2B, so a diagram parser (PGDPNet) will not help this way. Idea page: Unpromising. PGDPNet's training set
  (PGDP5K) contains 617 of the 800 test diagrams anyway.
- Theorem cards + PRM pick (`assist.ipynb`, `assist/`, 2026-12-07): pilot of 200 on SP-2B-RFT-DS (choose i%8==0, score
  i%8==4). Cards: 1-3 textbook facts chosen by keyword (106/200 questions), T=0.1 vs plain T=0.1; go on if >= +3 on all
  200. PRM: 8 answers at T=0.7 scored per step by Qwen-VL-PRM-3B (no Geometry3K in its training data); go on if the chosen
  PRM method beats both the vote of 8 and the single answer on the score half. Ask before the other 600.
  Done 2026-12-07 (Kaggle, run by Claude). Cards: 35.5 vs plain 35.0 on 200 (+20 -19): stop. PRM pilot: product of step
  scores chosen; score half 48 vs vote 37 vs single 35 (go on). TEST (other 600): PRM 40.3 vs vote of 8 39.0 (+62 -54,
  p 0.52): NOT confirmed; vs single answer 35.8 (+94 -67, p 0.040). AUC 0.59, ceiling 70.0. Idea page: Neutral, still
  marked best (highest SP number). Results in `assist/assist_out/`.
  SP-2B-RFT-ID (GeoMath, all 820, frozen product method, `RUN` in assist.ipynb, 2026-12-07, about 1 h on Kaggle): PRM
  pick 52.07 vs vote of 8 52.2 (+60 -61, p 1.0): not confirmed; vs single answer 48.78 (+93 -66, p 0.039); vote vs
  single +81 -53 (p 0.019). Ceiling 75.5, AUC 0.587. Added to the tracker (SP-ID cells) and the `prm` idea node.
  SP-7B-RFT-DS (all 800, frozen method, 2026-12-08, about 2.3 h on Kaggle, run by Claude unattended): PRM pick 57.12 vs
  vote of 8 55.62 (+61 -49, p 0.29): not confirmed; vs single answer 49.38 (+122 -60, p < 0.0001); vote vs single +103 -53.
  Ceiling 79.5, AUC 0.607. Added to the tracker (7B rows) and the `prm` node.
  SP-7B-RFT-ID (GeoMath, all 820, frozen method, 2026-12-08, about 2 h on Kaggle, run by Claude): PRM pick 59.76 vs vote
  of 8 59.02 (+57 -51, p 0.63): not confirmed; vs single answer 58.78 (+73 -65, p 0.55); vote vs single +49 -47 (p 0.92).
  Ceiling 80.0, AUC 0.577. Added to the tracker (7B SP-ID cells) and the `prm` node. All four SP runs done.
- Why the PRM fails (saved scores, 2026-12-08): the judge reads only text. In 80-98% of its wrong picks the final step
  scored > 0.9; within-question AUC 0.57-0.63 vs agreement 0.62-0.69; about half its wrong picks are wrong majority
  answers (same diagram misreading in several replies).
- Measure the drawing (`measure.ipynb`, `measure/`, commit 81390f8, idea node `measure`), pilot 2026-12-08 on Kaggle
  (about 20 min, run by Claude): Qwen2.5-VL-7B reads points + labels per diagram, a program checks the 8 saved answers
  against the drawing (Geometry3K is drawn to scale: Inter-GPS points give labelled angles within 10 deg 94%).
  Rule formally met (score half 39 vs vote 37 vs single 35; all 200 44.5 vs 43) but only +4 -1 changes; the reader's
  points are schematic guesses (correct answer passes 14/34 checks), only 34/200 measurable; even the hand-annotated
  arm loses (+0 -2 on 63). Verdict Unpromising; other 600 not run. Note: Inter-GPS point positions are in a shifted
  frame (not image pixels), so the report's point-distance number is not meaningful. Results in `measure/measure_out/`.
- Second small model (`mix.ipynb`, `mix/`, idea node `mix`), 2026-12-08, Colab T4, stopped after 2 of 8 InternVL3.5-2B
  passes (about 47 min per pass of 200). Light regex scorer on the 200 pilot questions: InternVL alone 64.5 / 70.0 single,
  vote of 2 66.0 vs Reason-RFT vote of 8 43.0 (also 65.1 vs 50.8 on the 63 official Geometry3K test diagrams). Mixes only
  dilute it (2+2 58.0, 6+2 56.0), so the rule (mix beats both votes of 8) cannot be met. Verdict Unpromising: a newer 2B
  model would replace Reason-RFT, not improve it. Partial replies in `mix/mix_out/`.
- Never run CPU-heavy jobs on the laptop either (a local report dry run with math_verify froze it, 2026-12-07).
- VC-7B-RFT-ID, done 2026-12-08 (Colab Pro L4, about 1 h 50 min, run by Claude). Vote of 10: 96.1 vs majority vote 96.1
  (+13 -13, p 1.0): no gain, as on 2B ID. Single answer 95.2 (matches the tracker). Ceiling 97.6. Results in
  `counting/counting_out/VC-7B-RFT-ID/`. All four Reason-RFT VC runs are now done.
- Long GPU runs: Colab Pro with an L4 holds 7B on one GPU (A100 was not available). If a Kaggle session stops, attach its
  output as an input: finished replies are restored. Kaggle GPU quota is 30 h a week.
- Kaggle tips:
  - Import an updated notebook with File → Import Notebook; it replaces the cells.
  - Download single output files with the "⋮" next to each file in the Output panel.
  - Open only one editor tab per notebook. A second tab disrupted the user's session.
- novelty (`novelty/`, 2026-12-07): read-only web app, FastAPI REST backend (GET only) + React (Vite) frontend.
  The user decided: no editing through the web app (for now). Run `python novelty/backend/app.py`, open
  http://127.0.0.1:8000 (after `npm install && npm run build` in `novelty/frontend`). Data in
  `novelty/data/<task>/task.json` and `ideas.json`, edited by hand; check with `python novelty/backend/test_api.py`.
  The old `ideas/<task>.html` pages and `ideas/data/*.js` files are gone; see `novelty/README.md`.
  Rule (user, 2026-12-07): one node = one idea, for all models and runs. Results of the same method on another
  model or run (e.g. 7B) go into that idea's node, not a new node. The 7B node `learned7b` was merged into `learned`
  and `ext` (Counting on other runs) into `counting`.
- Tracker: `reason_rft_progress.html`. Reads `reason_rft_out/results.js`. The main results table has rows for our
  improvements under 2B Reason-RFT (IMPROVEMENTS list in the script). Unfilled cells show "not run".
- One-number summary so far (VC-2B-RFT DS, all 1000): baseline 51.2, counting method 68.0.
- Backup paper: Perception-R1 (NeurIPS 2025, arXiv 2504.07954).

## Why Visual-RFT was dropped
- The only released checkpoint found was `Zery/Qwen2-VL-7B_visual_rft_lisa_IoU_reward`
  (7B, LISA reasoning grounding). No 2B or classification checkpoints were found.
- Its few-shot results (Table 2) require training.

## Hardware and where to run
- All evaluations must run on Kaggle or Google Colab. Prefer Kaggle.
- This PC cannot run them: Intel HD Graphics 520, about 24 GB RAM, no NVIDIA GPU found.

## Evaluation code
- Repository: https://github.com/Ummamali/reasonrft-reproduced (public).
- Workflow: every notebook meant for Kaggle or Colab sits in the project root and clones the repository.
  Its helper code lives in a folder with the same name as the notebook. Changes must be pushed before they can run.
- `reason_rft.ipynb` and `reason_rft/`: the reproduction. `README.md` explains every file.
- `improvement.ipynb` and `improvement/`: multi-view voting for Visual Counting. Uses `reason_rft/`.
- `verifier.ipynb` and `verifier/`: an MLP on hidden states that weights the 5-answer vote. Uses the answers saved in
  `improvement/improvement_out/`.
- `inventory.ipynb` and `inventory/`: object list from the model, answer from a program. Failed on format.
- `counting.ipynb` and `counting/`: counts from the model, answer from a program. Uses `improvement/` and its saved
  answers.
- The finished core run used an earlier one-notebook version of the code.
  Keep run IDs and output files the same so its results stay usable.
- The current `reason_rft/` code has not finished a full run with the real models.
- Output: `reason_rft_out/` (downloaded from Kaggle).

## Notebook workflow (Kaggle / Colab)
- Every notebook written for Kaggle or Colab ends with a last cell that zips all important results (outputs, reports,
  saved answers, logs) and downloads the zip to the user's machine.
- The user then tells Claude the results have been downloaded. Claude moves them from the Downloads folder into this
  project, to wherever the results are needed (e.g. `*_out/` folders), and unzips them there.
- On Kaggle, if a browser download is not possible, the zip is still written to `/kaggle/working/` so it appears in the
  Output panel.

## Rules for Claude
- Never run the 2B or 7B models on this laptop. Those run on Kaggle or Colab only.
- Do not run anything that requires a GPU here.
- Smaller models are allowed, but think before running.
- If something could be heavy, tell the user first and proceed only if they allow it.
