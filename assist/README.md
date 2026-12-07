# assist/: Theorem cards and a process reward model (Structure Perception)

Run by `assist.ipynb` on Kaggle (GPU T4 x2). Task: SP-2B-RFT-DS (Reason-RFT 2B on Geometry3K, 800 questions, 35.5).

## Why
Analysis of the saved replies, and the `facts/` diagnostic, showed that the 2B model's weakness here is geometric
knowledge, not reading: it trails the 7B by 16 points on questions that name a figure type, and even perfect diagram
facts lowered its score (39.7 to 32.2). Two kinds of outside help are tested:

- **Theorem cards** (`cards.py`): 1 to 3 short textbook facts chosen by keyword from the question text (21 cards,
  written from a standard syllabus, frozen before the pilot). 106 of the 200 pilot questions get a card; the rest keep
  the plain prompt and their plain answer.
- **PRM pick** (`prm.py`): 8 answers at T=0.7 from Reason-RFT; Qwen-VL-PRM-3B (arXiv 2509.23250, trained on
  VL-PRM300K, no Geometry3K) judges every step, and the best-rated answer is kept.

## Files
| File | What it does |
|---|---|
| `settings.py` | passes, PRM prompt and settings, splits, decision rules (fixed in advance) |
| `cards.py` | the theorem cards and how they are chosen |
| `generate.py` | Reason-RFT replies, one vLLM worker per GPU |
| `prm.py` | splits replies into steps and scores them with the PRM, one worker per GPU |
| `report.py` | scores with the authors' function, votes, PRM picks, comparisons |
| `run.py` | entry point: `prepare`, `generate`, `score`, `report` |

## Rules (decided before running)
- Pilot: every 4th question (200). Choose half `i % 8 == 0` picks how PRM scores are used (lowest, mean, last or
  product of step scores, or a PRM-weighted vote); score half `i % 8 == 4` scores that choice once.
- PRM: go on only if the chosen method beats both the majority vote of the same 8 answers and the single answer on
  the score half.
- Cards: go on only if cards minus the plain answer (same session, T=0.1) is at least 3 points on all 200.
- The other 600 questions are not run without asking.

## PRM details
The input follows the authors' code (github.com/theogbrand/vlprm, `VisualPRMv2.py`, commit 9607150): their system
prompt; first user turn = image + `### Question:` + `### Solution Process:` + step 1; one user turn per later step;
after each step an assistant turn `+`. The step score is P(`+`) against `-` at that turn; one forward pass gives all of
them. Reason-RFT writes one paragraph, so steps are its sentences, merged evenly into at most 8, plus
`Final answer: ...`. Unreadable replies (no answer tags, cut off) are not scored and never picked. T4 has no bfloat16,
so the PRM runs in float16; the smoke test stops if any score is not a number (then use float32 over both GPUs).

## Output (`assist_out/`)
`SP-2B-RFT-DS/<pass>.part<k>.jsonl` replies, `prm.part<k>.jsonl` step scores, `choice.json`, `report_pilot.json`,
`.csv`, `report_pilot_questions.jsonl`, `logs/`.
