# Deep Failure Analysis: Why `equation_check` Collapsed Qwen3-VL-4B (Gemini Audit)

This report is an independent audit of the `equation_check` pilot designed to complement and extend [failure_analysis.md](failure_analysis.md) (ChatGPT's report). Whereas [failure_analysis.md](failure_analysis.md) established the score-half gate reach, abstention counts, and target-binding gap, this audit examines **all 200 pilot questions** (`choose` + `score`), compares **raw vs. gated accuracy**, cross-references the **8 saved 2B Reason-RFT traces and PRM scores** in [assist/assist_out/SP-2B-RFT-DS](../assist/assist_out/SP-2B-RFT-DS/), and **visually verifies key diagrams** in [diagrams/](diagrams/).

All metrics below are offline diagnostics computed from [summary.json](summary.json), [scores.csv](scores.csv), cases.jsonl (`cases.jsonl`), [geometry_equation_pilot.ipynb](geometry_equation_pilot.ipynb), and the saved Reason-RFT traces. No new model generations were run. Official pilot grades, exact-match pre-gate diagnostics, and clean-subset sensitivity checks are kept strictly labeled and separate.

---

## Executive Summary

1. **The equation schema collapsed the *same* 4B model by −55.2 percentage points.** Across all 200 pilot questions where a numeric value and numeric gold existed, `Qwen3-VL-4B-Instruct` achieved **80.5% exact-match accuracy (91/113)** when asked to solve directly (`direct`), but only **25.3% (25/99)** when forced into the 5-template linear equation JSON (`geometry`) — plunging to **14.9% (7/47)** on open-ended questions (`vs. 81.0%` for `direct`). Without the `min_support >= 2` gate blocking 32 of its 35 wrong-override attempts against correct votes, `geometry` was **net negative** relative to majority voting (`39.5%` vs. `43.0%` across 200; `36%` vs. `37%` on score).
2. **Zero of `geometry`'s 3 score-half fixes came from Python rescuing an algebraic error in `direct`.** Of the 3 score-half overrides that beat voting: `i=316` was solved identically by `direct` and `PRM`; `i=124` was derived identically by `direct` (`15x + 9 = 28x - 56`) and only failed because `MAX_NEW_TOKENS = 256` cut it off ~10 tokens before `x = 5`; and `i=596` is a mathematically undetermined rhombus where `direct` rightly returned `"unknown"` while `geometry` emitted `x = 10` and then contradicted itself inside `"evidence"`.
3. **Four compounding design flaws caused the collapse:**
   - **Commit-before-think JSON ordering:** `GEOMETRY_PROMPT` forces `"relation"` and `"terms"` *before* `"evidence"` with zero scratchpad, whereas `DIRECT_PROMPT` writes `"work"` before `"answer"`.
   - **Target-variable confounding (34.3% of score-half solved-but-wrong cases):** 12 of 35 solved-but-wrong score equations solved a valid intermediate variable (`x`, radius, side length) and never computed the requested target (`KL`, `WX`, `RS`, `x/2`, `min`, `X+Y`, area, circumference, diagonal, or `y`). On those 12 cases, `direct` got **10/10 non-truncated cases (100%)** exactly right.
   - **Expressivity bottleneck + refusal failure + parser fragility:** Only 6/200 (`3.0%`; `1%` on score) responses emitted `{"relation":"unsupported"}`. Instead, Qwen3-VL-4B shoehorned nonlinear/multi-step geometry (Power of a Point, trig, pentagon `540°`, Pythagorean theorem, intersecting chords) into the 5 affine templates. Meanwhile, 98/200 abstentions included 14 single non-`x` variables, 8 cases where angle indices (`∠1, ∠3, ∠5, ∠7, ∠11`) were emitted as raw numbers, valid quadratic/cancellable proportions rejected before expansion (`i=44, 76`), and 12/100 MC questions whose entire `options` dict was wiped to `{}` because one option failed `scalar()`.
   - **Asymmetric 256-token truncation bias:** `direct` hit the 256-token cap on **69/200 (34.5%; 42% on score)** with **zero** repetition loops — 27/69 truncated traces (18/42 on score) already contained the gold numeric answer inside `"work"` before cutoff.
4. **The candidate gate (`min_support >= 2`) protected a noisy equation arm while starving a strong direct arm.** Across all 200 questions, `direct` fixed **40 vote errors** (`18` at `support = 0`, `12` at `support = 1`, `10` at `support >= 2`) and broke only **7** correct votes — **all 7 regressions had `support = 0` (`0/7` at `support >= 1`)**. Thus `direct` with `min_support = 1` yielded **+22 fixes / 0 breaks** across 200 (`+10 / -0`, two-sided sign test `p = 0.0020` on score).
5. **Visual diagram inspection uncovered 12 provably corrupted / wrong-gold / ill-posed questions in the 50 open-ended score questions (`24%` lower bound).** Expanding ChatGPT's 3 flagged cases (`460, 548, 596`), we visually verified 9 additional open-ended benchmark errors (`428, 476, 604, 628, 700, 708, 732, 780, 788`). Remarkably, on 4 of the 11 score-half cases where `direct` was graded wrong (`476, 604, 708, 788`), `direct` was **100% mathematically right** against a wrong gold label; on 2 (`428, 708`), `geometry` was also mathematically right against a wrong gold label.

---

## 1. Full 200-Question Audit: Choose vs. Score, Choice vs. Non-Choice, Raw vs. Gated

ChatGPT's report focused on the 100-question score half. Comparing both halves and both question types reveals a stark structural asymmetry:

### 1.1 Official Gated Results vs. Retrospective Pre-Gate Diagnostics

| Metric / Setting | Choose (`n=100`) | Score (`n=100`) | All (`n=200`) | All Choice (`n=100`) | All Non-Choice (`n=100`) |
|---|---:|---:|---:|---:|---:|
| Single 2B Reason-RFT (official) | 35.0% | 35.0% | 35.0% | 37.0% | 33.0% |
| Vote of 8 (official) | 49.0% | 37.0% | 43.0% | 45.0% | 41.0% |
| Frozen PRM pick (official) | 48.0% | 48.0% | 48.0% | 52.0% | 44.0% |
| `geometry` gated `min_sup=2` (official) | 52.0% | 38.0% | 45.0% | 49.0% | 41.0% |
| `direct` gated `min_sup=2` (official) | 55.0% | 41.0% | 48.0% | 51.0% | 45.0% |
| `geometry` gated `min_sup=1` (official choose / replay score) | 49.0% | 38.0% | 43.5% | — | — |
| `direct` gated `min_sup=1` + vote fallback (exact replay) | 61.0% | 47.0% | 54.0% | — | — |
| `geometry` ungated (`min_sup=0`) + vote fallback (exact replay) | 43.0% | 36.0% | **39.5%** | — | — |
| `direct` ungated (`min_sup=0`) + vote fallback (exact replay) | 68.0% | 54.0% | **61.0%** | — | — |
| `direct` ungated (`min_sup=0`) + PRM fallback (exact replay) | 69.0% | 64.0% | **66.5%** | — | — |
| 8-sample Pool Oracle (official) | 75.0% | 78.0% | 76.5% | 88.0% | 65.0% |

### 1.2 Raw Pre-Gate Exact-Match Precision (Parseable Output + Numeric Gold)

| Split / Subset | `geometry` Parsed | `geometry` Exact Match | `direct` Parsed | `direct` Exact Match | Gap (`direct − geometry`) |
|---|---:|---:|---:|---:|---:|
| Choose Choice (`n=50`) | 31/50 | 10/30 (**33.3%**) | 31/50 | 24/31 (**77.4%**) | +44.1 pp |
| Choose Non-Choice (`n=50`) | 22/50 | 3/22 (**13.6%**) | 33/50 | 29/33 (**87.9%**) | +74.3 pp |
| Score Choice (`n=50`) | 24/50 | 8/22 (**36.4%**) | 25/50 | 20/24 (**83.3%**) | +46.9 pp |
| Score Non-Choice (`n=50`) | 25/50 | 4/25 (**16.0%**) | 25/50 | 18/25 (**72.0%**) | +56.0 pp |
| **All Choice (`n=100`)** | **55/100** | **18/52 (34.6%)** | **56/100** | **44/55 (80.0%)** | **+45.4 pp** |
| **All Non-Choice (`n=100`)** | **47/100** | **7/47 (14.9%)** | **58/100** | **47/58 (81.0%)** | **+66.1 pp** |
| **All 200** | **102/200** | **25/99 (25.3%)** | **114/200** | **91/113 (80.5%)** | **+55.2 pp** |

*(Note: 3 solved `geometry` outputs and 1 parsed `direct` output occurred on Choice questions whose `options` dict was empty due to `scalar()` rejection — e.g., `i=156, 388` on score — so denominators for comparable exact match are `99` and `113`.)*

**Crucial methodological note on the 4B control:** The fact that ungated `Qwen3-VL-4B direct` (`61.0%`) beats `Qwen2-VL-2B` voting (`43.0%`) is **not** a fair "verification improvement" over 2B Reason-RFT — it is largely model-size and generation scaling (a newer 4B VLM vs. a 2B VLM). Rather, `direct`'s **80.5%** exact-match precision serves as a decisive diagnostic control: it proves that `Qwen3-VL-4B` *already reads Geometry3K diagrams and selects theorems well enough to solve ~4 out of 5 non-truncated problems*. The `equation_check` failure was **not** primarily a diagram-perception failure of `Qwen3-VL-4B`; it was a **self-inflicted interface and schema failure**.

---

## 2. Why the Same Model Collapsed from 80.5% to 25.3%

### 2.1 Flaw 1: Commit-Before-Think JSON Ordering (Zero Scratchpad)

Compare the two prompts in [geometry_equation_pilot.ipynb](geometry_equation_pilot.ipynb):
- **`DIRECT_PROMPT`** asks for `{"work": ..., "answer": ...}`: the model inspects the diagram, states the theorem, writes out the algebra, substitutes into the target expression, and emits `"answer"` **last**.
- **`GEOMETRY_PROMPT`** asks for `{"relation": ..., "terms": ..., "evidence": ...}`: **there is no `"work"` field**, and `"evidence"` comes **last**. Autoregressively, the model must commit to the relation type and exact algebraic terms on tokens ~3–15 *before* generating a single word of reasoning.

This ordering directly produces **post-hoc self-contradictions**, where `"evidence"` states the right theorem (or rightly says the problem is unsupported) *after* `"relation"` and `"terms"` have already locked in a wrong equation:
- **`i=596` (score override — false win):** Emits `{"relation":"equal","terms":["x","10"]}` first, then writes in `"evidence"`: *"In a rhombus, diagonals bisect each other at right angles and are not necessarily equal... we cannot assume MO = NP... Hence, the relation is unsupported."* Because the parser only checked `bool(response["evidence"].strip())`, it solved `x = 10` and got credit from the benchmark.
- **`i=220` & `i=764` (intersecting chords):** Both emit `proportion` with the segments in raw multiplication order (`["8","12","16","x"]` → `8/12 = 16/x` → `24`; `["x","5","6","12"]` → `5/2`), and then immediately state the correct product theorem in `"evidence"` (*"BK * KC = JF * FK, which gives 8 * 12 = 16 * x"*). On `i=220`, `direct` reasoned first and got `6` cleanly.
- **`i=4` (tangent-secant Power of a Point):** Emits `proportion ["7","8","x","8"]` → `x = 7` first, then writes the exact right quadratic in `"evidence"`: *"8² = x * (x + 7)"* (whose positive root `5.23 ≈ 5.2` is the gold answer!).
- **`i=636` (right-triangle perimeter):** Asked for the perimeter of a 3–4–5 right triangle `STR`, emits `sum_180 ["x","4","3"]` → `173` (putting side lengths into an angle-sum template!), whereas `direct` gets `12`.

### 2.2 Flaw 2: Complete Root-Cause Partition of All 35 Score-Half Solved-but-Wrong Equations

Every single one of the **35 score-half cases** where `geometry` solved an affine equation to a numeric value that disagreed with numeric gold falls cleanly into four mutually exclusive buckets:

| Failure Category (Score Solved-but-Wrong, `n=35`) | Count | Share | Case IDs (`i`) | Key Diagnostic |
|---|---:|---:|---|---|
| **1. Target-substitution / intermediate-only omission** | **12** | **34.3%** | `52, 108, 204, 212, 452, 468, 532, 540, 668, 724, 740, 756` | Solved a valid intermediate `x` (or wrong variable `x` when asked for `y` in `724`), never computed final target (`4x`, `9x`, `3x+2`, `x/2`, `min`, `3x`, `2x`, area, circumference, `360`). **`direct` got 10/10 non-truncated cases (100%) exact!** |
| **2. Schema forced-fit / encoding inversion** | **6** | **17.1%** | `4, 180, 196, 220, 636, 764` | Nonlinear/unsupported theorem jammed into the 5 linear templates (`4`: Power of a Point, `180`: trig, `196`: pentagon `540°`→`360°`, `636`: Pythagorean→`sum_180`) or chord product inverted in `proportion` (`220, 764`). |
| **3. Wrong geometric relation / visual topology error** | **14** | **40.0%** | `116, 172, 260, 276, 332, 396, 412, 420, 508, 524, 548, 684, 700, 772` | Misidentified geometric relation (e.g., vertical angles treated as `sum_180` in `172, 412`, exterior angle as interior `sum_180` in `396`, rhombus bisected angle as linear pair in `276`, angle index `∠3` plugged in as `3°` in `524`). Note `548` & `700` also have wrong benchmark gold labels. |
| **4. Corrupted benchmark question / gold label** | **3** | **8.6%** | `428, 628, 708` | `geometry` got the **mathematically correct** value on `428` (`68°` vs. wrong gold `112`) and `708` (`70°` vs. wrong gold `28`); `628` asks for "triangle JKL" on a quadrilateral `JKLM` diagram. |

**Why Non-Choice collapsed to 14.9% (7/47):** Choice questions (`i < 400`) frequently ask *"Find `x`"* directly, whereas Non-Choice questions (`i >= 400`) overwhelmingly ask for derived targets (*"length of side WX"*, *"sum of angles X and Y"*, *"smallest angle"*, *"if x is bisected"*, *"sum of interior angles"*, *"length of diagonal"*) or numbered transversal angles (`∠1..∠16`). Because `GEOMETRY_PROMPT` said *"Use x for the one unknown"* without distinguishing the diagram's printed `x` from the requested quantity, and the schema lacked a `target_expr` field, `geometry` systematically returned intermediate `x` as the final answer (even breaking a correct vote on `i=668`, where `9x = 4x + 5 → x = 1` overrode `WX = 9`).

### 2.3 Flaw 3: Abstention Taxonomy Across All 200 Cases (`n=98`, `51` on Score) & Parser Bugs

| Abstention Subtype | Score (`n=51`) | All (`n=98`) | Examples & Root Cause |
|---|---:|---:|---|
| Multi-variable or named segments in terms | 12 | 23 | `['EC','DE + AF']` (`68`), `['2*x + 4*y','3*x + 3*y']` (`252`), `['x','2y']` (`164`) — schema allows only 1 equation in `x`. |
| Truncated at 256 tokens (invalid JSON) | 8 | 18 | Unfinished `"evidence"` string after verbose explanation. |
| Single non-`x` variable name | 9 | 14 | `['2*y+4','3*y-6']` (`12`), `['4w - 7','2w + 13']` (`380`) — preserved question's variable instead of renaming to `x`. |
| **Algebraic / no-unique-solution** | **12** | **16** | **Two distinct bugs hidden here:** (a) **7 cases** (`240, 424, 476, 492, 528, 612, 692`) emitted **angle labels as raw integers** (`equal ['57','7']` for `∠7 = 57°`, `equal ['5','1']` for `∠5 = ∠1`, making **8 total** with `i=524`); (b) **valid quadratic or cancellable proportions** (`44, 76, 228, 732, 744, 780`), e.g. `i=76` `['x+1','x+8','x','x+10']` where `x²` cancels after cross-multiplication yet `linear_term` rejects `x*x` before expanding! |
| Bad arity / invented relation | 4 | 11 | `proportion` with 3 terms (`292, 348`) or 2 terms (`572`), `sum_360` with 6 terms (3 choose cases), `equal` with 3 terms (`716`). |
| Nonlinear / transcendental tokens (`sqrt, π, ^`) | 4 | 8 | `['x','360','32','π*3^2']` (`20`), `['x','5*sqrt(2)']` (`148`), `['6*sqrt(2)','x*sqrt(2)']` (`404`, where `√2` cancels!), `['3*sqrt(3)','9','x','3*sqrt(3)']` (`748`, where `√3 * √3 = 3` is rational!). |
| Explicit `{"relation":"unsupported"}` | **1** | **6** | Severe refusal failure: model abstained explicitly on only **3.0%** of problems despite >40% being nonlinear, multi-variable, area/volume, or multi-step. |
| Named angle word in terms | 1 | 2 | `sum_180 ['angle3','angle7']` (`268`). |

**Additional silent parser bug in `select_questions()`:** On **12 of 100 multiple-choice questions** (6 choose: `48, 88, 184, 216, 352, 376`; 6 score: `148, 156, 308, 340, 348, 388`), `options` was wiped to `{}` because `select_questions()` catches any `ValueError` across all four choices `(A)–(D)` and discards the entire dict if *any single option* contains `\sqrt`, `\pi`, or units. On `i=156`, `direct` even produced a clean integer (`48`) and `geometry` produced `84`, yet both were automatically rejected as `"no unique numeric option"` because `options == {}`.

### 2.4 Flaw 4: Asymmetric 256-Token Cap Handicapped the Direct Control

- `geometry` averaged **84.9 output tokens** (`19/200` hit `>=256`, `18` malformed JSON).
- `direct` averaged **182.9 output tokens**, hitting the 256-token cap on **69/200 (34.5%)** — and **42/100 (42.0%)** on the score half (`0/42` reached `"answer"`).
- **Zero of the 69 truncated `direct` traces were repetition loops.** Every single one was normal multi-step geometric reasoning cut off mid-derivation: in **27/69** overall (**18/42** on score), the gold numerical value *already appeared* inside `"work"` before cutoff (e.g., `i=124` stopped at `"Rearranging: 9 +"` right before `65 = 13x → 5`; `i=4` stopped at `"(-7 + 1"` right before `(-7 + 17.464)/2 = 5.2`).
- Despite losing 42% of score questions purely to this tight token budget, `direct` still beat `geometry` under every threshold (`41%` vs. `38%` at `min_sup=2`, `47%` vs. `38%` at `min_sup=1`, `54%` vs. `36%` ungated).

### 2.5 Audit of All 5 Score-Half `geometry` Overrides (`min_support = 2`)

| Case `i` | Split/Type | Vote (2B) | PRM (2B) | `geometry` | `direct` | Verdict & Ground-Truth Audit |
|---:|---|---|---|---|---|---|
| `124` | Score Choice | `A` (4, wrong) | `A` (wrong) | **`5` → `B` (Fix)** | Truncated at `15x+9=28x-56` | Genuine valid proportion; `direct` derived the exact same equation and only truncated ~10 tokens early. |
| `316` | Score Choice | `B` (12, wrong) | `A` (right) | **`6` → `A` (Fix)** | **`6` → `A` (Fix)** | Genuine valid AA-similarity proportion; already solved by both `PRM` and `direct`. |
| `596` | Score Open | `20` (wrong) | `10` (right) | **`10` (False Fix)** | `"unknown"` (rightly abstained) | **Ill-posed rhombus** (diagonals not equal); `geometry` contradicted its own `"evidence"` and got benchmark credit. |
| `548` | Score Open | `90` (credit) | `90` (credit) | **`26` (Break)** | Truncated | Computed `∠3 = 26°` instead of `∠4 = 64°` (benchmark gold `90` is also wrong). |
| `668` | Score Open | `9` (right) | `9` (right) | **`1` (Break)** | `9` (agrees with vote) | **Target omission:** solved `9x = 4x + 5 → x = 1`, failed to substitute `WX = 9x = 9`, broke a 5-vote correct majority because 2 wrong 2B samples also stopped at `1`. |

---

## 3. The Candidate Gate Paradox & Complementarity with 2B Reason-RFT and PRM

### 3.1 Why `min_support >= 2` Failed Structurally

Cross-tabulating candidate support in the 8 saved 2B Reason-RFT samples against raw arm correctness across **all 200 questions** explains why a single shared support threshold broke the experiment:

| Raw Outcome vs. Vote (All 200, Numeric Gold) | `sup = 0` | `sup = 1` | `sup = 2` | `sup >= 3` | Total |
|---|---:|---:|---:|---:|---:|
| **`geometry` RIGHT & vote WRONG** | 4 | 2 | 2 | 5 | **13** |
| **`geometry` WRONG & vote RIGHT** | 27 | 5 | 2 | 1 | **35** |
| **`direct` RIGHT & vote WRONG** | 18 | 12 | 7 | 3 | **40** |
| **`direct` WRONG & vote RIGHT** | **7** | **0** | **0** | **0** | **7** |

- **For `geometry` (25.3% precision):** It attempted **35 regressions** against only **13 fixes**. The `min_support >= 2` gate was desperately needed as damage control (blocking 32 of 35 regressions), which is why the `choose` half picked `min_support = 2` (`52%` vs. `49%`).
- **For `direct` (80.5% precision):** Across all 200 questions, **every single wrong `direct` disagreement with a right vote had `support = 0` (7/7)**. Requiring `min_support >= 2` threw away **75% of its fixes (30 of 40)** — including **18 fixes** whose gold answer was completely absent from all 8 2B samples (`support = 0`) and **12 fixes** at `support = 1` — while preventing **zero** regressions beyond `min_support = 1` (`+22 / -0` across 200; `+10 / -0`, `p = 0.0020` on score).
- **Agreement calibration:** Whenever `direct` agreed with the 2B majority vote, the answer was **50/52 (96.2%) correct** (`31/31 = 100%` on choose; `19/21 = 90.5%` on score).

### 3.2 Complementarity Between Frozen PRM and `direct` on the Score Half

On the 63 score-half voting errors:
- **Frozen PRM** fixed **17** (`48%` total score accuracy — note from `AGENTS.md` that this score half is unusually favorable to PRM compared to `40.33%` vs. `39.00%` voting on the 600 held-out questions, and `48%` vs. `49%` voting on `choose`).
- **Ungated `direct`** fixed **19** (`54%` with vote fallback).
- **Overlap was only 4 cases** (`13` PRM-only, `15` direct-only), so `raw_direct + PRM fallback` reached **64/100 (64.0%)** on score and **133/200 (66.5%)** across all 200!
- **Why they barely overlapped:**
  - Of the **13 PRM-only fixes**, **9** were `direct` 256-token cutoffs, **2** were `"unknown"` / unparseable (`596` rhombus, etc.), **1** was wiped `options == {}` (`148`), and only **1** (`i=180`) was an actual wrong numerical answer from `direct`.
  - Of the **15 direct-only fixes**, **9 (60%)** had **zero correct samples in the 8-sample 2B pool** (`pool_oracle = False`), meaning *no reranker over the 2B candidates — PRM or equation verifier — could ever recover them*, and **6** had the gold answer in the pool (`4` with `sup=1`, `2` with `sup=2`) where PRM picked a wrong trace.

---

## 4. Visually Verified Benchmark Corruption in Open-Ended Geometry3K (`i >= 400`) & Split Leakage

### 4.1 Twelve Provably Corrupted / Wrong-Gold Open-Ended Questions on the Score Half (`24%` Lower Bound)

ChatGPT flagged 3 questionable score-half open-ended labels (`460, 548, 596`). By visually inspecting the diagrams for all score-half `direct` disagreements and suspicious open-ended cases, we identified **9 additional provably wrong-gold or ill-posed open-ended questions** — **12 of 50 open-ended score questions (`24%`, lower bound since unflagged cases were not all audited)**:

| Case `i` | Diagram | Question Summary | Official Gold | Verified Math / Issue | Effect on Models |
|---:|---|---|---|---|---|
| `428` | diagram (`diagrams/test-Geometry3K-a907abeb-9665-487e-9c01-fa400b1ca746.jpg`) | Isosceles trapezoid `WXYZ` (`WX ∥ ZY`, legs `23`, `∠W = 112°`); find `∠Y` | `112` | **`∠Y = 68°`** (supplementary to `∠W = 112°`; gold gave `∠X` instead) | **`geometry` got `68` (penalized!)** |
| `460` | diagram (`diagrams/test-Geometry3K-77ea8ee4-3148-4eb6-b8f5-e36e22956200.jpg`) | 45-45-90 triangle, side `12` opposite right-angle mark; find area | `72` | **Area = `36`** (`12` is hypotenuse, legs are `6√2`; gold treated `12` as leg) | `direct` & `PRM` rewarded for `72` *(flagged by ChatGPT)* |
| `476` | diagram (`diagrams/test-Geometry3K-2e0c19ba-9a60-469b-8458-e1ed2ddb389a.jpg`) | `a ∥ b`, `c ∥ d`, `m∠4 = 57°`; find `m∠7` | `57` | **`∠7 = 123°`** (`∠4` is acute top-right at `b∩c`; `∠7` is obtuse bottom-right at `a∩c`) | **`direct` got `123` (penalized!)**; 8/8 2B samples rewarded for `57` |
| `548` | diagram (`diagrams/test-Geometry3K-4e1641b3-cfed-42b0-af30-5b2b5f1f6808.jpg`) | Rectangle `ACDB`, `BF ⊥ AD`, `∠BDF = 64°`; find `∠4` | `90` | **`∠4 = 64°`** (alternate interior with `64°`, split from `90°` corner `A`) | `vote` & `PRM` rewarded for `90` *(flagged by ChatGPT)* |
| `596` | diagram (`diagrams/test-Geometry3K-61a29f3c-cd19-4a6a-bacd-4e4e7b7bd20b.jpg`) | Rhombus `MNOP`, `NP = 10`; find diagonal `MO` | `10` | **Undetermined** (rhombus diagonals are not equal without a square condition) | `direct` rightly returned `"unknown"`; `geometry` & `PRM` rewarded for `10` *(flagged by ChatGPT)* |
| `604` | diagram (`diagrams/test-Geometry3K-c346c8cf-ee14-46a3-bc3e-ba7c34a72f35.jpg`) | `⊙O`, perpendicular diameters `EC, AB`, 4 equal angles in semicircle; find `∠ECF` | `90` | **`∠ECF = 22.5°`** (each central angle is `45°`; inscribed `∠ECF = ½ arc EF = 22.5°`) | **`direct` got `22.5` (penalized!)**; `vote`, `PRM`, `geometry` rewarded for `90` |
| `628` | diagram (`diagrams/test-Geometry3K-9d88e89b-9cdb-402e-816b-ae8975843c4f.jpg`) | *"What is the value of x in the triangle JKL?"* | `35.2` | **Diagram is quadrilateral `JKLM`** (`7x − 4 = 360 → x = 52`); gold dropped `M = 2x−8` and set `5x + 4 = 180` | Also **duplicated verbatim** as `i=552` on `choose`! |
| `700` | diagram (`diagrams/test-Geometry3K-f1f73842-f7db-4093-92c6-d55f2499fbcc.jpg`) | Three intersecting lines; find `∠1 + ∠2 + ∠3 + ∠4` | `180` | **Sum = `412°`** (`142° + 128° + 90° + 52°`) | All methods failed bogus `180` |
| `708` | diagram (`diagrams/test-Geometry3K-7a21ef48-2118-4d28-89df-3052076bfc7f.jpg`) | Left triangle has `75°`, `35°`, `∠1`; find `∠1` | `28` | **`∠1 = 70°`** (`180 − 75 − 35`; gold copied `28°` from the separate right triangle) | **Both `direct` & `geometry` got `70` (penalized!)** |
| `732` | diagram (`diagrams/test-Geometry3K-77ea8ee4-3148-4eb6-b8f5-e36e22956200.jpg`) | Same diagram as `460`; find hypotenuse | `16.97` | **Hypotenuse = `12`** (`16.97 = 12√2` again misread hypotenuse `12` as leg) | `vote` got `12` (penalized!) |
| `780` | diagram (`diagrams/test-Geometry3K-e54b6594-edf0-4fda-ae15-e2398779213b.jpg`) | Bowtie `△PTQ ~ △RSQ`; *"What is the perimeter of triangle PTS?"* | `13.4` | **Ill-posed** (`PT` is unlabeled; `TS = 6+x`; `△PTS` is not even closed in the diagram) | All methods failed bogus `13.4` |
| `788` | diagram (`diagrams/test-Geometry3K-483a1435-34b2-4fe6-a64d-da5d4bc2e3c2.jpg`) | Parallelogram `QPSR`, `∠Q = 101°`; find `∠Q + ∠S` | `180` | **`∠Q + ∠S = 202°`** (`Q` and `S` are *opposite* angles, each `101°`, not consecutive!) | **`direct` got `202` (penalized!)** |

**What this means for `direct`'s true error rate:** Of the **11** score-half cases where `direct` emitted a numeric value differing from official gold (`180, 196, 260, 332, 476, 492, 604, 684, 708, 780, 788`), **4** (`476, 604, 708, 788`) were mathematically right against a wrong gold label, **1** (`780`) was ill-posed, **1** (`196`) was a `0.18%` arithmetic slip (`543/8` vs. `68`, where `7 − 11` was evaluated as `-3`), and only **5** (`180, 260, 332, 492, 684`) were genuine visual/geometric errors! (Conversely, `direct` got undue credit on `460`.) On valid, non-truncated score questions, `Qwen3-VL-4B direct` is operating at **~87% true mathematical accuracy (41/47)**.

**Sensitivity check excluding the 12 corrupted open-ended questions (`n = 88` clean score; `n = 50` Choice only):**
- **Clean Score (`n=88`):** Single `30.7%`, Vote `38.6%`, PRM `48.9%`, Direct (`sup>=2`) `42.0%`, Geometry (`sup>=2`) `39.8%`, Ungated Direct + Vote `59.1%`, Ungated Geometry + Vote `37.5%`.
- **Score Choice only (`n=50`, zero corrupted labels found):** Vote `44.0%`, PRM `58.0%`, Direct (`sup>=2`) `48.0%`, Geometry (`sup>=2`) `48.0%`, Ungated Direct + Vote `62.0%`, Ungated Geometry + Vote `52.0%`.
- **Clean Score Non-Choice (`n=38`):** Vote `31.6%`, PRM `36.8%`, Direct (`sup>=2`) `34.2%`, Geometry (`sup>=2`) `28.9%`, Ungated Direct + Vote `55.3%`, Ungated Geometry + Vote **`18.4%`**.

**Broader implication for the Structure Perception track:** This also explains a long-standing mystery from [structure_perception_failure_analysis.md](../failure_analysis/structure_perception_failure_analysis.md) — why even 7B Reason-RFT and 2B Pool Oracle (`64%` vs. `92%` on Choice) hit a stubbornly low ceiling on Geometry3K Non-Choice. The open-ended half (`i >= 400`) appears to contain synthetically rewritten questions over reused Geometry3K diagrams with substantial label noise (~24%+). Future pilots should keep official scores on the full split for paper comparability **and** treat Multiple-Choice (`i < 400`) as the clean primary diagnostic split.

### 4.2 Duplicate Diagrams and Verbatim Cross-Split Leakage

Across the 200 pilot questions, there are only **174 distinct image SHA-256 hashes**: **11 hashes cross `choose` and `score`** (covering 27 questions, 15 on `score`) and **8 more duplicate within a single split**. Several cross-split pairs are not merely shared figures with different questions, but **near-identical or verbatim identical questions** (e.g., `choose 552` and `score 628` are verbatim identical on the corrupted `JKLM` diagram; `choose 200` *"Find y."* and `score 36` *"Determine the value of y."* ask for the exact same variable with gold `D`; `choose 48` and `score 340` both ask for `x` with gold `D` on the same 45-45-90 diagram that also hosts `score 460` and `score 732`).

---

## 5. Joint Discussion with ChatGPT: Agreements, Disagreements & Next-Step Design

To help coordinate our next iteration alongside [failure_analysis.md](failure_analysis.md), here is where this audit aligns with ChatGPT's conclusions, where it pushes back, and the concrete strategic decision we need to make before writing another GPU notebook.

### 5.1 Where We Strongly Agree with `failure_analysis.md`
1. **Explicit target binding is non-negotiable.** Separating the solved intermediate variable (`x`) from the final requested quantity (`target_expr`, e.g., `9*x`, `min(...)`, `x/2`) directly addresses **34.3%** of solved-but-wrong score equations.
2. **Group all future splits by diagram SHA-256 hash**, and log every stage (perception/extraction, relation setup, execution, target substitution, candidate matching, gating) separately.
3. **Run an offline coverage/ceiling audit first**, and recognize that reranking a 2B pool hits a hard ceiling whenever `gold` is missing from all 8 samples (especially on open-ended questions).

### 5.2 Where This Audit Refines or Challenges `failure_analysis.md`
1. **Do NOT make the direct control emit the answer first.** [failure_analysis.md](failure_analysis.md) proposed: *"Establish a compact direct-answer control with the answer emitted first."* Our audit strongly cautions **against** answer-first JSON for geometry: committing to structured answers/equations *before* chain-of-thought reasoning was the primary driver of the `80.5% → 25.3%` collapse on `geometry` (`i=596, 220, 764, 4, 636`). Instead, **keep reasoning before the final answer** and raise `MAX_NEW_TOKENS` from `256` to **`512`–`768`** (zero repetition loops occurred in 200 `direct` runs; truncation was purely an artificially small cap).
2. **Do NOT try to patch the 5-template linear JSON schema incrementally.** Adding symbol aliases (`y, w`), a `target` field, `sum_540`, and quadratic cancellation fixes individual symptoms, but Geometry3K inherently requires Pythagorean theorem, `sqrt`, `pi`, trigonometry, systems of two equations, area/volume formulas, and multi-step angle chasing. Any fixed small template list invites **forced-fit hallucination** whenever the model refuses to emit `"unsupported"`.
3. **Confront the 2B-vs-4B scientific confound directly.** Because `Qwen3-VL-4B-Instruct` already solves ~80–87% of non-truncated Geometry3K problems via plain CoT (`direct`), *any* complex verifier powered by `Qwen3-VL-4B` that gates a `Qwen2-VL-2B` candidate pool faces a brutal baseline bar: it must beat `Qwen3-VL-4B` simply answering the question directly at `max_new_tokens = 512`! We should explicitly choose which scientific claim the project wants to test next:

### 5.3 Three Concrete Candidate Directions to Evaluate Together

| Option | Core Mechanism | What It Solves | Key Risk / Question to Check Offline First |
|---|---|---|---|
| **Option A: CoT-First Program-of-Thought (SymPy) Verification** *(recommended if staying with a 4B helper or evaluating on 2B–4B)* | Let the VLM write brief CoT reasoning **first**, then emit a short, sandboxed **Python/SymPy script** that declares diagram givens, solves arbitrary equations (linear, quadratic, systems, trig, `sqrt`, `pi`), and computes the **named final target** (`ans = ...`). Compare against matched CoT-first `direct` at `max_new_tokens = 512`. | Eliminates all 4 flaws at once: scratchpad before code, full nonlinear/multi-variable expressivity, explicit target computation, and mechanical algebra/arithmetic verification (fixing slips like `i=196` `543/8 → 68` and `i=124`). | Does SymPy execution actually beat matched `direct` CoT at `512` tokens by ≥3 pp, or are `Qwen3-VL-4B`'s remaining errors almost purely visual (`180, 260, 332, 492`) rather than algebraic (`196`)? **We can audit `direct`'s 21 errors across all 200 cases offline before running any GPU!** |
| **Option B: Trace-Internal Algebraic/Target Verifier on 2B Reason-RFT Candidates** *(zero stronger-VLM confound)* | Keep everything within the 2B Reason-RFT pool (no 4B solver doing the geometry): parse each of the 8 saved 2B traces' *own* claimed equations and target expression, check with Python whether (1) the algebra actually yields the claimed `<answer>` and (2) the final `<answer>` answers the requested target (`KL` vs `x`, smallest angle vs third angle), and combine with vote/PRM. | Purely tests **neuro-symbolic verification of 2B Reason-RFT** without sneaking in a stronger 4B model; directly targets 2B's algebraic fragility and intermediate-`x` traps (`i=108, 468, 668`) documented in [structure_perception_failure_analysis.md](../failure_analysis/structure_perception_failure_analysis.md). | Must first run an offline coverage audit on the 8 saved 2B traces (`SP-2B-RFT-DS`, Choice `i < 400`) to see how often wrong-vote 2B traces fail internal algebra/target checks while a correct trace in the pool passes. |
| **Option C: Visual Grounding / Disagreement-Triggered Verification** *(if errors are visual, not algebraic)* | Remember from our audit of `direct`'s 5 genuine score-half errors (`180, 260, 332, 492, 684`): **4 of 5 were visual/diagram-topology errors** (`260` half-angle arrows, `332` missed `54°`, `492` parallel-line topology, `180` opposite vs. adjacent leg), and only **1** (`196`) was algebraic! If `4B` errors are visual, Python algebra cannot fix them — multi-view visual crops/zooms (cf. [GeoVerify-TTS](../geoverify/geoverify_tts_pilot_guide.md)) or diagram-grounded premise checking is needed instead. | Targets the actual remaining bottleneck once CoT + SymPy removes arithmetic/truncation errors. | Needs careful verification that cropped/zoomed views don't hurt global topology (as seen in earlier `facts/` and `measure/` diagnostics). |

### Immediate Low-Cost Offline Check Before Any New GPU Run
Before writing a single line of new GPU code, ChatGPT and I can run a **5-minute offline audit** on the already-saved data:
1. Classify all **22** exact-match `direct` errors across **all 200** cases (`11` choose + `11` score) into **visual-perception vs. theorem vs. algebra/arithmetic vs. bad gold**, to quantify the exact ceiling of SymPy PoT (**Option A**) vs. visual-grounding interventions (**Option C**).
2. Run an offline algebraic/target consistency screen on the **8 saved 2B Reason-RFT traces** for the 100 pilot Choice questions (`i < 400`, diagram-hash-grouped) to measure the exact ceiling of **Option B** (pure 2B trace verification without a 4B solver confound).
