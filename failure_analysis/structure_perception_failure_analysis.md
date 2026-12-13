# Reason-RFT on Structure Perception: Empirical Failure Analysis & Limitations

## 1. Context & Experimental Setup

**Paper:** *Reason-RFT: Reinforcement Fine-Tuning for Visual Reasoning of Vision Language Models* (NeurIPS 2025).\
**Core Method:** Two-stage post-training on `Qwen2-VL-2B-Instruct` and `Qwen2-VL-7B-Instruct`:
- **Stage 1 (CoT-SFT Activation):** Supervised fine-tuning on 1,600 CoT samples distilled from GPT-4o / Gemini-Pro (`LR=1e-5`, 1 epoch, full model).
- **Stage 2 (GRPO RL Enhancement):** Group Relative Policy Optimization on 4,500 non-CoT Structure Perception samples (`LR=1e-6`, **5 epochs**, `Max Compl. Length = 512`, `G = 8` rollouts for 2B, `G = 4` rollouts for 7B, KL penalty to reference policy `π_CoT`).
- **Reward Function:** `R(a_i) = R_format(a_i) + R_acc(a_i)`
  - `R_format`: binary `1` if output strictly matches `<think>...</think><answer>...</answer>`, else `0`.
  - `R_acc` (Discrete / Multiple-Choice): binary exact match (`1` or `0`).
  - `R_acc` (Mathematical / Open-ended): tolerance-based **soft cosine reward** with exact-match threshold `ε₁ = 0.05` (5% relative error) and partial-reward upper bound `ε₂ = 0.20` (20% relative error).
- **Baselines:** `Zero-Shot` (base instruct model), `ANS-SFT`, `CoT-SFT`, `Reason-RFT-Zero` (Stage-2 GRPO directly from base model, skipping Stage-1 CoT-SFT), and `Reason-RFT` (Stage-1 + Stage-2).

**Structure Perception (SP) Datasets:**
- **In-Domain (ID):** `GeoMath-4K5` (4,500 train / **820 test** samples, filtered from Math360K + Geo170K; contains both multiple-choice and open-ended non-choice questions).
- **Domain-Shift (DS):** `Geometry3K` (**800 test** samples: 400 multiple-choice + 400 open-ended non-choice formal Euclidean geometry problems).

---

## 2. Reproduced Benchmark Results & The Headline Paradox

All numbers below are from reproduced evaluations of the authors' official released checkpoints (`tanhuajie2001/Reason-RFT-*`), which closely match Table 1 and Appendix Tables 14–15 of the paper.

| Model | ID Overall (`n=820`) | ID Choice | ID Non-Choice | DS Overall (`n=800`) | DS Choice (`n=400`) | DS Non-Choice (`n=400`) | Cut-offs (ID / DS) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Qwen2-VL-2B Zero-Shot** | 26.22 | 36.58 | 20.31 | 20.12 | 39.25 | 1.00 | 7 / 5 |
| **Qwen2-VL-2B Reason-RFT-Zero** | 47.56 | **63.09** | 38.70 | 32.75 | **43.50** | 22.00 | 0 / 1 |
| **Qwen2-VL-2B Reason-RFT** | **48.78** | 61.07 | **41.76** | **35.62** | 40.75 | **30.50** | 10 / 36 |
| **Qwen2-VL-7B Zero-Shot** | 42.93 | 53.69 | 36.78 | 43.38 | 61.00 | 25.75 | 0 / 1 |
| **Qwen2-VL-7B Reason-RFT-Zero** | 55.12 | 70.81 | 46.17 | **55.75** | **68.75** | **42.75** | 2 / 2 |
| **Qwen2-VL-7B Reason-RFT** | **58.78** | **79.19** | **47.13** | 49.38 | 56.75 | 42.00 | 2 / 25 |

*(Paper reference for SFT-only baselines on 7B: `ANS-SFT` gets ID 51.34 / DS 25.38; `CoT-SFT` gets ID 50.49 / DS 33.00 — with DS Choice crashing to 6.50% at step 100 and 29.25% at step 1600.)*

### Key Empirical Anomalies
1. **Stage-1 CoT-SFT degrades 7B Domain-Shift generalization:** Structure Perception is the *only* task in the paper where `7B-Reason-RFT` loses to `7B-Reason-RFT-Zero` under domain shift (`49.38%` vs `55.75%`, **-6.37%**).
2. **Severe DS Choice collapse:** On Geometry3K multiple-choice questions, `7B-Reason-RFT` (`56.75%`) drops **-12.00% below `7B-Reason-RFT-Zero` (`68.75%`)** and even **-4.25% below `7B-Zero-Shot` (`61.00%`)**. At 2B, `Reason-RFT` also trails `Reason-RFT-Zero` on *both* ID Choice (`61.07%` vs `63.09%`) and DS Choice (`40.75%` vs `43.50%`).
3. **Low open-ended ceiling:** Even at 7B, open-ended (Non-Choice) accuracy stalls around **42.0%–42.8% on DS** and **46.2%–47.1% on ID** for both `ZERO` and `RFT`.

