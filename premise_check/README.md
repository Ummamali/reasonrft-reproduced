# Check the disputed diagram premise

Keep the majority vote of eight Reason-RFT samples as the default. When the process reward model (PRM) prefers a different answer, look for a single, directly visible diagram fact on which the two solutions disagree. Ask a separate image reader to report that fact with the answer choices and both solutions hidden. Switch to the PRM answer only if the reading contradicts the vote winner's premise and supports the PRM pick's premise.

## Where Reason-RFT fails

- **A wrong diagram reading can lead to internally consistent algebra.** Gemini's audit shows traces that attach an expression to the wrong segment, mistake an angle's name for its value, or choose the wrong side correspondence. In one saved Geometry3K case, 7B Reason-RFT uses `VU = 15x` and algebraically derives `x = -1/2`. The Zero checkpoint uses the equation with `VU = 8x + 4` and gets `x = 6`. Other errors come from theorem selection or a reversed ratio even when the labels are read correctly. [Gemini failure analysis](../failure_analysis/structure_perception_failure_analysis.md)
- **Verbose traces can hide where a solution went wrong.** On the Geometry3K domain-shift set, 7B Reason-RFT scored 49.38% versus 55.75% for Reason-RFT-Zero, with a 12-point gap on multiple choice. Gemini's audit counted 20 length cutoffs in the 400 multiple-choice replies, which can account for at most 5 points of that gap. The audit also finds references to an “original answer” in 69 of 800 replies. These patterns are consistent with habits learned during chain-of-thought distillation, but the checkpoint comparison alone cannot isolate their cause. [Gemini failure analysis](../failure_analysis/structure_perception_failure_analysis.md)
- **The training reward checks format and final accuracy.** It gives the same score to a grounded solution and a lucky guess when both match the output format and final answer. GeoMath and Geometry3K also differ in question mix, so in-domain gains give limited evidence about transfer to formal geometry. Gemini's keyword counts are estimates of that mix. [Reason-RFT reward design](https://arxiv.org/html/2503.20752v3#S3.SS3) · [Gemini failure analysis](../failure_analysis/structure_perception_failure_analysis.md)

## What the PRM results show

The PRM's frozen product rule beat voting on the 2B pilot score half (48% versus 37%). On the other 600 questions it reached 40.33% versus 39.00% for voting (+62 wins, −54 losses, two-sided sign test `p = 0.516`). The other three runs also failed to confirm an overall gain against voting. The lowest-step score's within-question AUC ranged from 0.577 to 0.607 across the four evaluations, indicating weak separation between correct and incorrect samples. [2B pilot](../assist/assist_out/report_pilot.json) · [2B domain-shift test](../assist/assist_out/report_test.json) · [2B in-domain](../assist/assist_out/report_SP-2B-RFT-ID_all.json) · [7B domain shift](../assist/assist_out/report_SP-7B-RFT-DS_all.json) · [7B in-domain](../assist/assist_out/report_SP-7B-RFT-ID_all.json)

