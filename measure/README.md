# Measure the drawing (Structure Perception, Geometry3K)

Pilot of one idea on SP-2B-RFT-DS (Reason-RFT Qwen2-VL-2B, Geometry3K, 800 questions, 35.5). Notebook:
`../measure.ipynb`. Read `settings.py` first: every decision was fixed there before any diagram was read.

## Why

The PRM pick (`../assist/`) did not beat a plain vote of the same 8 answers on any of the four SP runs. Analysis of
its saved scores (2026-12-08): its judge reads only the text. In 80-98% of its wrong picks the final answer step was
scored above 0.9, its scores separate right from wrong answers of the same question less well than simple agreement
(AUC 0.57-0.63 vs 0.62-0.69), and in about half of its wrong picks the majority answer was wrong too, because the
model misread the diagram the same way in several replies. A text judge cannot catch that.

Geometry3K diagrams are drawn to scale. With the Inter-GPS hand-annotated point positions (108 diagrams), labelled
angles match their drawn size with a median error of 0.5 degrees (94% within 10 degrees), and labelled lengths match
within 20% in 78% of cases (scale taken from the other labels). So an answer can be checked against the picture,
independently of how Reason-RFT read it.

## How

1. `read.py`: Qwen2.5-VL-7B-Instruct (a different, larger model, trained for grounding) reads each diagram once, as
   JSON: the pixel position of every lettered point, and every number or expression written on an angle or segment.
2. `geometry.py`: the program finds what the question asks (`Find x`, `Find m∠ABC`, `Find AB`; area, perimeter,
   arcs and numbered angles are skipped) and, for each distinct answer of the 8 replies, checks it against the
   drawing: the asked angle, the asked length (scale from the labelled lengths), or every label containing the asked
   variable evaluated at that answer.
3. `report.py`: answers the drawing contradicts are dropped from the vote; questions it cannot measure keep the
   plain vote. Four variants (three tolerances and "nearest"); the choose half picks one, the score half scores it.

The 8 replies are those of the PRM pilot (`../assist/assist_out/SP-2B-RFT-DS/`), so the vote is exactly the same.
Nothing is trained and no Reason-RFT reply is generated.

## Checks of each part (reported)

- Reading: readable share; on the pilot questions whose diagram has Inter-GPS hand annotation, how close the reader's
  points are and how many annotated labels it also gives.
- Coverage: how many questions the program can measure.
- Validity: how often the correct answer passes, how often a wrong vote answer is contradicted.
- The same method with the Inter-GPS hand annotation (a ceiling for the reader) and the Inter-GPS parser.

## Files

`settings.py` decisions; `read.py` the reader; `geometry.py` measuring and checking; `report.py` scores; `run.py` entry.
Output in `measure_out/`: `SP-2B-RFT-DS/read.jsonl` (every reading), `report_pilot.json`,
`report_pilot_questions.jsonl`.
