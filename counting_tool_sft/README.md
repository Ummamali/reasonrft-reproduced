# Reason-RFT 2B with learned counting-tool use

This pilot adapts the released Reason-RFT Visual Counting 2B checkpoint using SFT on a single Kaggle **GPU T4 x2** session. Training uses distributed data parallelism with one 4-bit replica on each card and synchronizes the language LoRA gradients. Evaluation runs two independent workers, each with half the held-out questions. The vision tower is frozen, with the same image-token cap across all arms.

## Run on Kaggle

GitHub hosts the code and notebook. Keep the training ZIP and recipe JSONL local or in the private Kaggle Dataset.

1. Use the local `counting_tool_sft/counting_tool_sft_data.zip` or rebuild it from the local `counting_tool_sft/recipes.jsonl`. From the repository root, with Pillow installed:

   ```sh
   python -m counting_tool_sft.dataset build counting_tool_sft/recipes.jsonl counting_tool_sft/counting_tool_sft_data.zip
   ```

2. Create a **private Kaggle Dataset** and upload `counting_tool_sft_data.zip` as-is. It contains the rendered training images, traces, recipes, and a data manifest. Kaggle can present it as either a ZIP or an unpacked folder.
3. Import the [training notebook](../counting_tool_sft.ipynb), attach the Dataset via **Add Input**, select **GPU T4 x2**, and enable Internet. The notebook clones the project's GitHub repository. Set `CODE_REF` to the published commit SHA containing this package. If left blank, a fresh run uses the remote `main`. The exact commit is saved and reused on resume.
4. Select **Save & Run All**. The notebook trains one tool-use adapter for up to 192 optimizer steps or 2.5 hours of training, plus setup and export. It saves every 24 steps and at a time-limit stop.
5. Find `counting_tool_sft_training.zip` in Output. It contains the adapter, checkpoints, training data, and code revision. To continue a time-limited run, attach that ZIP and set `RESUME_ZIP`.

Use the [run tracker](counting_tool_sft_progress.html) to record completed chunks and scores. Run `python -m counting_tool_sft.pack` from the repository root if you need a local source snapshot alongside the dataset ZIP.

## Training data and tool behavior

Python samples synthetic scenes of simplified vehicle illustrations, renders the images, computes the operands from the scene, and checks the reused counting program against an independent object-list simulation. The training set uses original recipes and synthetic images. The visual gap between these illustrations and Super-CLEVR is an experimental limitation.

The prompt shows the subcounts required by the existing planner, in their canonical order. The policy has one opportunity to emit a direct `<answer>…</answer>` or a `<tool>[…]</tool>` action. For tool examples, SFT targets the original-image counts. The executor runs the actual inclusion–exclusion code and returns the final integer. The call is terminal, so policy inference uses one language model completion even when the tool executes. The model learns the demonstrated routing policy. The training heuristic prefers tool calls when at least two displayed operands are nonzero; it uses direct labels on other examples.

## Evaluation

Evaluation runs separately from the training notebook. Benchmark preparation checks for exact pixel duplicates against the training data.

The primary split is the existing **800 held-out VC-2B-RFT-DS questions**, with indices `i % 5 != 0`. All arms use the same base revision, NF4 with double quantization, FP16 inference compute, image limits, greedy decoding, and generation cap. The report uses the authors' scorer. The historical FP16 and ten-sample program-vote results remain context.

| Arm | What runs |
| --- | --- |
| Vanilla | Frozen checkpoint and authors' prompt |
| Prompt only | Frozen checkpoint with the same tool prompt and executor as the policy |
| Answer-only SFT | Matched adapter trained on the same scenes and prompt with direct answer targets |
| Fixed routing | Policy adapter forced to emit a tool call for two or more required counts and a direct answer otherwise |
| Learned routing | Policy adapter chooses whether to call the tool |

The preset pilot screen is at least **3 percentage points** over matched vanilla with a paired two-sided sign test at `p < 0.05`. The other comparisons describe which changes helped. In particular, a gain over vanilla supports the adapted system, and the fixed-routing arm tests what the choice of action adds. Report call rates and output tokens alongside that comparison. If the two SFT runs reached different step counts, the report flags this in `sft_steps_matched`.
