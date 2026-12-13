
"""Generate helper replies with one independent model replica per GPU."""
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from queue import Queue
from threading import Event, Lock

from .answers import missing_arms
from .settings import HELPER_RECIPE, IMAGE_SIZE, MAX_BATCH_SIZE, MODEL, MODEL_REVISION


def load_engines(workers):
    import torch

    if torch.cuda.device_count() < workers:
        raise RuntimeError(f"Generation needs {workers} visible GPUs. Precomputed helper replay works on CPU.")
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

    engines = []
    for index in range(workers):
        with torch.cuda.device(index):
            processor = AutoProcessor.from_pretrained(MODEL, revision=MODEL_REVISION)
            processor.image_processor.size = IMAGE_SIZE.copy()
            processor.tokenizer.padding_side = "left"
            model = Qwen3VLForConditionalGeneration.from_pretrained(
                MODEL, revision=MODEL_REVISION, dtype=torch.float16, device_map={"": index},
                attn_implementation="sdpa",
            ).eval()
        name = torch.cuda.get_device_name(index)
        engines.append({"processor": processor, "model": model, "index": index, "name": name,
                        "batch_limit": MAX_BATCH_SIZE})
    return engines


def trim_at_eos(tokens, eos_ids):
    for i, token in enumerate(tokens):
        if token in eos_ids:
            return tokens[:i + 1]
    return tokens

def generate(engine, items, arm):
    import torch
    processor, model = engine["processor"], engine["model"]
    conversations = []
    for row, images, _ in items:
        content = [{"type": "image", "image": image} for image in images]
        content.append({"type": "text", "text": f"{row['question']}\n{HELPER_RECIPE['prompts'][arm]}"})
        conversations.append([{"role": "user", "content": content}])
    with torch.cuda.device(engine['index']), torch.inference_mode():
        inputs = processor.apply_chat_template(
            conversations, tokenize=True, add_generation_prompt=True, padding=True,
            return_dict=True, return_tensors="pt",
        ).to(model.device)
        inputs.pop("token_type_ids", None)
        start = time.monotonic()
        output_ids = model.generate(**inputs, do_sample=False, max_new_tokens=HELPER_RECIPE["token_limits"][arm])
        tokens = output_ids[:, inputs.input_ids.shape[1]:].tolist()
        seconds = time.monotonic() - start
    eos = model.generation_config.eos_token_id
    eos_ids = set(eos if isinstance(eos, (list, tuple)) else [eos])
    return [
        {"text": processor.decode(answer, skip_special_tokens=True), "output_tokens": len(answer),
         "seconds": seconds / len(items), "gpu": engine["name"], "gpu_index": engine["index"], "batch_size": len(items)}
        for answer in (trim_at_eos(seq, eos_ids) for seq in tokens)
    ]

def ask(engine, items, arm):
    import torch
    offset = 0
    while offset < len(items):
        batch = items[offset:offset + engine["batch_limit"]]
        try:
            replies = generate(engine, batch, arm)
        except torch.cuda.OutOfMemoryError:
            if len(batch) == 1:
                raise
            engine["batch_limit"] = max(1, len(batch) // 2)
        else:
            for (_, _, saved), reply in zip(batch, replies):
                saved[arm] = reply
            offset += len(batch)
            continue
        with torch.cuda.device(engine['index']):
            torch.cuda.empty_cache()
        print(f"Reducing batch limit to {engine['batch_limit']}.", flush=True)

def process_batch(engine, batch, pictures):
    from PIL import Image

    items = []
    for row, prior in batch:
        images = []
        for name in row["images"]:
            with Image.open(BytesIO(pictures[name])) as original:
                images.append(original.convert("RGB"))
        items.append((row, images, dict(prior)))

    for arm in ("direct", "retry", "compact"):
        eligible = [item for item in items if arm in missing_arms(item[0], item[2])]
        ask(engine, eligible, arm)
    return [(row, replies) for row, _, replies in items]


def generate_pending(pending, pictures, engines):
    """Yield finished batches in processing order while both workers share the queue."""
    jobs, results = Queue(), Queue()
    lock, stop = Lock(), Event()
    for job in pending:
        jobs.put(job)

    def worker(engine):
        try:
            while not stop.is_set():
                with lock:
                    size = jobs.qsize()
                    limit = min(engine["batch_limit"], (size + len(engines) - 1) // len(engines))
                    batch = [jobs.get_nowait() for _ in range(limit)]
                if not batch:
                    break
                results.put(process_batch(engine, batch, pictures))
        except BaseException:
            stop.set()
            raise
        finally:
            results.put(None)

    with ThreadPoolExecutor(max_workers=len(engines)) as pool:
        futures = [pool.submit(worker, engine) for engine in engines]
        alive = len(futures)
        try:
            while alive:
                result = results.get()
                if result is None:
                    alive -= 1
                else:
                    yield result
            for future in futures:
                future.result()
        finally:
            stop.set()