---

## 3. Quantitative Trace Audit of Predictions

Automated pattern analysis across all reproduced Structure Perception prediction traces (`preds/SP-*.jsonl`):

| Run | N | Avg Chars | Length Cut-offs (`finish=length`) | Repetition Loops (≥3× same sentence) | `"original / given / provided answer"` Leak | Self-Doubt / `"doesn't match"` / `"mistake"` | `"let's assume"` Guessing |
|---|---:|---:|---:|---:|---:|---:|---:|
| `SP-2B-ZERO-ID` | 820 | 149.4 | 0 | 0 | 0 | 0 | 0 |
| `SP-2B-RFT-ID` | 820 | 546.2 | 10 (1.2%) | 10 | 17 (2.1%) | 16 (2.0%) | 13 (1.6%) |
| `SP-7B-ZERO-ID` | 820 | 297.1 | 2 (0.2%) | 2 | 0 | 0 | 0 |
| `SP-7B-RFT-ID` | 820 | 542.8 | 2 (0.2%) | 2 | 32 (3.9%) | 26 (3.2%) | 27 (3.3%) |
| `SP-2B-ZERO-DS` | 800 | 145.8 | 1 (0.1%) | 0 | 0 | 0 | 0 |
| `SP-2B-RFT-DS` | 800 | 658.1 | **36 (4.5%)** | **33** | **38 (4.8%)** | **47 (5.9%)** | **50 (6.3%)** |
| `SP-7B-ZERO-DS` | 800 | 301.8 | 2 (0.3%) | 1 | 0 | 0 | 0 |
| `SP-7B-RFT-DS` | 800 | 670.4 | **25 (3.1%)** | **24** | **69 (8.6%)** | **77 (9.6%)** | **57 (7.1%)** |

Additional structural findings:
- **Cut-offs concentrate on DS Choice:** In `SP-7B-RFT-DS`, **20 of the 25 cut-offs** occur on the 400 Choice questions — automatically forfeiting **5.0% accuracy** on DS Choice due to missing `<answer>` tags.
- **ID vs. DS domain mismatch:** Geometry-keyword analysis shows only **56.3% (462/820)** of `SP-ID` (`GeoMath-4K5`) test samples are actually geometric; **43.7% (358/820)** are general VQA / counting / science questions inherited from Math360K (e.g., bus color, eclipse type, time of day, counting glasses). By contrast, **96.6% (773/800)** of `SP-DS` (`Geometry3K`) are formal Euclidean geometry problems.

---

## 4. Core Limitations of Reason-RFT on Structure Perception

### Overarching Root Cause
> **Reason-RFT relies on outcome-only RL (`R_format + R_acc`) KL-anchored to a noisy, hindsight-distilled Stage-1 CoT prior — providing zero supervision for visual-diagram grounding and zero verification of intermediate geometric/algebraic steps.**

This manifests in four concrete, compounding failure mechanisms:

---

### Limitation 1: Hindsight-Distillation Poisoning & Unfaithful CoT
- **Mechanism:** Stage-1 CoT trajectories were generated by prompting GPT-4o/Gemini-Pro with access to the ground-truth answer (hindsight rationalization). Residual phrases like `"However, the original answer states..."` and `"These transformations match the original answer provided"` leaked into the SFT dataset (visible even in Figures 1, 22, and 23 of the paper).
- **Impact:** At test time (where no ground truth exists), `7B-RFT-DS` hallucinates `"original/given/provided answer"` in **8.6%** of problems and self-contradicts (`"re-evaluate / made a mistake / doesn't match"`) in **9.6%**, compared to **0%** in `7B-ZERO-DS`. The model frequently abandons its own derivation and fabricates a phantom "original answer" to jump to a wrong choice.
- **Why GRPO fails to fix it:** Outcome-only reward with a KL penalty to `π_CoT` preserves SFT stylistic priors. On 4-option multiple choice, unfaithful jumps still receive `R_acc = 1` ~25% of the time, reinforcing shortcut/guessing behavior.
- **Concrete Evidence:**
  - `test-Geometry3K-edcb8666-659b-4652-8e97-241adfe1f224` *(the exact similar-rectangles problem featured in Figure 1 of the paper)*:
    - `7B-ZERO-DS` (Correct): Computes `32 * (25/64) = 12.5 cm²` → `<answer>A</answer>`.
    - `7B-RFT-DS` (Wrong): Inverts scale factor to get `32 * (64/25) = 81.92 cm²`, then hallucinates: *"However, the original answer states 51.2, which suggests a mistake in the calculation..."* → `<answer>C</answer>`.
  - `test-Geometry3K-36e35df3-6223-4c0d-9ccc-42c76e3b27fd`:
    - `7B-RFT-DS` computes `z = 13.2`, then writes: *"However, the original answer suggests a different approach... The original answer states that the calculation should be based on the given angles and their relationships, leading to z = 28. Therefore, the correct choice is D."*

