"""Read every diagram once with the VLM (settings.READER): its lettered points and its labels, as JSON.

The image is enlarged to a size the model's grid accepts as is (multiples of 28 pixels, between READER_MIN_PIXELS and
READER_MAX_PIXELS), so the positions the model gives are in that image; they are mapped back to the original pixels.
Saved in read.jsonl: {"i", "id", "text", "finish", "size", "model_size", "reading"}. Finished diagrams are kept, so a
stopped run continues where it was.
"""
import json
import time
from functools import lru_cache
from pathlib import Path

from improvement.settings import find_run
from reason_rft.questions import core_questions

from .geometry import parse_reading, rescale
from .settings import (READER, READER_GPUS, READER_MAX_PIXELS, READER_MAX_TOKENS, READER_MIN_PIXELS, READER_PROMPT,
                       RESULTS, RUN, in_split)


@lru_cache(maxsize=1)
def benchmark():
    return find_run(RUN)[1]


def questions(split):
    return [q for q in core_questions(benchmark(), "RFT") if in_split(q["i"], split)]


def reading_file():
    return RESULTS / RUN / "read.jsonl"


def read_readings():
    found = {}
    file = reading_file()
    if file.exists():
        for line in file.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                found[r["i"]] = r
            except (json.JSONDecodeError, KeyError):
                pass  # a line cut off when a session stopped
    return found


def download_reader():
    from reason_rft.download import download_model
    path, version = download_model(READER)
    # transformers 4.50 cannot read a config saved by a newer version (nested text_config); the top-level fields hold
    # the same values. Only changed if needed.
    file = Path(path) / "config.json"
    config = json.loads(file.read_text(encoding="utf-8"))
    if "text_config" in config:
        for k, v in config["text_config"].items():
            config.setdefault(k, v)
        del config["text_config"]
        file.unlink()
        file.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return path, version


def model_size(width, height):
    from transformers.models.qwen2_vl.image_processing_qwen2_vl import smart_resize
    h, w = smart_resize(height, width, factor=28, min_pixels=READER_MIN_PIXELS, max_pixels=READER_MAX_PIXELS)
    return w, h


def read(split):
    done = read_readings()
    todo = [q for q in questions(split) if q["i"] not in done]
    print(f"{RUN}/read: {len(done)} already done, {len(todo)} to read", flush=True)
    if not todo:
        return
    from PIL import Image
    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams
    path, version = download_reader()
    print("Reader:", READER, version, flush=True)
    processor = AutoProcessor.from_pretrained(path)
    extra = {"distributed_executor_backend": "mp"} if READER_GPUS > 1 else {}
    llm = LLM(model=path, dtype="float16", tensor_parallel_size=READER_GPUS, gpu_memory_utilization=0.9,
              max_model_len=8192, limit_mm_per_prompt={"image": 1},
              mm_processor_kwargs={"min_pixels": READER_MIN_PIXELS, "max_pixels": READER_MAX_PIXELS},
              enforce_eager=True, seed=0, **extra)
    prompt = processor.apply_chat_template(
        [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": READER_PROMPT}]}],
        tokenize=False, add_generation_prompt=True)
    sampling = SamplingParams(temperature=0.0, max_tokens=READER_MAX_TOKENS, seed=0)
    reading_file().parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    with open(reading_file(), "a", encoding="utf-8") as f:
        for k in range(0, len(todo), 32):
            batch = todo[k:k + 32]
            requests, sizes = [], []
            for q in batch:
                image = Image.open(q["images"][0]).convert("RGB")
                w2, h2 = model_size(*image.size)
                sizes.append((image.size, (w2, h2)))
                requests.append({"prompt": prompt, "multi_modal_data": {"image": image.resize((w2, h2), Image.BICUBIC)}})
            outputs = llm.generate(requests, sampling_params=sampling, use_tqdm=False)
            for q, out, ((w, h), (w2, h2)) in zip(batch, outputs, sizes):
                text = out.outputs[0].text
                reading = rescale(parse_reading(text), w / w2, h / h2)
                f.write(json.dumps({"i": q["i"], "id": q["id"], "text": text, "finish": out.outputs[0].finish_reason,
                                    "size": [w, h], "model_size": [w2, h2], "reading": reading},
                                   ensure_ascii=False) + "\n")
            f.flush()
            print(f"{RUN}/read: {len(done) + k + len(batch)}/{len(done) + len(todo)} in {time.time() - start:.0f}s",
                  flush=True)
