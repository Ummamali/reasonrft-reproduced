# A second small model from another family (Structure Perception, Geometry3K)

Pilot on SP-2B-RFT-DS (Reason-RFT Qwen2-VL-2B, Geometry3K, 35.5). Notebook: `../mix.ipynb`. Read `settings.py` first:
every decision was fixed there before any reply of the second model was generated.

## Why

Every way of reweighting Reason-RFT 2B's own answers stopped near the plain vote: the PRM pick (`../assist/`), and
checking answers against the drawing (`../measure/`). The saved replies show why. When the vote of 8 is wrong (480 of
800), in 253 questions at least 4 of the 8 replies give the same wrong answer, and the right answer, if sampled at
all, usually has 1 or 2 votes. These errors come from the base model: Reason-RFT-Zero 2B (same Qwen2-VL-2B base,
other training) gives the same wrong answer on 137 of the 253 and is right on 49. Reason-RFT 7B shares it on 80 and
is right on 101. Sending hard questions to the 7B is only a trade (the vote of the 2B is wrong 30% of the time even
when all 8 replies agree). Image views did not help on Visual Counting for the same reason: every view shares the
error.

A model of the same size from another family should misread diagrams differently: InternVL3.5-2B (InternViT vision
encoder, Qwen3-1.7B language model).

## How

InternVL3.5-2B gets the same questions with the same prompt (the authors' geometry prompt with `<think>` and
`<answer>`) and the same sampling (T=0.7), 8 replies each. Reason-RFT's 8 replies are those of the PRM pilot. The
votes use the same answer reading as every earlier SP experiment.

Main comparison: a mixed vote of 4 Reason-RFT + 4 InternVL replies against each model's own vote of 8 (the same
number of replies), on the 200 pilot questions. Also reported: on Reason-RFT's strong wrong majorities, how often
InternVL is right or makes the same mistake (the reason behind the idea).

InternVL3.5 needs transformers >= 4.55 and is not supported by the reproduction's vLLM 0.7.3, so it runs in its own
environment (`generate.setup`) with plain transformers, one worker per GPU. Scoring runs in the reproduction's venv.

## Files

`settings.py` decisions; `generate.py` the second environment and InternVL's replies; `report.py` votes and scores;
`run.py` entry. Output in `mix_out/`: `SP-2B-RFT-DS/i<k>.part<p>.jsonl` (InternVL's replies), `report_pilot.json`,
`report_pilot_questions.jsonl`, `logs/`.
