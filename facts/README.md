# Can Reason-RFT use the diagram's structure?

A diagnostic for Structure Perception, out-of-domain set (Geometry3K, SP-2B-RFT-DS, 35.5 on all 800). It decides
whether giving Reason-RFT a diagram parser's output (PGDPNet) is worth building. Nothing is trained.
Notebook: `../facts.ipynb`.

## Why

Offline analysis of the saved replies (2026-12-07) ruled out cheap fixes: calculation, answer form, image size,
choosing between standard angle relations, and voting (three 2B models: 36.5 vs 35.1). In the failed replies we read,
the model has the numbers but misses the structure: the parallel arrows, the bisector marks, which side the
right-angle mark makes the hypotenuse, which sides of similar figures correspond. A parser can supply that structure.
The open question is whether the 2B model can use it.

## How

The 214 of the 800 questions whose diagram is in the official Geometry3K test split (108 diagrams, matched by image
hash). Inter-GPS (Lu et al., ACL 2021) publishes, for those diagrams, the hand-annotated facts and the output of its
automatic parser, which was not trained on them. `g3k_facts.json` holds both, from
github.com/lupantech/InterGPS at 99e6b5293c7bb4a5eaf2a370e6b213c79ab33ebb, and the question-to-diagram map.

`convert.py` turns the logic forms into short sentences ("AB = 13", "angle ABC = (2x + 7) degrees", "DA is
perpendicular to DB (right angle at D)", "angle DEC is the angle labelled 2 (2 is its name, not its size)", points on
segments, and a rough position of every point, since the annotators also named unlabelled points). The same converter
and prompt are used for both kinds of facts.

Three passes, T=0.1, the authors' prompt (`settings.PASSES`): `plain` (the question as is, a control from the same
session), `gold` (annotated facts in front of the question) and `pred` (parser facts).

## Decided before running

- **Smoke test:** 8 questions; stops if fewer than 6 of 8 replies with facts can be read.
- **Main comparison:** `gold` against `plain`, overall score on the 214, two-sided sign test.
- **Rule:** gain >= 10 points: build the PGDPNet step for all 800 (scored on the questions PGDPNet did not train on);
  gain < 5: stop the parser line for this task; in between: decide with the user.
- Also reported: `pred` against `plain`, the reproduction's answer against `plain`, choice / free answer.

`gold` is a ceiling, not a method: hand annotation is not available at test time.

## Data notes

- PGDPNet was trained on PGDP5K, whose train/val splits contain 617 of our 800 diagrams; only 183 questions are clean
  for it. Any PGDPNet result must be reported on those.
- The authors' `Geometry3K-train-3794-cot.json` contains all 800 test questions with solutions: never use it.

## Files

- `settings.py`: run, prompt, passes, the rule. Read this first.
- `convert.py`: logic forms to sentences.
- `generate.py`: one worker per GPU. `report.py`: scores and the comparison. `run.py`: entry point.

## Output (`facts_out/`)

`SP-2B-RFT-DS/<pass>.part<k>.jsonl` (replies), `report_g3k.json`, `.csv`, `report_g3k_questions.jsonl`, `logs/`.
