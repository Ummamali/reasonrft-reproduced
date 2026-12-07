"""Ask Reason-RFT: the plain answer, the answer with theorem cards, and 8 sampled answers.

One worker per GPU, each with its own share of the questions (every parts-th question). Each worker writes its own
files (<pass>.part<k>.jsonl); they are read together. Image size limit and sampling settings are those of the
reproduction. Finished replies are kept, so a stopped run continues where it was.
"""
import subprocess
import sys
import time
from functools import lru_cache

from improvement.settings import find_run
from reason_rft.config import LIMITS, MAX_NEW_TOKENS, ROOT, TOP_K, TOP_P
from reason_rft.download import download_model
from reason_rft.environment import clean_env
from reason_rft.gpu import check_gpus, gpus_needed, pick_dtype
from reason_rft.predictions import read_predictions, write_predictions
from reason_rft.questions import core_questions, core_rows

from . import cards
from .settings import PASSES, RESULTS, RUN, in_split, passes_for


def folder():
    return RESULTS / RUN


def read_pass(name):
    """Every saved reply of a pass, from all workers' files, by question number."""
    found = {}
    for file in sorted(folder().glob(f"{name}.part*.jsonl")):
        found.update(read_predictions(file))
    return found


@lru_cache(maxsize=1)
def benchmark():
    return find_run(RUN)[1]


@lru_cache(maxsize=1)
def rows():
    return core_rows(benchmark())


def card_prefix(i):
    return cards.prefix(rows()[i]["problem"])


def questions_for(name, split):
    base = [q for q in core_questions(benchmark(), "RFT") if in_split(q["i"], split)]
    if PASSES[name][0] == "plain":
        return base
    out = []
    for q in base:  # cards: only where a card fits
        extra = card_prefix(q["i"])
        if extra:
            out.append({**q, "content": q["content"][:-1] + [{"type": "text", "text": extra + q["content"][-1]["text"]}]})
    return out


@lru_cache(maxsize=None)
def split_numbers(split):
    return [q["i"] for q in core_questions(benchmark(), "RFT") if in_split(q["i"], split)]


def share(i, split, parts):
    return split_numbers(split).index(i) % parts


def start_workers(step, split, n_gpus_each, extra=()):
    """Start one worker per group of GPUs and wait for them, printing their progress."""
    gpus = check_gpus("vllm")
    groups = [[g["id"] for g in gpus[k:k + n_gpus_each]] for k in range(0, len(gpus) - n_gpus_each + 1, n_gpus_each)]
    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for part, ids in enumerate(groups):
        command = [sys.executable, "-m", "assist.run", step, "--split", split, "--part", str(part),
                   "--parts", str(len(groups)), *extra]
        log = logs / f"{step}-{split}-{part}.log"
        process = subprocess.Popen(command, stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=ROOT,
                                   env=clean_env(CUDA_VISIBLE_DEVICES=",".join(ids)))
        workers.append((process, log))
    while any(process.poll() is None for process, _ in workers):
        time.sleep(30)
        for _, log in workers:
            progress = [x for x in log.read_text(errors="replace").splitlines() if x.startswith(RUN)]
            print(time.strftime("[%H:%M]"), progress[-1] if progress else "loading the model...", flush=True)
    for process, log in workers:
        if process.returncode:
            print("\n".join(log.read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"A worker stopped with code {process.returncode}. Run again to continue.")


def generate(split):
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    job, _ = find_run(RUN)
    n = gpus_needed(job["size"], gpus)
    if not n:
        sys.exit("This model does not fit on this machine. On Kaggle choose GPU T4 x2.")
    start_workers("worker", split, n, ["--gpus", str(n), "--dtype", dtype])


def worker(split, part, parts, gpus, dtype):
    """Run every pass, in order, on every parts-th question starting at part."""
    folder().mkdir(parents=True, exist_ok=True)
    job, _ = find_run(RUN)
    model = None
    for name in passes_for(split):
        _, temperature, seed = PASSES[name]
        file = folder() / f"{name}.part{part}.jsonl"
        mine = read_predictions(file)
        if mine:
            write_predictions(file, mine)  # removes a cut-off last line
        done = read_pass(name)
        mine_now = [q for q in questions_for(name, split) if share(q["i"], split, parts) == part]
        left = [q for q in mine_now if q["i"] not in done]
        print(f"{RUN}/{name}: {len(mine_now) - len(left)}/{len(mine_now)} already done", flush=True)
        if not left:
            continue
        if model is None:
            from reason_rft.models import VLLMModel
            path, _ = download_model(job["model"])
            model = VLLMModel(path, dtype, gpus, LIMITS["core"])
        from reason_rft.run_job import answer_questions
        from vllm import SamplingParams
        model.sampling = SamplingParams(temperature=temperature, top_p=TOP_P, top_k=TOP_K,
                                        max_tokens=MAX_NEW_TOKENS, seed=seed)
        code = answer_questions(model, f"{RUN}/{name}", file, left, 0)
        if code:
            return code
    return 0
