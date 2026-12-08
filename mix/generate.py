"""InternVL3.5-2B answers the same questions with the same prompt: 8 replies at T=0.7.

Runs in its own environment (settings.OTHER_VENV, made by setup()), one worker per GPU, each with every second
question. Each worker writes its own files (<pass>.part<k>.jsonl, the same format as the reproduction's answers).
Finished replies are kept, so a stopped run continues where it was.
"""
import json
import subprocess
import sys
import time

from reason_rft.config import ROOT, WORK
from reason_rft.environment import clean_env
from reason_rft.predictions import read_predictions

from .settings import (BATCH, DTYPE, MAX_NEW_TOKENS, OTHER, OTHER_PACKAGES, OTHER_VENV, RESULTS, RUN, TEMPERATURE,
                       in_split, passes_for)

VENV_PY = OTHER_VENV / "bin" / "python"


def setup():
    ready = OTHER_VENV / ".ready"
    if ready.exists():
        print("Second environment already installed.")
        return
    env = clean_env()
    uv = [sys.executable, "-m", "uv"]
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-U", "uv"], env=env)
    subprocess.check_call(uv + ["venv", "-q", "--clear", "--python", "3.10", str(OTHER_VENV)], env=env)
    subprocess.check_call(uv + ["pip", "install", "-q", "--only-binary", ":all:", "--python", str(VENV_PY)]
                          + OTHER_PACKAGES, env=env)
    ready.touch()
    print("Second environment installed.")


def folder():
    return RESULTS / RUN


def read_pass(name):
    found = {}
    for file in sorted(folder().glob(f"{name}.part*.jsonl")):
        found.update(read_predictions(file))
    return found


def benchmark():
    from improvement.settings import find_run
    return find_run(RUN)[1]


def questions(split):
    from reason_rft.questions import core_questions
    return [q for q in core_questions(benchmark(), "RFT") if in_split(q["i"], split)]


def download_other():
    from huggingface_hub import HfApi, snapshot_download
    version = HfApi().model_info(OTHER).sha
    path = snapshot_download(OTHER, revision=version, local_dir=WORK / "models" / OTHER.split("/")[1],
                             allow_patterns=["*.json", "*.safetensors", "*.jinja", "merges.txt", "vocab.json"])
    return str(path), version


def generate(split):
    """Start one worker per GPU in the second environment and wait, printing their progress."""
    from reason_rft.gpu import check_gpus
    gpus = check_gpus("torch")
    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for part, g in enumerate(gpus):
        log = logs / f"worker-{split}-{part}.log"
        command = [str(VENV_PY), "-m", "mix.run", "worker", "--split", split, "--part", str(part),
                   "--parts", str(len(gpus))]
        workers.append((subprocess.Popen(command, stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=ROOT,
                                         env=clean_env(CUDA_VISIBLE_DEVICES=g["id"])), log))
    while any(p.poll() is None for p, _ in workers):
        time.sleep(30)
        for _, log in workers:
            lines = [x for x in log.read_text(errors="replace").splitlines() if x.startswith(RUN)]
            print(time.strftime("[%H:%M]"), lines[-1] if lines else "loading the model...", flush=True)
    for p, log in workers:
        if p.returncode:
            print("\n".join(log.read_text(errors="replace").splitlines()[-40:]))
            sys.exit(f"A worker stopped with code {p.returncode}. Run again to continue.")


def end_ids(tokenizer, model):
    ids = model.generation_config.eos_token_id
    ids = set(ids if isinstance(ids, list) else [ids] if ids is not None else [])
    for t in ("<|im_end|>", "<|endoftext|>"):
        k = tokenizer.convert_tokens_to_ids(t)
        if isinstance(k, int) and k >= 0:
            ids.add(k)
    return ids


def worker(split, part, parts):
    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor
    folder().mkdir(parents=True, exist_ok=True)
    mine = [q for k, q in enumerate(questions(split)) if k % parts == part]
    path, version = download_other()
    print("Model:", OTHER, version, "dtype", DTYPE, flush=True)
    processor = AutoProcessor.from_pretrained(path)
    processor.tokenizer.padding_side = "left"
    model = AutoModelForImageTextToText.from_pretrained(path, torch_dtype=getattr(torch, DTYPE)).to("cuda").eval()
    stop = end_ids(processor.tokenizer, model)
    pad = processor.tokenizer.pad_token_id
    for name in passes_for(split):
        seed = int(name[1:])
        file = folder() / f"{name}.part{part}.jsonl"
        done = read_predictions(file)
        left = [q for q in mine if q["i"] not in done]
        print(f"{RUN}/{name}: {len(mine) - len(left)}/{len(mine)} already done", flush=True)
        start = time.time()
        with open(file, "a", encoding="utf-8") as f:
            for k in range(0, len(left), BATCH):
                batch = left[k:k + BATCH]
                texts, images = [], []
                for q in batch:
                    chat = [{"role": "user", "content": [{"type": "image"},
                                                         {"type": "text", "text": q["content"][-1]["text"]}]}]
                    texts.append(processor.apply_chat_template(chat, add_generation_prompt=True, tokenize=False))
                    images.append(Image.open(q["images"][0]).convert("RGB"))
                inputs = processor(text=texts, images=images, padding=True, return_tensors="pt").to("cuda")
                if "pixel_values" in inputs:
                    inputs["pixel_values"] = inputs["pixel_values"].to(model.dtype)
                torch.manual_seed(1000 * seed + k)
                with torch.inference_mode():
                    out = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=True,
                                         temperature=TEMPERATURE, top_p=0.9, top_k=50, pad_token_id=pad)
                for q, tokens in zip(batch, out[:, inputs["input_ids"].shape[1]:]):
                    ids = tokens.tolist()
                    finish = "stop" if any(t in stop for t in ids) else "length"
                    text = processor.tokenizer.decode(tokens, skip_special_tokens=True)
                    f.write(json.dumps({"i": q["i"], "id": q["id"], "pred": text, "finish": finish},
                                       ensure_ascii=False) + "\n")
                f.flush()
                print(f"{RUN}/{name}: {len(mine) - len(left) + k + len(batch)}/{len(mine)} "
                      f"in {time.time() - start:.0f}s", flush=True)
    return 0
