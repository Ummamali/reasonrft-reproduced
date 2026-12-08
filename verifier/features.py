"""Read the model's hidden states at the answer of every saved reply. Nothing is generated.

For each reply, the question, the image and the reply are fed to the model once, exactly as the model saw them
when it wrote the reply. Saved per reply:
  feats    the hidden state at the answer token, for a few layers (what the MLP reads)
  logprob  the model's own log-probability of its answer tokens (a baseline that needs no training)
"""
import subprocess
import sys
import time

from improvement.generate import large_image_folder, make_large_image_folder
from improvement.settings import LIMITS, find_run
from reason_rft.config import ROOT
from reason_rft.environment import clean_env
from reason_rft.gpu import check_gpus, pick_dtype

from .data import answered, key, questions
from .settings import CHUNK, FEATURES, LAYERS, RUN


def chunk_file(k):
    return FEATURES / f"chunk_{k:03d}.npz"


def extract():
    """Start one worker per GPU and wait for them. Chunks that are already saved are skipped."""
    gpus = check_gpus("hf")
    dtype = pick_dtype("auto", gpus)
    job, _ = find_run(RUN)
    make_large_image_folder(job)  # the same image size limit as when the replies were written
    FEATURES.mkdir(parents=True, exist_ok=True)
    logs = FEATURES.parent / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    # One worker per GPU. A 7B model does not fit on one GPU under 22 GB (T4): one worker, split over two GPUs.
    if job["size"] == "7B" and gpus[0]["gb"] < 22:
        if len(gpus) < 2:
            sys.exit("The 7B model needs two T4 GPUs (Kaggle: GPU T4 x2) or one GPU with at least 22 GB.")
        groups = [",".join(g["id"] for g in gpus[:2])]
    else:
        groups = [g["id"] for g in gpus]

    workers = []
    for part, ids in enumerate(groups):
        command = [sys.executable, "-m", "verifier.run", "worker", "--part", str(part), "--parts", str(len(groups)),
                   "--dtype", dtype]
        log = logs / f"extract-{part}.log"
        process = subprocess.Popen(command, stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=ROOT,
                                   env=clean_env(CUDA_VISIBLE_DEVICES=ids))
        workers.append((process, log))

    while any(process.poll() is None for process, _ in workers):
        time.sleep(30)
        for _, log in workers:
            lines = [x for x in log.read_text(errors="replace").splitlines() if x.startswith("chunk")]
            print(time.strftime("[%H:%M]"), lines[-1] if lines else "loading the model...", flush=True)
    for process, log in workers:
        if process.returncode:
            print("\n".join(log.read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"A worker stopped with code {process.returncode}. Run again to continue.")
    total = len(answered())
    print(f"Done: {total} replies in {len(list(FEATURES.glob('chunk_*.npz')))} files.")


def worker(part, parts, dtype):
    """Do every parts-th chunk, starting with chunk number part. Returns an exit code."""
    import numpy as np
    import torch
    from transformers import AutoProcessor, Qwen2VLForConditionalGeneration

    replies = answered()
    chunks = [replies[k:k + CHUNK] for k in range(0, len(replies), CHUNK)]
    todo = [(k, c) for k, c in enumerate(chunks) if k % parts == part and not chunk_file(k).exists()]
    print(f"chunks for this worker: {len(todo)} left", flush=True)
    if not todo:
        return 0

    job, _ = find_run(RUN)
    folder = str(large_image_folder(job))
    processor = AutoProcessor.from_pretrained(folder)
    if processor.image_processor.max_pixels != LIMITS["pixels"]:
        sys.exit(f"Images would be resized to {processor.image_processor.max_pixels} pixels, not as in the replies.")
    split = torch.cuda.device_count() > 1  # the worker sees two GPUs only when the model is split over them
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        folder, torch_dtype=getattr(torch, dtype), attn_implementation="sdpa",
        device_map="balanced" if split else {"": 0}).eval()
    by_i = {q["i"]: q for q in questions()}

    for k, chunk in todo:
        start = time.time()
        found = [read_reply(model, processor, by_i[r["i"]], r["pred"]) for r in chunk]
        temp = chunk_file(k).with_suffix(".tmp")
        with temp.open("wb") as f:
            np.savez(f, keys=np.array([key(r["i"], r["pass"]) for r in chunk]),
                     feats=np.stack([x for x, _ in found]), logprob=np.array([lp for _, lp in found]))
        temp.replace(chunk_file(k))
        print(f"chunk {k + 1}/{len(chunks)} saved, {len(chunk)} replies, {time.time() - start:.0f} s", flush=True)
    return 0


def read_reply(model, processor, question, reply):
    """(hidden states (len(LAYERS), hidden size) at the last token before </answer> as float16,
        log-probability of the tokens between <answer> and </answer>)."""
    import numpy as np
    import torch
    from reason_rft.models import chat_text, open_images

    prompt = processor(text=[chat_text(processor, question)], images=open_images(question), return_tensors="pt")
    tokens = processor.tokenizer(reply, add_special_tokens=False, return_offsets_mapping=True)
    end = reply.rfind("</answer>")
    start = reply.rfind("<answer>", 0, end) + len("<answer>")
    offsets = tokens["offset_mapping"]
    last = max(j for j, (s, _) in enumerate(offsets) if s < end)
    answer_tokens = [j for j, (s, e) in enumerate(offsets) if s < end and e > start]

    ids = torch.cat([prompt["input_ids"], torch.tensor([tokens["input_ids"]])], dim=1).to("cuda")
    with torch.inference_mode():
        out = model(input_ids=ids, attention_mask=torch.ones_like(ids),
                    pixel_values=prompt["pixel_values"].to("cuda", model.dtype),
                    image_grid_thw=prompt["image_grid_thw"].to("cuda"), output_hidden_states=True)
    before = prompt["input_ids"].shape[1]
    hidden = torch.stack([out.hidden_states[layer][0, before + last].cpu() for layer in LAYERS]).half().numpy()
    if not np.isfinite(hidden).all():
        raise SystemExit("Hidden states are not finite (float16 overflow). Stop and check.")
    logprob = 0.0
    for j in answer_tokens:  # the token at position p is predicted by the logits at p - 1
        logprob += torch.log_softmax(out.logits[0, before + j - 1].float(), dim=-1)[ids[0, before + j].item()].item()
    return hidden, logprob


def load_features():
    """(keys, hidden states of shape (replies, len(LAYERS), hidden size), answer log-probabilities)."""
    import numpy as np
    files = sorted(FEATURES.glob("chunk_*.npz"))
    if not files:
        sys.exit("No features found. Run the extract step first.")
    parts = [np.load(f) for f in files]
    keys = [str(k) for p in parts for k in p["keys"]]
    feats = np.concatenate([p["feats"] for p in parts])
    logprob = np.concatenate([p["logprob"] for p in parts])
    expected = len(answered())
    if len(keys) != expected:
        sys.exit(f"Features for {len(keys)} replies, expected {expected}. Run the extract step again.")
    return keys, feats, logprob
