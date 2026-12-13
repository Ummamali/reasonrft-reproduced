# Direct answer with Reason-RFT PRM fallback

[direct_prm.ipynb](../direct_prm.ipynb) is the shared launcher for the 2B and 7B evaluations. The notebook contains runtime settings and source setup. The package contains the evaluator. The [pilot and full-run notes](direct_prm_out/README.md) live alongside the local result folders.

## Run all 7B evaluations on Kaggle

1. Import the root notebook. Its defaults are `SIZE = "7B"`, `SPLITS = ("DS", "ID")`, and `MODE = "auto"`. One **Save & Run All** evaluates all 800 Geometry3K questions and all 820 GeoMath questions and exports `direct_prm_7b.zip`.
2. Enable Internet. Attach `direct_prm_source.zip` as a private Kaggle input. Kaggle can mount the ZIP or extract it into a `direct_prm/` directory. After the package is pushed to the public project repo, set `CODE_REF` to that commit instead. The package independently loads saved Reason-RFT inputs at the pinned baseline revision `3f445a4251009975e95fe76c8656cd61f2192733`, which already has the four 2B and 7B sets.
3. Attach any completed 2B helper results you want to reuse. The runner recognizes the Colab `direct_prm_full_2b.zip`, existing `direct_prm_full_DS_0.zip` and other full-run shards, the earlier pilot ZIP, and bundles made by the shared notebook. It can read either the archive or its extracted files. With both splits cached completely, use a **CPU** runtime and set `MODE = "replay"`. With gaps in the cache, use **GPU T4 x2** and leave `MODE = "auto"`. Each card loads one Qwen3-VL-4B replica and pulls work from a shared queue. Reason-RFT and the PRM are reused from disk in both modes.
4. Download `direct_prm_7b.zip` from Output. Individual `direct_prm_7b_DS.zip` and `direct_prm_7b_ID.zip` bundles are also exported. Keep the same output directory to resume a local checkpoint. You can attach a prior completed split ZIP to a fresh Kaggle job and replay its helper outputs.

Avoid launching a duplicate 4B generation run if the completed 2B output is available. Cached helper replies are checked against the pinned helper configuration, question text, index and image paths, then scored against the selected size’s saved baselines with the authors’ scorer. CPU replay uses the cached image hashes and needs the public test question metadata. Fresh generation downloads the public test image archive and verifies image content when a question also has cached replies.

## Run 2B on Colab

Use the same notebook with `SIZE = "2B"`. Leave `GPU_WORKERS = None` to use a single GPU on Colab. Put the source ZIP and any prior result ZIPs in `MyDrive/reason_rft_2b_full`, select T4 if there are generation gaps, and use **Run all**. Completed helper replies in the attached Kaggle and Colab ZIPs are reused. New checkpoints and `direct_prm_2b.zip` are written to that Drive folder. A completed combined bundle from either model size can be used to evaluate the other size on CPU.

To regenerate the source archive once this directory is committed, run `git archive --format=zip --output=direct_prm_source.zip HEAD direct_prm`.

## Implementation

| File | Purpose |
| --- | --- |
| `settings.py` | Model and dataset pins, prompts, comparison arms and pilot provenance |
| `data.py` | Public test inputs and saved baseline reconstruction using `assist/` and the authors’ scorer |
| `cache.py` | Validated helper reuse across models and checkpoint recovery |
| `generate.py` | Shared GPU batching and worker scheduling for one or two cards |
| `answers.py`, `report.py` | Frozen answer selection, completion rates, scores and paired comparisons |
| `run.py` | CLI that runs both splits and exports raw cases and scores |

The existing comparison is frozen. A valid initial Qwen3-VL answer is shared across arms. On missing, invalid or abstaining initial output, the hybrid uses the selected Reason-RFT model’s frozen product-PRM pick. The controls use the Reason-RFT vote, the original Qwen3-VL retry, or one answer-first Qwen3-VL retry. The report also includes standalone direct answers, a single Reason-RFT answer, the vote of eight and frozen PRM. It applies the three-point margin over the strongest standalone Reason-RFT and strongest Qwen3-only controls to both primary views. The primary views are all 820 ID questions and the DS questions whose diagram hashes were absent from both earlier pilots. The full 800-question DS result is reported alongside the primary DS view.
