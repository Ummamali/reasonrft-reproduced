# Direct answer with PRM fallback

## What the saved pilot shows

I reproduced Gemini's exact-match counts on all 200 historical questions. The direct arm matched 91 of 113 comparable numeric answers, and the equation arm matched 25 of 99. Those denominators come from each arm's own parseable responses with numeric gold. The prompt, schema, and output order all differed, so this comparison cannot isolate the effect of any one of them. The direct arm reached the 256-token cap on 42 of the 100 score questions. [Gemini audit](../../equation_check/failure_analysis_gemini.md) · [Replay script](replay_direct.py)

The diagram checks support two different failure modes. In case 668, matched sides give `x = 1`, and the label on the requested side gives `WX = 9x = 9`. Two of eight Reason-RFT traces also stopped at `1`, so the old support gate accepted the equation arm's wrong quantity. In case 596, the equation arm returned `10` even though its explanation correctly said the requested rhombus diagonal was undetermined. In case 708, both 4B arms computed `70°` from the two angles in the left triangle, while the dataset gold `28°` is marked in the right triangle. These checks support Gemini's concern about individual labels. Its 12 flagged cases are a targeted review, and they do not estimate label quality on future splits. The replay uses the original gold throughout. Case 668 (`test-Geometry3K-4263c166-5972-4013-812d-4874c37671ea.jpg`) · Case 596 (`test-Geometry3K-61a29f3c-cd19-4a6a-bacd-4e4e7b7bd20b.jpg`) · Case 708 (`test-Geometry3K-7a21ef48-2118-4d28-89df-3052076bfc7f.jpg`)

## How far can a 2B target check reach?

On the 85 historical score questions whose diagram hashes were absent from the choose half, voting got 36 right. A correct answer was present in the saved eight on 31 of the 49 misses. I screened the seven recoverable misses that explicitly ask for a length or an extremum, including the intersecting-chord question worded “find JK.” I also reviewed the four correct votes in the same scope. This is a retrospective manual check of a narrow rule, so it gives no estimate for a more general algebra or theorem verifier.

| Cases | What the diagram and saved traces show |
| --- | --- |
| 468 | Clear target fix. Several vote traces correctly compute the third angle as `91°` and report it as the minimum. Selecting the minimum of `32°, 57°, 91°` gives `32°`, already in the pool. The traces that output `32°` give flawed explanations, so the checker would need to derive the minimum from the givens. |
| 108 | Possible with a broader check. The ticks imply `3x + 6 = 4x`, and the label on KL gives `4x = 24` at `x = 6`. The only trace with the right option claims KL is the sum of three sides. Recovering this case needs a grounded equation and a corrected calculation as well as target binding. |
| 220, 764 | Wrong geometric premises. In 220 the trace that computes `6` uses the wrong relation. In 764 the requested segment is directly labeled `5`, while the only trace giving `5` attributes the label to another segment. |
| 596, 676, 748 | The benchmark-labeled alternatives lack diagram support. In 676 the right triangle has hypotenuse `BC = 10` and angle `BCD = 45°`, so `CD = 5√2`. In 748, the small right triangle on the right gives `x cos(30°) = 9`. The saved golds are `10` and `4.5`, respectively. |
| 404, 540, 620, 716 | Correct votes under the saved grades. Case 540 has multiple traces with the right substitution for RS. The traces for 404 and 620 can reach the credited number by confusing the requested side with another length. Case 716 has conflicting givens: the diagram's equal-tangent pairs give `DE = DF = 6` and `AF = AB = 19`, but the question says `DE = AF`. These are risks to benchmark credit for a geometry-aware check. No regressions were measured. |

One clear fix and one plausible broader fix are insufficient to justify building a GPU pilot for these target checks. On the same subset, the frozen PRM got 45 right. To lead it by three percentage points, a method starting from the vote's 36 correct would need at least 12 net fixes.

## Why test direct answers with PRM fallback?

The replay uses the direct numeric output when it is usable and falls back to the frozen PRM pick otherwise. There is no candidate-support minimum. For choice questions the old numeric output still has to match one unique option. Comparisons use exact numeric matching for accepted outputs and the saved official grades for fallbacks.

| Historical subset | Vote | Frozen PRM | Direct alone, unusable outputs counted wrong | Direct with vote fallback | Direct with PRM fallback |
| --- | ---: | ---: | ---: | ---: | ---: |
| Score half | 37/100 | 48/100 | 38/100 | 54/100 | 64/100 |
| Score diagrams absent from choose | 36/85 | 45/85 | 35/85 | 51/85 | 60/85 |