---

### Limitation 2: Reasoning Redundancy → Degenerate Repetition Loops & Truncation
- **Mechanism:** Stage-1 CoT distillation instills verbose reasoning (`670` chars avg in `7B-RFT-DS` vs `302` chars in `7B-ZERO-DS`; `658` vs `146` in 2B). Stage-2 GRPO trains with `Max Compl. Length = 512`, **no length or repetition penalty**, and small group size (`G = 4` for 7B).
- **Impact:** Under domain shift, when the model's calculation does not match any multiple-choice option (often due to a visual misread), its Stage-1 "re-evaluate" habit triggers an infinite repetition loop until the token budget is exhausted, producing no `</think>` or `<answer>` tag (`R_acc = 0`).
- **Concrete Evidence:**
  - `24/25` cut-offs in `7B-RFT-DS` and `33/36` cut-offs in `2B-RFT-DS` are verbatim repetition loops.
  - `test-Geometry3K-aa23ba9e-4684-45f6-b0b5-186b18877cef`: Loops *"The original answer suggests a simpler solution, so let's re-evaluate:"* until truncated (`len=2784`).
  - `test-Geometry3K-84671e25-0906-4b10-a01d-7648310fb8ef`: Misreads `VU = 15x` instead of `8x + 4`, gets `x = -1/2`, then infinitely loops *"Re-evaluating, we realize the correct equation should be: 11x - 2 = 15x..."* (`len=2110`).

---

