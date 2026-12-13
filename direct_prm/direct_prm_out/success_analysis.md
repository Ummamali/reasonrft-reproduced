# Success analysis

**Direct answers with frozen PRM fallback passed the preset Structure Perception pilot rule.** The hybrid scored **57%** on 100 held-out 2B Geometry3K questions, **13 percentage points** above the strongest standalone Reason-RFT baseline and **7 points** above the strongest Qwen3-VL-only control. The pilot required a lead of at least three points over both. The gain over frozen PRM was statistically significant on this split by a two-sided sign test. The gain over Qwen3-VL with retry remains inconclusive. Saved summary (`pilot/summary.json`, local output)

## Held-out results

| Method | Correct out of 100 | Hybrid gain | Hybrid wins–losses | Two-sided sign-test p |
| --- | ---: | ---: | ---: | ---: |
| **Qwen3-VL with frozen Reason-RFT PRM fallback** | **57** | | | |
| Frozen Reason-RFT PRM pick | 44 | +13 pp | 19–6 | 0.0146 |
| Qwen3-VL with retry | 50 | +7 pp | 11–4 | 0.118 |
| Qwen3-VL with Reason-RFT vote fallback | 54 | +3 pp | 6–3 | 0.508 |
| Qwen3-VL direct | 44 | +13 pp | 13–0 | 0.000244 |
| Reason-RFT vote of eight | 34 | +23 pp | 29–6 | 0.000117 |
| Single Reason-RFT answer | 37 | +20 pp | 29–9 | 0.00166 |

The score half contained 50 multiple-choice and 50 open-ended questions. The hybrid scored **66%** and **48%**, respectively. The 200 pilot questions had distinct diagram hashes, and none appeared in the earlier equation pilot. All comparisons use the authors’ scorer or cached official grades for the original Reason-RFT outputs. Split manifest (`pilot/manifest.json`, local output) · Per-question grades (`pilot/scores.csv`, local output)

## Where the gain came from

- **Qwen3-VL supplied answers Reason-RFT had missed.** On the 55 questions with a valid initial Qwen3-VL answer, it got 44 right. Compared with frozen PRM on those questions, the hybrid gained 19 and lost six. Ten correct direct answers were absent from all eight saved Reason-RFT samples.
- **Reason-RFT recovered missing Qwen3-VL answers.** The hybrid used frozen PRM on the 45 questions with unusable initial output and got 13 right. All 13 came from the 39 questions where the initial response was truncated. The Qwen3-only retry answered six of the 45 correctly, and 28 retries were truncated.
- **Both Reason-RFT fallback rules helped.** The PRM fallback led the vote fallback by three points on the score half and trailed it by two points on the choose half. The paired score comparison leaves the advantage of PRM selection over voting uncertain.

The pilot reused eight saved Reason-RFT samples and frozen PRM scores per question. On a Tesla T4, initial Qwen3-VL generation took about **63 minutes** across all 200 questions. The retry control added about **33 minutes** for 87 calls. An end-to-end cost comparison would also need the original Reason-RFT generation and PRM scoring costs. The local pilot bundle includes the raw responses and decision states.

## What the pilot supports

The hybrid improved accuracy over the standalone Reason-RFT baselines **on this held-out 2B Geometry3K pilot**, using a newer 4B helper and Reason-RFT as the fallback. The open question is how much Reason-RFT still adds when Qwen3-VL completes more of its answers. A stronger completion control would test that directly. [Pilot design and historical replay](README.md)
