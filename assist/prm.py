"""Score the 8 sampled answers with the process reward model (settings.PRM), one worker per GPU.

For every reply with a readable answer: split it into steps, build the PRM's conversation (system prompt; image +
question + step 1; "+"; step 2; "+"; ...; last step; "+"), run it once, and read at every "+" position the
probability of "+" against "-". Saved per reply in prm.part<k>.jsonl: {"i", "pass", "steps", "plus": [...]}.
Unreadable replies are not scored (they are never picked).
"""
import json
import math
import re
import sys
from pathlib import Path

from reason_rft.predictions import read_predictions

from .generate import benchmark, folder, read_pass, rows, share, split_numbers
from .settings import MAX_STEPS, PRM, PRM_DTYPE, PRM_MAX_PIXELS, PRM_MIN_PIXELS, PRM_SYSTEM, RUN, SAMPLES, passes_for

PLUS, MINUS = "+", "-"


def answer_text(record):
    found = re.search(r"<answer>(.*?)</answer>", record["pred"], re.S)
    if record.get("finish") != "stop" or not found:
        return None
    return found.group(1).strip()


def steps_of(record):
    """The reply's reasoning as at most MAX_STEPS steps, then the final answer; None if it has no readable answer."""
    answer = answer_text(record)
    if answer is None:
        return None
    text = record["pred"]
    think = re.search(r"<think>(.*?)</think>", text, re.S)
    think = (think.group(1) if think else text.split("<answer>")[0]).strip()
    parts = [x.strip() for x in think.split("\n") if x.strip()]
    if len(parts) <= 1:
        parts = [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z(\\$])", think) if x.strip()]
    if len(parts) > MAX_STEPS:  # merge neighbours evenly
        size = len(parts) / MAX_STEPS
        parts = [" ".join(parts[round(k * size):round((k + 1) * size)]) for k in range(MAX_STEPS)]
    return [p for p in parts if p] + [f"Final answer: {answer}"]


def download_prm():
    from huggingface_hub import HfApi, snapshot_download
    from reason_rft.download import model_folder
    version = HfApi().model_info(PRM).sha
    path = snapshot_download(PRM, revision=version, local_dir=model_folder(PRM),
                             ignore_patterns=["checkpoint-*", "checkpoint-*/*", "run_logs/*", "training_args.bin"])
    # The config was saved by transformers 4.55 (nested text_config); ours is 4.50, which fails on it. The top-level
    # fields already hold the same values, and the weights use the old names, so drop text_config. There is no
    # lm_head in the weights: the output layer is tied to the input embeddings, so say so at the top level.
    file = Path(path) / "config.json"
    config = json.loads(file.read_text(encoding="utf-8"))
    if "text_config" in config:
        config["tie_word_embeddings"] = config["text_config"].get("tie_word_embeddings", True)
        del config["text_config"]
        file.unlink()  # may be a link into the cache
        file.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return str(path), version


class Scorer:
    def __init__(self):
        import torch
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        path, version = download_prm()
        print("PRM:", PRM, version, flush=True)
        self.torch = torch
        split = PRM_DTYPE == "float32"  # too big for one T4: spread over the visible GPUs
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            path, torch_dtype=getattr(torch, PRM_DTYPE), attn_implementation="sdpa",
            device_map="auto" if split else None)
        if not split:
            self.model = self.model.to("cuda")
        self.model.eval()
        head, embed = self.model.get_output_embeddings().weight, self.model.get_input_embeddings().weight
        assert head.data_ptr() == embed.data_ptr() or torch.equal(head, embed), "output layer is not tied"
        self.processor = AutoProcessor.from_pretrained(path, min_pixels=PRM_MIN_PIXELS, max_pixels=PRM_MAX_PIXELS)
        tok = self.processor.tokenizer
        self.plus = tok.encode(PLUS, add_special_tokens=False)
        self.minus = tok.encode(MINUS, add_special_tokens=False)
        assert len(self.plus) == 1 and len(self.minus) == 1, (self.plus, self.minus)
        self.plus, self.minus = self.plus[0], self.minus[0]
        self.marker = tok.encode("<|im_start|>assistant\n", add_special_tokens=False)

    def messages(self, question, steps):
        out = [{"role": "system", "content": [{"type": "text", "text": PRM_SYSTEM}]}]
        for k, step in enumerate(steps):
            if k == 0:
                text = f"### Question:\n{question}\n\n### Solution Process:\n{step}"
                out.append({"role": "user", "content": [{"type": "image"}, {"type": "text", "text": text}]})
            else:
                out.append({"role": "user", "content": [{"type": "text", "text": step}]})
            out.append({"role": "assistant", "content": [{"type": "text", "text": PLUS}]})
        return out

    def score(self, image, question, steps):
        """P('+') against '-' for every step."""
        from PIL import Image
        text = self.processor.apply_chat_template(self.messages(question, steps), tokenize=False,
                                                  add_generation_prompt=False)
        picture = Image.open(image).convert("RGB")
        inputs = self.processor(text=[text], images=[picture], return_tensors="pt").to("cuda")
        ids = inputs["input_ids"][0].tolist()
        m = len(self.marker)
        where = [j + m - 1 for j in range(len(ids) - m) if ids[j:j + m] == self.marker and ids[j + m] == self.plus]
        if len(where) != len(steps):
            raise RuntimeError(f"found {len(where)} verdict positions for {len(steps)} steps")
        with self.torch.no_grad():
            logits = self.model(**inputs).logits[0, where][:, [self.plus, self.minus]].float()
        probs = self.torch.softmax(logits, dim=-1)[:, 0].tolist()
        return probs


def worker(split, part, parts):
    numbers = [i for i in split_numbers(split) if share(i, split, parts) == part]
    file = folder() / f"prm.part{part}.jsonl"
    done = set()
    if file.exists():
        for line in file.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                done.add((r["i"], r["pass"]))
            except (json.JSONDecodeError, KeyError):
                pass
    samples = [n for n in SAMPLES if n in passes_for(split)]
    replies = {n: read_pass(n) for n in samples}
    from reason_rft.questions import core_questions
    images = {q["i"]: q["images"][0] for q in core_questions(benchmark(), "RFT")}
    jobs = [(i, n) for i in numbers for n in samples if (i, n) not in done and steps_of(replies[n][i])]
    total = len(jobs) + len(done)
    print(f"{RUN}/prm: {len(done)}/{total} already done", flush=True)
    if not jobs:
        return 0
    scorer = Scorer()
    with open(file, "a", encoding="utf-8") as f:
        for k, (i, n) in enumerate(jobs, 1):
            steps = steps_of(replies[n][i])
            plus = scorer.score(images[i], rows()[i]["problem"], steps)
            f.write(json.dumps({"i": i, "pass": n, "steps": len(steps), "plus": plus}) + "\n")
            f.flush()
            if k % 20 == 0 or k == len(jobs):
                print(f"{RUN}/prm: {len(done) + k}/{total}", flush=True)
    return 0


def read_scores():
    """{(i, pass): [P('+') per step]} from all workers' files."""
    found = {}
    for file in sorted(folder().glob("prm.part*.jsonl")):
        for line in file.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            found[(r["i"], r["pass"])] = r["plus"]
    return found


def finite(plus):
    return all(isinstance(p, float) and math.isfinite(p) for p in plus)


if __name__ == "__main__":
    sys.exit("Use: python -m assist.run prmworker")