### Limitation 3: Ungrounded Visual-Geometric Perception (The Primary Accuracy Ceiling)
- **Mechanism:** Solving formal geometry requires precise visual-symbolic parsing of diagrams: vertex/segment labels, algebraic expressions attached to edges/angles, right-angle/congruence/parallel tick marks, and topological structure (e.g., which segments are exterior perimeter vs. interior diagonals).
- **Impact:** Both `RFT` and `ZERO` frequently misperceive the diagram *before* applying any theorem, capping open-ended DS accuracy at ~42%.
- **Why Reason-RFT fails to fix it:**
  1. Outcome-only RL (`R_acc`) gives no gradient signal distinguishing a visual perception error from a theorem error or an arithmetic error.
  2. The mathematical reward (Eq. 6) uses a **soft cosine partial reward up to 20% relative error (`ε₂ = 0.20`)**, which assigns positive advantage to numerically "close" hallucinations. (Notably, the authors' own Table 3 on Spatial Transformation showed that soft partial rewards improve ID at the cost of hurting DS generalization.)
- **Concrete Evidence:**
  - `test-Geometry3K-7c419a64-8b90-4186-9295-3be9d2699e46`: `7B-RFT-DS` reads *"angle 1 is labeled as 6"* (actual value `70°`, read correctly by `7B-ZERO-DS`).
  - `test-Geometry3K-84671e25-0906-4b10-a01d-7648310fb8ef`: `7B-RFT-DS` reads `VU = 15x` instead of `8x + 4`.
  - `geomath-7313` (ID): `7B-RFT-ID` treats rectangle `ABCD` as having all sides equal (`AB = AD = BC = 12.0`), invents a semicircle on `DE`, sums `60.0 + 18.85 = 78.85`, and concludes *"Therefore, the perimeter of ABCDE is approximately 56.0."*
  - `geomath-5395` (ID): `7B-RFT-ID` claims an isosceles right triangle `CDE` has `CE = DE = CD = 11.0` (confusing hypotenuse with legs) and includes interior side `CD` in the outer perimeter.
  - `test-Geometry3K-ad993ea5-afa9-4afb-9e11-5a7d0ef4e151`: `7B-RFT-DS` fails to set opposite sides of parallelogram `NQRM` equal to solve for `x, y` and instead fabricates *"Now, let's substitute the given values: x = 2, y = 3."*

---

### Limitation 4: Algebraic/Computational Fragility & ID/DS Training Mismatch
- **Algebraic slips in mental CoT:** Even when the model perceives the diagram and chooses the right formula, it makes basic algebraic errors inside `<think>`:
  - `test-Geometry3K-951f1d8e-fdcc-4a34-b88a-a62ba096dd22`: Correctly writes `360 = 0.5 * (MN + 26) * 18`, then computes `MN + 26 = (360 * 2) / (0.5 * 18) = 72 / 9 = 8` → `MN = -18` → *"Oh, I see, I made a mistake. Let's correct it: MN = 26 - 8 = 18"* (correct answer is `20` — actually `40 - 26 = 14`, both models erred differently, with RFT doing invalid sign-flipping).
  - `test-Geometry3K-692b5fb5-b685-43ce-beca-f0e58b6a9cc5`: Simplifies `3y - 6 + 2y + 4 + (1/2)x + 12 = 180` to `5y + (1/2)x + 12 = 180` (dropping `-6 + 4 = -2`), then invents *"If we assume x = 0, then y = 33.6"*.
- **ID/DS Training Data Mismatch & Overfitting:** Training 1 epoch of SFT + **5 epochs of GRPO** on `GeoMath-4K5` (where ~44% of samples are non-geometry VQA/counting/science) overfits `7B-RFT` to ID distribution patterns (`+3.66%` over `ZERO` on ID) while degrading formal geometric reasoning on `Geometry3K` (`-6.37%` vs `ZERO` on DS).

---

## 5. High-Leverage Research Directions to Improve Upon Reason-RFT

| Direction | Target Limitation(s) | Core Technical Idea | Expected Impact |
|---|---|---|---|
| **1. Perception-First Structured Grounding + Perception Reward** | Limitation 3 (Visual grounding ceiling) | Enforce a structured `<perceive>` block (extracting shapes, vertex/side/angle labels, and geometric relations like `parallel`, `perpendicular`, `congruent`, `tangent`) before `<think>` and `<answer>`. Add a verifiable **diagram-grounding reward** in GRPO (matching extracted primitives against parsed formal clauses or OCR/VLM-verified facts) and tighten/remove the soft `ε₂ = 0.20` cosine reward window. | Directly addresses the ~42% open-ended ceiling by forcing the VLM to ground equations in visual primitives rather than hallucinating them. |
| **2. Clean / On-Policy Stage-1 Cold Start + Anti-Redundancy GRPO** | Limitations 1 & 2 (Hindsight leaks, repetition loops, DS Choice collapse) | (a) Scrub hindsight-distillation artifacts from Stage-1 CoT data—or replace GPT-4o hindsight CoTs with **rejection-sampled on-policy CoTs from `Reason-RFT-Zero`**. (b) Add a **length/repetition penalty** in GRPO, increase `Max Compl. Length` (>512) and group size `G`, and reduce/remove KL anchoring to the noisy SFT reference (e.g., DAPO-style decoupled clipping). | Eliminates the 8.6% hindsight-leak and 5% choice cut-off failures; recovers and surpasses `7B-ZERO-DS` (`55.75%`) on DS while keeping `7B-RFT`'s ID advantage (`58.78%`). |
| **3. Tool-Integrated / Symbolic-Execution RFT** | Limitation 4 (Algebraic/arithmetic errors) | Allow `<python>` / SymPy execution blocks inside `<think>` during both Stage-1 and GRPO so the VLM translates the diagram into geometric equations and offloads equation solving/arithmetic to a deterministic solver (rewarding valid syntax + correct execution + correct final answer). | Eliminates mental algebra errors (`360 = 0.5*(MN+26)*18`, quadratic/system-of-equation failures) and lets RL focus capacity on visual-to-symbolic translation. |
| **4. Faithfulness / Process-Consistency Reward in GRPO** | Limitations 1 & 4 (CoT–Answer mismatch & ungrounded assumptions) | Add a lightweight rule-based consistency reward checking that (i) the final numerical value derived in `<think>` matches the value of the chosen option in `<answer>`, and (ii) penalizing ungrounded assumption/hindsight phrases (`"original answer"`, `"let's assume x = 0"`). | Prevents reward hacking on multiple-choice questions and aligns `<think>` with `<answer>`. |
| **5. Geometry-Focused Curriculum / Data Curation** | Limitation 4 (ID/DS mismatch) | Separate or upweight formal geometric structure problems vs. general VQA in `GeoMath-4K5`, or use difficulty-aware / dynamic sampling (skipping all-0 and all-1 GRPO groups) to prevent 5-epoch overfitting on noisy ID samples. | Improves cross-domain transfer from `GeoMath-4K5` to `Geometry3K`. |
