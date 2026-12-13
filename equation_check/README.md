# Solve a diagram equation

The [pilot notebook](geometry_equation_pilot.ipynb) tests whether a second model helps more when it identifies a geometric relation and lets Python solve it. This follows the [diagram-premise audit](../premise_check/README.md#offline-coverage-audit), where the two traces often agreed on the givens and differed in the equation they chose or how they solved it.

Qwen3-VL-4B-Instruct gets the original diagram and question. It returns a relation, its terms, and a short explanation of the evidence. The pilot supports equality, standard angle sums, and simple proportions that reduce to one linear equation. Python solves the equation with exact fractions. A second arm asks the same model to solve directly with the same per-call token limit. Both arms use one call per question. An arm can override the vote when its numeric result matches a sampled answer and has enough support in the eight responses. Multiple-choice overrides must also match a unique option. Unsupported questions retain the vote and count in the results. The equation arm mechanically verifies the algebra. Its diagram readings and stated geometric relation remain predictions. [Qwen3-VL-4B-Instruct model card](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)

## Pilot

- **Data** reuses Claude's 200-question 2B Geometry3K pilot, every fourth question. The choose half uses `i % 8 == 0`, and the score half uses `i % 8 == 4`. Each half has 50 multiple-choice and 50 open-ended questions. The 200 paths refer to distinct diagrams in the pinned metadata. The notebook reports any byte-identical diagrams it finds across the halves. [Original PRM pilot design](../assist/README.md#rules-decided-before-running)
- **Choose half** selects whether an override needs one or two matching saved samples. Ties favor two. The selected rule applies equally to the equation and direct-answer arms. The score half is evaluated once with that choice. Overrides are graded with the authors' pinned Geometry3K scorer, and fallback uses the original vote's saved grading.
- **Go on** if the equation arm exceeds voting, the frozen PRM pick, and the direct-answer control by at least 3 percentage points each on the score half, and scores above the reproduced single answer. Report scores by question type, paired wins and losses, the saved pool ceiling, overrides, and inference cost. The other 600 questions are outside this pilot.
- **Preflight** loaded all eight saved answers for all 200 questions. On the historical score half, the single answer scored 35%, the vote 37%, the PRM 48%, and the candidate pool ceiling was 78%.

Import the notebook into Kaggle, enable Internet and a GPU, and run all cells. Both reader arms use the same Qwen3-VL-4B-Instruct revision, with FP16 on one GPU. The notebook fetches the pinned baseline repository, or accepts an attached copy via `BASELINE_ROOT`. It uses the public archive's range requests when available. If range requests fail, it downloads the public test image archive (about 830 MB). The output ZIP includes the summary, per-question scores, raw reader responses and evidence, and diagrams for auditing. [Transformers Qwen3-VL documentation](https://huggingface.co/docs/transformers/v4.57.3/model_doc/qwen3_vl)

## Pilot results (2026-12-12)

The 100-question choose half selected the rule requiring two matching samples. The equation arm scored 52% with this rule and 49% with the one-match rule. On the 100-question score half, it missed the go-on criterion. It overrode five votes, fixing three and breaking two (paired sign test `p = 1.0`).

| Method | All 100 score questions | Multiple choice (50) | Open-ended (50) |
|---|---:|---:|---:|
| Single Reason-RFT answer | 35% | 36% | 34% |
| Vote of eight | 37% | 44% | 30% |
| Frozen PRM pick | 48% | 58% | 38% |
| Qwen3-VL direct answer with the candidate rule | 41% | 48% | 34% |
| Qwen3-VL equation with the candidate rule | 38% | 48% | 28% |
| Correct answer available among the eight samples | 78% | 92% | 64% |

Eleven byte-identical diagrams appeared in both halves despite distinct file paths. They account for 15 questions on the score half. In a descriptive check excluding those questions and keeping the selected rule fixed, the equation arm got 38 of 85 correct, versus 36 for voting, 45 for the frozen PRM, and 39 for the direct-answer arm.

Across both halves on a Tesla T4, equation-arm generation took 1,045 seconds and 16,986 output tokens. Direct-answer generation took 2,164 seconds and 36,571 output tokens. These timings come from the notebook's generation calls.

The repository includes the [summary](summary.json) and [per-question scores](scores.csv). The local `geometry_equation_pilot.zip` bundle also contains `cases.jsonl` and all 200 diagrams. Extract those into this directory to replay or audit the raw outputs.

The [failure analysis](failure_analysis.md) and [independent Gemini audit](failure_analysis_gemini.md) review the original pilot. The [direct answer with PRM fallback follow-up](../direct_prm/direct_prm_out/README.md) reports the cross-check against the saved traces and sets the next pilot's success rule.
