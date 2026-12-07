"""Ask Reason-RFT: plain answers, and answers with diagram facts in front of the question.

One worker per GPU, each with its own share of the questions (every parts-th question). Each worker writes its own
files (<pass>.part<k>.jsonl); they are read together. Image size limit and sampling settings are those of the
reproduction.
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
from reason_rft.questions import core_questions

from .convert import describe
from .settings import FACTS_PREFIX, MAX_FACTS_CHARS, PASSES, RESULTS, RUN, facts_data, in_split


def folder():
    return RESULTS / RUN


def read_pass(name):
    """Every saved reply of a pass, from all workers' files, by question number."""
    found = {}
    for file in sorted(folder().glob(f"{name}.part*.jsonl")):
        found.update(read_predictions(file))
    return found


def facts_text(i, source):
    """The facts of question i's diagram, from the 'annotated' or 'parser' file."""
    data = facts_data()
    return describe(data[source][str(data["items"][str(i)])], MAX_FACTS_CHARS)


def questions_for(name, split):
    _, benchmark = find_run(RUN)
    base = [q for q in core_questions(benchmark, "RFT") if in_split(q["i"], split)]
    source = PASSES[name][0]
    if source == "none":
        return base
    out = []
    for q in base:
        text = FACTS_PREFIX.format(Facts=facts_text(q["i"], source)) + q["content"][-1]["text"]
        out.append({**q, "content": q["content"][:-1] + [{"type": "text", "text": text}]})
    return out


@lru_cache(maxsize=None)
def split_numbers(split):
    return sorted(int(i) for i in facts_data()["items"] if in_split(int(i), split))


def share(i, split, parts):
    return split_numbers(split).index(i) % parts


def generate(split):
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    job, _ = find_run(RUN)
    n = gpus_needed(job["size"], gpus)
    if not n:
        sys.exit("This model does not fit on this machine. On Kaggle choose GPU T4 x2.")
    groups = [[g["id"] for g in gpus[k:k + n]] for k in range(0, len(gpus) - n + 1, n)]

    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for part, ids in enumerate(groups):
        command = [sys.executable, "-m", "facts.run", "worker", "--split", split, "--part", str(part),
                   "--parts", str(len(groups)), "--gpus", str(n), "--dtype", dtype]
        log = logs / f"{split}-{part}.log"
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


def worker(split, part, parts, gpus, dtype):
    """Run every pass, in order, on every parts-th question starting at part. Finished replies are kept."""
    folder().mkdir(parents=True, exist_ok=True)
    job, _ = find_run(RUN)
    model = None
    for name, (_, temperature, seed) in PASSES.items():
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