The judge receives the image in its first turn. It scores cumulative correctness over sentence chunks, then the picker multiplies those scores. Every additional score below 1 reduces the product, and one grounding error can affect several scores for the same trace. Neither effect isolates the decisive visual premise. For example, a saved 7B sample that reverses the scale factor in a similar-rectangles problem receives a 0.977 final-step score despite a wrong answer. That is evidence of a missed error. Measuring how much the judge relies on the diagram would require changing the image while holding the trace fixed. [PRM scorer](../assist/prm.py) · [Aggregation code](../assist/report.py) · [Published PRM method](https://arxiv.org/abs/2509.23250)

Multiple choice is the best first test of the gate. On the 300 held-out 2B multiple-choice questions, voting missed 163 and a correct sample existed in 129 of those. Switching to the frozen PRM pick actually fixed 46 misses and broke 34 correct votes. On the 300 open-ended questions, a correct sample existed in only 57 of the 203 voting misses, and the PRM made 16 fixes and 20 regressions. The proposed gate works with the vote and PRM picks, so even a perfect gate could recover only those 46 multiple-choice misses in this historical split. [Per-question test data](../assist/assist_out/report_test_questions.jsonl)

## Proposed selection rule

1. Reproduce the vote and frozen PRM pick from the same eight saved samples. If they disagree, extract a pair of incompatible claims about the same visible target from the two selected traces. Start with printed labels on a named segment or angle and explicit marks such as right-angle squares, parallel arrows, and congruence ticks. Both traces must use the disputed fact in reaching their answers.
2. Turn the target into one neutral question for an independent image reader, such as “What expression is printed next to segment VU?” Supply the original diagram and the target question. The reader returns the observed label or mark, or `unreadable`. Hide the proposed values, answer choices, traces, and which answer won the vote.
3. Switch only when the observed fact matches the PRM trace and rules out the voting trace. Keep the vote when the observation is ambiguous, when the claims concern different targets, or when the disagreement is about a theorem, calculation, or inferred relation. Log the two claims and the observed fact for every proposed switch.

The main risk is a wrong reading that looks decisive. The earlier measurement pilot showed how easily a reader can hallucinate precise coordinates, and supplying even annotated facts in the prompt hurt 2B in a separate diagnostic. This method queries one visible label or mark for selection and leaves the solver's inputs as they were. GeoVerify-TTS instead varies the views used to generate candidates and checks reasoning and answers within the resulting traces. Explicit visual premise verification has published precedent. The proposed local experiment tests a narrower, disagreement-triggered rule using the saved candidates and the existing PRM pick. [Measurement pilot](../measure/README.md) · [Structure facts diagnostic](../facts/README.md) · [GeoVerify-TTS](../geoverify/geoverify_tts_pilot_guide.md) · [Explicit Visual Premise Verification](https://arxiv.org/abs/2603.16253)

## Proposed pilot and decision rule

Use 100 Geometry3K multiple-choice questions from the 2B Reason-RFT domain-shift run with eight saved samples per question. Fix the sample and the rules before inspecting individual outcomes, and keep repeated diagrams together if reserving a later evaluation set. The pilot should cover all 100 questions, including those where the gate never activates. Report vote accuracy, frozen PRM accuracy, gated accuracy, paired wins and losses, how often the reader abstains, and how often it contradicts a correct vote. Audit each switched premise against the original image and include the number and cost of reader calls. A blank-image control with the same questions can help test whether the reader gets the relevant information from the diagram.

**Go-on rule.** The gate must score at least 3 percentage points above both the vote of eight and the frozen PRM pick on the 100 pilot questions. Report paired wins and losses and treat any gain as a screening result on a previously studied benchmark. Freeze the reader and gate before a larger evaluation.

## Offline coverage audit

The current rule falls short of the coverage needed for a pilot. I reviewed the 80 cases on the 300-question held-out multiple-choice split where exactly one of the vote and the frozen PRM pick was correct. I reconstructed the two selected traces from the eight saved samples, the saved PRM scores, and the original choice lists. I screened source-masked trace pairs for conflicting claims about a visible label or mark, treating nearby cases as ambiguous, and inspected the public test diagrams for the 25 plausible or ambiguous cases and the two numeric-answer cases. The grading direction comes from the saved report. [Per-question scores](../assist/assist_out/report_test_questions.jsonl) · [Pinned Reason-RFT test data](https://huggingface.co/datasets/tanhuajie2001/Reason-RFT-CoT-Dataset/tree/cd50ce0)

| Trace screen | PRM fixes of wrong votes | PRM regressions on correct votes |
|---|---:|---:|
| Direct conflicting reading | 8 | 4 |
| Ambiguous, including inferred readings or a partly implicit premise | 7 | 6 |
| Outside the rule | 31 | 24 |
| Total | 46 | 34 |

An optimistic count of all **15** direct or ambiguous fixes and zero regressions gives 152/300, or **50.67%**. The saved PRM pick reached 149/300, or 49.67%. To lead by three points on this historical mix, the gate would need **21 net fixes** over the vote's 137 correct answers. This is a manual coverage estimate on the existing split. It gives every ambiguous fix the benefit of the doubt.

In the direct category, the original diagrams supported the PRM reading and contradicted the voting reading on five fixes and one regression. The corresponding manual replay is **141/300 (47.00%)**. It represents the switches found by manual inspection under the narrow rule.

| Question index | What the diagram shows | Effect of switching to PRM |
|---|---|---|
| 38 | The altitude is labeled 2 mm. The 3.6 mm label belongs to a slanted side. | Fix |
| 73 | The dashed height is labeled 10 in. The 12.2 in. label belongs to a side. | Fix |
| 261 | The 56° label is at J. The expression `3d − 2` is at M. | Fix |
| 345 | Segment WY has label `6x + 3`. The label `4x + 5` belongs to YX. | Fix |
| 390 | Angle P is labeled `x`. The label `x + 10` belongs to S. | Fix |
| 121 | The diagram gives AB as 15, which the PRM reads correctly. Its final answer is still wrong. | Regression |

The other direct cases were 78, 194 and 393 among fixes and 86, 271 and 397 among regressions. The ambiguous cases were 2, 49, 129, 174, 293, 337 and 349 among fixes and 54, 130, 225, 291, 338 and 343 among regressions. Question indices match the `i` field in the saved per-question scores.

Shared givens often leave the step that converts them into an equation as the real dispute. For example, question 33 has conflicting equations for congruent triangles with the same visible terms. Question 187 has the same proportion in both traces, followed by different invalid manipulations. Case 121 also shows that a correct local reading can coexist with a wrong solution. These cases motivate checking whether the candidate's equation follows from the diagram and whether its reported result satisfies that equation. The coverage audit gives a reason to explore that target, while the efficacy of such a verifier remains open.
