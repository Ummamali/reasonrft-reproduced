# GeoVerify-TTS Kaggle pilot

Import [geoverify_tts_pilot.ipynb](geoverify_tts_pilot.ipynb) into Kaggle. In Session options, select **GPU T4 ×2**, turn **Internet** on, and click **Run All**. The notebook installs its dependencies and downloads the model and selected test diagrams automatically. Two T4s run the 7B checkpoint in FP16. A single GPU with at least 20 GiB also runs 7B. A smaller single GPU runs the 2B checkpoint, which the results identify explicitly.

When the last cell finishes, download **geoverify_pilot_results.zip** from Output and share that one file. The first run downloads the model weights. The notebook requests just the selected diagrams from the official archive when the server supports partial downloads. It falls back to the shared test image archive (about 830 MB) if needed. Model files, diagrams, and completed batches are reused when available in the same Kaggle session.

## Experiment

The notebook samples 20 multiple-choice and 20 open-ended questions from the official 800-question Reason-RFT Geometry3K test set using seed 42. Per question, it generates one greedy completion and six sampled completions. The original-image vote uses four original-image completions. The multi-view vote uses the first two of those completions plus one upscaled and one contrast-enhanced completion. Sampled arms share decoding settings and the same 512-token limit.

The report includes greedy decoding, unweighted voting, cleanup-only voting, and full trace reranking. All votes use the same answer normalization. It also reports whether either four-candidate pool contained a correct answer, accuracy on each question type, and paired wins and losses. The open-ended primary score uses a 0.01 absolute tolerance and reports a separate 5% relative-tolerance sensitivity check. The arithmetic and final-answer checks are heuristics that operate on the generated trace.

## Result bundle

- **summary.json** records checkpoint and dataset revisions, accuracy, paired comparisons, verifier coverage, token totals, and measured generation time for the actual batches.
- **scores.csv** gives correctness by question and method.
- **cases.jsonl** contains question text, gold answers, all raw completions, and the signals that affected votes.
- **diagrams/** contains the original images for auditing rescued and regressed cases.

Treat the 40-question result as a screening signal. The main comparison is GeoVerify against original-image voting at four samples. Compare GeoVerify with unweighted voting on the same multi-view candidates to measure the contribution of reranking. Compare the two candidate pools to see whether alternate views increase the availability of correct answers. Use the 7B result to judge whether a larger 7B Geometry3K run is justified.
