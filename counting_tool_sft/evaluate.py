"""Run the matched 4-bit comparisons, with half the held-out set per GPU."""

import argparse
import hashlib
import json
import os
import time
from contextlib import nullcontext
from itertools import zip_longest
from pathlib import Path

import torch
from peft import PeftModel
from PIL import Image

from counting.settings import in_split
from reason_rft.config import DATA
from reason_rft.questions import author_prompts, core_rows, image_names, question_type
from .model import MAX_PIXELS, REVISION, chat, load
from .protocol import ARMS, PRIMARY_ARMS, resolve, terms, tool_prompt


def read_progress(path):
    if not path.exists():
        return {}
    with path.open("rb+") as stream:
        rows = {}
        while line := stream.readline():
            if not line.endswith(b"\n"):
                stream.truncate(stream.tell() - len(line))
                break
            row = json.loads(line)
            rows[row["i"]] = row
    return rows


def generate(model, processor, prompts, images, prefix, device, max_new):
    tokenizer = processor.tokenizer
    inputs = processor(
        text=[chat(processor, prompt) for prompt in prompts], images=images, padding=True, return_tensors="pt",
    ).to(device)
    if prefix:
        token_ids = tokenizer.encode(prefix, add_special_tokens=False)
        added = inputs.input_ids.new_tensor([token_ids] * len(prompts))
        inputs["input_ids"] = torch.cat((inputs.input_ids, added), dim=1)
        inputs["attention_mask"] = torch.cat((inputs.attention_mask, torch.ones_like(added)), dim=1)
    length = inputs.input_ids.shape[1]
    with torch.inference_mode():
        generated = model.generate(
            **inputs, do_sample=False, temperature=None, top_p=None, top_k=None,
            use_cache=True, max_new_tokens=max_new, pad_token_id=tokenizer.pad_token_id,
        )[:, length:]
    stop_ids = model.generation_config.eos_token_id
    stop_ids = {stop_ids} if isinstance(stop_ids, int) else set(stop_ids or [])
    decoded = tokenizer.batch_decode(generated, skip_special_tokens=True, clean_up_tokenization_spaces=False)
    return [(prefix + raw, next((i + 1 for i, tok in enumerate(tokens) if tok in stop_ids), len(tokens)))
            for raw, tokens in zip(decoded, generated.tolist())]


def adapter_manifest(root, arm):
    folder = root / arm / "adapter"
    return {"steps": json.loads((folder / "complete.json").read_text())["steps"],
            "sha256": hashlib.sha256((folder / "adapter_model.safetensors").read_bytes()).hexdigest()}


def pending_batches(todo, arm, size):
    # Forced prefixes share exactly the same tokenization used during teacher forcing.
    groups = [("", todo)] if arm != "fixed_route" else [
        ("<tool>", [(i, row) for i, row in todo if len(terms(row["problem"])) >= 2]),
        ("<answer>", [(i, row) for i, row in todo if len(terms(row["problem"])) < 2]),
    ]
    for prefix, group in groups:
        for start in range(0, len(group), size):
            yield arm, prefix, group[start:start + size]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--batch", type=int, default=4)
    cli.add_argument("--max-new", type=int, default=768)
    cli.add_argument("--hours", type=float, default=8)
    cli.add_argument("--primary-only", action="store_true", help="Evaluate only vanilla and the tool-use adapter.")
    args = cli.parse_args()
    if min(args.batch, args.max_new, args.hours) <= 0:
        cli.error("batch, max-new and hours must be positive")
    rank = int(os.environ["LOCAL_RANK"])
    if int(os.environ["WORLD_SIZE"]) != 2 or torch.cuda.device_count() != 2:
        raise RuntimeError("Use torchrun with two visible T4 GPUs and --nproc-per-node=2.")
    deadline = time.monotonic() + args.hours * 3600
    saved = args.output / "evaluation"
    saved.mkdir(parents=True, exist_ok=True)
    arms = PRIMARY_ARMS if args.primary_only else ARMS
    manifest = {"max_new": args.max_new, "batch": args.batch, "max_pixels": MAX_PIXELS,
                "model_revision": REVISION, "decoder": "greedy", "quantization": "NF4/double/FP16",
                "benchmark": json.loads((args.output / "data" / "data_config.json").read_text()),
                "arms": list(arms),
                "adapters": {arm: adapter_manifest(args.output, arm)
                             for arm in ("policy", "answer_only") if arm in arms}}
    manifest_path = saved / f"config-{rank}.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != manifest:
        raise ValueError("Evaluation settings or adapters changed. Use a fresh evaluation directory.")
    manifest_path.write_text(json.dumps(manifest, indent=2))
    rows = core_rows("VC-DS")
    held_out = [(i, row) for i, row in enumerate(rows) if in_split(i, "test")]
    if len(held_out) != 800:
        raise ValueError("Expected 800 held-out questions.")
    queues, paths, progress = [], {}, {}
    for arm in arms:
        path = saved / f"{arm}-{rank}.jsonl"
        done = read_progress(path)
        todo = [(i, row) for i, row in held_out[rank::2] if i not in done]
        print(f"GPU {rank}: {arm}, {len(todo)} remaining", flush=True)
        paths[arm] = path
        progress[arm] = len(done)
        if todo:
            queues.append(pending_batches(todo, arm, args.batch))
    if not queues:
        return
    author = author_prompts()["COT_CLEVR_MATH_QUESTION_PROMPT"]
    base, processor = load(rank)
    model = PeftModel.from_pretrained(base, args.output / "policy" / "adapter", adapter_name="policy")
    if "answer_only" in arms:
        model.load_adapter(args.output / "answer_only" / "adapter", adapter_name="answer_only")
    model.eval()
    device = torch.device(f"cuda:{rank}")
    # Interleave methods so a timeout preserves comparable coverage.
    for round_batches in zip_longest(*queues):
        for item in filter(None, round_batches):
            if time.monotonic() >= deadline:
                print(f"GPU {rank}: evaluation time limit reached. Relaunch to resume.", flush=True)
                return
            arm, prefix, batch = item
            if arm not in ("vanilla", "prompt_only"):
                model.set_adapter("answer_only" if arm == "answer_only" else "policy")
            prompts, images = [], []
            for _, row in batch:
                question = row["problem"]
                prompts.append(author.format(Question=question) if arm == "vanilla" else tool_prompt(question))
                with Image.open(DATA / "test_images" / image_names(row)[0]) as image:
                    images.append(image.convert("RGB"))
            context = model.disable_adapter() if arm in ("vanilla", "prompt_only") else nullcontext()
            with context:
                replies = generate(model, processor, prompts, images, prefix, device, args.max_new)
            with paths[arm].open("a", encoding="utf-8") as stream:
                for (i, row), (raw, tokens) in zip(batch, replies):
                    pred, route, tool_ok = (raw, "direct", False) if arm == "vanilla" else resolve(row["problem"], raw)
                    record = {"i": i, "id": row["id"], "group": question_type("VC-DS", row),
                              "raw": raw, "pred": pred, "route": route, "tool_executed": tool_ok,
                              "tool_attempt": arm != "vanilla" and raw.lstrip().startswith("<tool"),
                              "gold": row["answer"], "generated_tokens": tokens}
                    stream.write(json.dumps(record) + "\n")
            progress[arm] += len(batch)
            if progress[arm] % 100 == 0:
                print(f"GPU {rank}: {arm}, {progress[arm]}/400 complete", flush=True)


if __name__ == "__main__":
    main()