On those 85 questions the hybrid gained 17 and lost 2 against the frozen PRM (two-sided sign test, `p = 0.00073`, descriptive). Eight of its wins were outside the eight-candidate pool. Holding the Qwen3-VL outputs fixed, PRM fallback gained 12 and lost 3 against fallback to the Reason-RFT vote (`p = 0.035`, descriptive). Across all 200 pilot questions this comparison was +20/−9 (`p = 0.061`). Against direct alone, the PRM supplied 25 additional benchmark hits on the 85-question subset, 21 on questions where direct reached the token cap. The old official gated direct score was 39/85 on this subset. Local equation-pilot cases (`equation_check/cases.jsonl`) · [Replay script](replay_direct.py)

## Proposed pilot

- Use a fresh 200-question sample from the remaining 2B Geometry3K questions with saved Reason-RFT traces and PRM scores. Exclude diagram hashes already used in the 200-question historical pilot. Keep identical hashes together when forming the 100-question choose and score halves, and balance question types. Freeze the manifest and record any unavoidable size or type imbalance before generation. Use only public test inputs and existing model outputs.
- Give Qwen3-VL-4B-Instruct the image, question and original options. Use a compact reasoning-first prompt with a final answer and a 512-token cap. Ask for a choice letter on multiple-choice questions, a numeric or symbolic answer on open questions, or an explicit abstention. Count completed, truncated, and invalid responses separately. Generate one initial response per question and reuse it across arms.
- On missing, invalid, or explicitly abstaining responses, compare three fallbacks on the same questions. Use the frozen Reason-RFT product-PRM pick in the hybrid, the Reason-RFT vote of eight to isolate the value of PRM selection, and one Qwen3-VL-only retry with a compact answer format and a 512-token cap to test whether the helper can recover by itself. Preserve every valid initial answer in all three arms. Retain the single-pass Qwen3-VL control and the standalone Reason-RFT single answer, vote of eight, and frozen PRM baselines.
- Grade all arms with the authors' scorer. Report accuracy over all questions and among completed outputs, paired wins and losses, two-sided sign tests, fallback counts by reason, and successful direct answers outside the pool. Include helper calls, generated tokens and elapsed generation time, and account for Reason-RFT generation and PRM scoring when discussing end-to-end cost.
- Go on only if the hybrid leads the strongest standalone Reason-RFT baseline and the strongest Qwen3-VL-only control by at least three percentage points each on the fresh score half. Use the matched vote fallback to see whether PRM selection itself helped. Treat the pilot as screening evidence for an inference-time improvement to the Reason-RFT system. Keep the known label concerns as case notes alongside official grades.

## Kaggle pilot results (2026-12-13)

The 200-question pilot ran on a Tesla T4. The imported manifest has 100 choose and 100 score questions, with 50 multiple-choice and 50 open-ended questions in each half. The archive contains 200 distinct diagram hashes, with no overlap with the earlier equation pilot. [Notebook](direct_prm_pilot.ipynb) · Manifest (`pilot/manifest.json`, local output)

| Method | Choose (100) | Score (100) | Hybrid wins–losses on score | Two-sided sign test |
| --- | ---: | ---: | ---: | ---: |
| Single Reason-RFT answer | 26% | 37% | 29–9 | 0.00166 |
| Reason-RFT vote of eight | 39% | 34% | 29–6 | 0.000117 |
| Frozen Reason-RFT PRM pick | 38% | 44% | 19–6 | 0.0146 |
| Qwen3-VL direct | 52% | 44% | 13–0 | 0.000244 |
| Qwen3-VL with retry | 59% | 50% | 11–4 | 0.118 |
| Qwen3-VL with Reason-RFT vote fallback | 66% | 54% | 6–3 | 0.508 |
| **Qwen3-VL with frozen Reason-RFT PRM fallback** | **64%** | **57%** | — | — |

The hybrid passed the preset screen by 13 percentage points over frozen PRM and 7 points over Qwen3-VL with retry. The paired comparison against the retry control remains inconclusive on this sample. The hybrid scored 66% on multiple-choice and 48% on open-ended score questions.

Direct Qwen3-VL returned 55 valid score answers and got 44 of them right. Thirty-nine initial responses were truncated, five abstained, and one was invalid. All 13 successful PRM fallbacks came from truncated initial responses. The Qwen3-only retry answered six fallback questions correctly, and 28 of its 45 attempts also truncated. The hybrid's gain is evidence for the tested inference pipeline under these generation settings. Its advantage over a Qwen3-only system with a more reliable output format remains open. Summary (`pilot/summary.json`, local output) · Per-question scores (`pilot/scores.csv`, local output) · Raw responses and cases (`pilot/cases.jsonl`, local output) · Diagrams (`pilot/diagrams/`, local output)
