"""What is run, on which questions, and how it is judged. Read this file first.

Fixed 2026-12-08, before any reply of the second model was generated. Do not change after seeing results.

A second small model from another family (Structure Perception, SP-2B-RFT-DS, Geometry3K):
  When Reason-RFT 2B's vote of 8 is wrong, it is usually wrong with a strong majority (253 of 480 questions: >= 4 of
  8 replies agree on the wrong answer). Those errors come from the base model, not from Reason-RFT's training:
  Reason-RFT-Zero 2B (same Qwen2-VL-2B base, other training) gives the same wrong answer on 137 of the 253. That is
  why every way of reweighting the 2B's own answers (vote, PRM, measuring) stops near the vote.
  A model from another family (InternVL3.5-2B: InternViT vision encoder, Qwen3-1.7B language model) should misread
  diagrams differently. Test: mix its replies with Reason-RFT's at the same number of replies.
"""
import os
from pathlib import Path

from reason_rft.config import OUT, ROOT, WORK

RESULTS = Path(os.environ.get("MIX_OUT", OUT.parent / "mix_out")).resolve()
RUN = "SP-2B-RFT-DS"
REPLIES = ROOT / "assist" / "assist_out" / RUN  # Reason-RFT 2B: s0..s7 .part*.jsonl, 8 answers at T=0.7
BASELINE_FILE = ROOT / "reason_rft_out" / "preds" / f"{RUN}.jsonl"  # the reproduction's single answer (T=0.1)
ASSIST_PILOT = ROOT / "assist" / "assist_out" / "report_pilot.json"  # the same single answer and vote: a check
ZERO_FILE = ROOT / "reason_rft_out" / "preds" / "SP-2B-ZERO-DS.jsonl"  # Reason-RFT-Zero 2B (same base), for comparison

# ---------------------------------------------------------------- the second model
# InternVL3.5-2B in its transformers format (saved with transformers 4.55, newer than the 4.50 the reproduction uses,
# and not supported by its vLLM 0.7.3), so it gets its own environment (environment.py) and plain transformers
# generation, one worker per GPU.
OTHER = os.environ.get("MIX_MODEL", "OpenGVLab/InternVL3_5-2B-HF")
OTHER_VENV = WORK / "venv_mix"
OTHER_PACKAGES = ["torch==2.5.1", "torchvision==0.20.1", "transformers==4.55.4", "accelerate", "pillow",
                  "huggingface-hub", "pandas", "pyarrow", "numpy<2.3"]
# T4 has no bfloat16. The smoke test stops if fewer than 6 of 8 replies are readable; then set MIX_DTYPE=float32.
DTYPE = os.environ.get("MIX_DTYPE", "float16")
# Same prompt as Reason-RFT got (the authors' COT_GEOMETRY_QUESTION_PROMPT, which asks for <think> and <answer>),
# same sampling (T=0.7, top-p 0.9, top-k 50 as in assist/). More new tokens than Reason-RFT's 768, because InternVL
# writes longer reasoning; a cut-off reply has no answer and does not vote.
OTHER_SAMPLES = [f"i{k}" for k in range(8)]
TEMPERATURE, MAX_NEW_TOKENS = 0.7, 1024
BATCH = int(os.environ.get("MIX_BATCH", "8"))  # 16 ran out of memory on one T4 (Colab, 2026-12-08)

# ---------------------------------------------------------------- reading the result (decided in advance)
# Reason-RFT's replies s0..s7 and InternVL's i0..i7. Votes use transcribe.report.vote (ties go to the earlier reply).
#   Reason-RFT vote of 8    s0..s7 (the same as in the PRM pilot: checked)
#   InternVL vote of 8      i0..i7
#   Mixed vote of 4 + 4     s0, i0, s1, i1, s2, i2, s3, i3 (interleaved, so ties do not favour one model)
#   Also reported: mixed 8 + 8, the single answers, Reason-RFT vote of 4.
# Questions: smoke = 8 (i % 100 == 0), format only: stops if fewer than 6 of the 16 replies (2 passes) are readable.
#   pilot = the 200 PRM-pilot questions (i % 4 == 0). Nothing is chosen, so all 200 score.
# Main comparison: mixed 4 + 4 against Reason-RFT's vote of 8 and against InternVL's vote of 8 (same number of
#   replies), overall on the 200, sign tests. Go on (ask before the other 600) only if it scores higher than both.
# Also reported, to test the reason behind the idea: on Reason-RFT's strong wrong majorities (vote wrong, >= 4 of 8
#   agree), how often InternVL's first reply and its vote are right, and how often they give the same wrong answer
#   (Reason-RFT-Zero: 137 of 253 the same, 49 right, on all 800).
GO_ON = "mixed 4 + 4 > Reason-RFT vote of 8 and > InternVL vote of 8, all 200"


def in_split(i, split):
    if split == "smoke":
        return i % 100 == 0
    if split == "pilot":
        return i % 4 == 0
    raise ValueError(split)


def passes_for(split):
    return OTHER_SAMPLES[:2] if split == "smoke" else OTHER_SAMPLES
