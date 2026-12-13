# Reason-RFT 2B full run with PRM fallback

The shared [root notebook](../../direct_prm.ipynb) evaluates all **820 GeoMath questions (ID)** and **800 Geometry3K questions (DS)** for either Reason-RFT size. It uses the selected checkpoint's eight saved samples and frozen product-PRM scores, with Qwen3-VL-4B-Instruct as the inference-time helper. The hybrid uses valid initial helper answers and falls back to the frozen PRM pick for missing, invalid or explicitly abstaining responses. Its prompt, 512-token cap and answer parser are frozen from the [pilot](success_analysis.md).

## Comparisons and success rule

- Compare with the reproduced single answer, Reason-RFT vote of eight, frozen PRM, Qwen3-VL direct, and Qwen3-VL with one retry under the original pilot prompt. Also report the same initial Qwen3-VL output with Reason-RFT vote fallback.
- Add a Qwen3-VL-only control that uses the same initial generation and gets one answer-first retry, capped at 128 tokens, on the exact questions where the hybrid falls back to Reason-RFT. Each retry control is scored as a separate arm with at most one retry. This tests whether the gain survives a control designed to finish its answer earlier.
- Use **all 820 ID questions** and **DS questions with no diagram hash from either prior pilot** as the primary views. Publish the descriptive full-800 DS score and the overlapping DS subset alongside them. Use the authors’ respective benchmark scorers, report paired wins and losses and two-sided sign tests, and count completion, fallback reasons, and generation cost.
- Apply the pilot’s three-percentage-point margin to each primary view. The hybrid passes a view if it leads both the strongest standalone Reason-RFT baseline and the strongest Qwen3-only control by at least three points. Report paired uncertainty alongside the margin. A result confined to one primary view supports a claim about that domain.

## Run the evaluation

Use [direct_prm.ipynb](../../direct_prm.ipynb) with the [shared run guide](../README.md). Existing pilot and full-run ZIPs work as helper caches. This includes the first Kaggle DS shard (`full_run/DS_0/summary.json`, local output) (archive `direct_prm_full_DS_0.zip`), the legacy Colab aggregate, and subsequent split or combined ZIPs from the shared evaluator.
