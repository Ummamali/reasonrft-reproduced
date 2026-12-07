# Transcribe, then solve

An inference-time idea for Reason-RFT on Structure Perception, out-of-domain set (Geometry3K, SP-2B-RFT-DS, 35.5 on
all 800). A frozen model first lists what is written or marked in the diagram, then Reason-RFT answers the question
with that list in front of it. Nothing is trained.

**Change after the first smoke test (2026-12-07):** the list is written by the base model, Qwen2-VL-2B-Instruct.
Reason-RFT did not follow the instruction: it opened `<diagram>` and solved the question in one paragraph (0 of 8
transcriptions were a list). No scores had been looked at. Everything else is as decided before. Notebook: `../transcribe.ipynb`.

## Why

Analysis of the saved replies (`reason_rft_out/preds/SP-*.jsonl`, 2026-12-07):

- 2B on Geometry3K: free answer 30.2, multiple choice 40.8, angle questions 34.3 (300 of 800). The training adds
  little (base model 32.6).
- The calculation is not the problem: arithmetic slips are in about 11% of wrong replies, and on "find x" questions
  only 2 of 103 wrong answers come from solving a correct equation wrongly. The equation is set up wrong.
- Typical errors: an angle's name ("angle 4") taken as its size, angles called equal when they add up to 180, an
  invented radius. So a program for the steps (as in `counting/`) cannot help; the reading has to get better.
- On multiple choice, 40% of 2B replies end on a number that is none of the options, and the letter is then a guess.
- The answers are unstable: 2B RFT or 2B base is right on 48.9% of the questions, one of them alone on 35.5.

## How

1. **Transcribe** (`settings.TRANSCRIBE_PROMPT`). With the image and the question (without options), the base model is
   asked not to solve anything and to list, inside `<diagram>` tags: point names, every number or expression and
   what it belongs to, small numbers that are only angle names, and marks (right angles, parallel arrows, equal
   ticks, tangents, centres).
2. **Solve.** Reason-RFT, with the authors' own prompt (`COT_GEOMETRY_QUESTION_PROMPT`), with "Facts read from the diagram (check them
   against the image):" and the list put in front of the question. The image is shown again. If a reply has no
   `<diagram>` tags, its text without other tags is used; lists are cut at 1500 characters.
3. **Passes** (17 per question, `settings.PASSES`): 5 plain answers at T=0.7 (`high0-4`); one transcription and
   one answer at T=0.1 (`tlow`, `slow`); 5 transcriptions and 5 answers at T=0.7 (`t0-4`, `s0-4`, answer k uses
   transcription k). Same image size and sampling settings as the reproduction.
4. **Voting** (`report.py`). Replies are grouped by their answer; a number equal to one of the options counts as that
   option's letter. The vote returns one of the winning replies, which is scored with the authors' function like
   any single reply. "Guesses count half": on a choice question, a reply whose reasoning ends on a number that is
   none of the options counts 0.5 in the vote.

## Decided before running it

- **Smoke test:** 8 questions. The notebook stops if fewer than 6 of 8 transcriptions are a list of at least 2
  lines, or fewer than 6 of 8 answers that use a transcription can be read.
- **Pilot:** every 4th question (200). Choose half: `i % 8 == 0` (100). Score half: `i % 8 == 4` (100).
- **Choice:** of the 4 CANDIDATES in `settings.py`, the one with the best overall score on the choose half (ties to
  the earlier one): transcribe then solve at T=0.1; vote of 5; vote of 5 with guesses counting half; vote of 10 with
  the plain answers.
- **Main comparison:** the chosen method against the single answer (the reproduction's own reply) and against the
  majority vote of 5 plain answers, overall score on the score half, two-sided sign test.
- **Go on** (ask before running the other 600 questions) only if it scores higher than both on the score half.
- Also reported, not decided in advance: all 200, choice / free answer / angle questions, the plain vote with guesses
  counting half (separates the vote rule from the transcription), the two ceilings, and checks on the
  transcriptions.

## Files

- `settings.py`: run, prompts, passes, candidates and splits. Read this first.
- `generate.py`: starts the transcribe stage (base model), then the answer stage (Reason-RFT), one worker per GPU in each.
- `report.py`: votes, scores, the main comparison and checks.
- `run.py`: entry point (`python -m transcribe.run prepare|generate|report --split smoke|pilot`).

## Output (`transcribe_base_out/`)

- `SP-2B-RFT-DS/<pass>.part<k>.jsonl`: the replies, one file per pass and worker.
- `report_pilot.json`, `.csv`, `report_pilot_questions.jsonl` (0/1 per method and question), `choice.json`.
