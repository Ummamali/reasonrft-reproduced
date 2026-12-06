"""Ask the box finders for every box query. One worker per box model, each on its own GPU (2B fits on one T4).

Same image size limit as the reproduction. Finished replies are kept, so a stopped session can continue.
"""
import subprocess
import sys
import time

from reason_rft.config import LIMITS, ROOT, TOP_K, TOP_P
from reason_rft.download import model_folder
from reason_rft.environment import clean_env
from reason_rft.gpu import check_gpus, pick_dtype
from reason_rft.predictions import read_predictions, write_predictions

from .queries import split_queries
from .settings import BOX_MODELS, MAX_TOKENS, PASSES, RESULTS, boxes_file, passes_for


def generate(split):
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    models = list(BOX_MODELS)
    parts = min(len(gpus), len(models))
    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for part in range(parts):
        command = [sys.executable, "-m", "locate.run", "worker", "--split", split, "--part", str(part),
                   "--parts", str(parts), "--dtype", dtype]
        log = logs / f"{split}-{part}.log"
        process = subprocess.Popen(command, stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=ROOT,
                                   env=clean_env(CUDA_VISIBLE_DEVICES=gpus[part]["id"]))
        workers.append((process, log))

    while any(process.poll() is None for process, _ in workers):
        time.sleep(30)
        for _, log in workers:
            progress = [x for x in log.read_text(errors="replace").splitlines() if x.startswith(tuple(models))]
            print(time.strftime("[%H:%M]"), progress[-1] if progress else "loading the model...", flush=True)
    for process, log in workers:
        if process.returncode:
            print("\n".join(log.read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"A worker stopped with code {process.returncode}. Run again to continue.")


def worker(split, part, parts, dtype):
    """Every box model number part, part + parts, ...: all passes of the split. Returns an exit code."""
    queries = split_queries(split)
    print(f"{len(queries)} box queries in the {split} split", flush=True)
    for model in list(BOX_MODELS)[part::parts]:
        remaining = []
        for name in passes_for(split):
            file = boxes_file(model, name)
            file.parent.mkdir(parents=True, exist_ok=True)
            done = read_predictions(file)
            if done:
                write_predictions(file, done)  # removes a cut-off last line
            left = [q for q in queries if q["i"] not in done]
            print(f"{model}/{name}: {len(queries) - len(left)}/{len(queries)} already done", flush=True)
            if left:
                remaining.append((name, file, left))
        if not remaining:
            continue

        from reason_rft.models import VLLMModel
        from reason_rft.run_job import answer_questions
        from vllm import SamplingParams
        llm = VLLMModel(str(model_folder(BOX_MODELS[model])), dtype, 1, LIMITS["core"])
        for name, file, left in remaining:
            temperature, seed = PASSES[name]
            llm.sampling = SamplingParams(temperature=temperature, top_p=TOP_P, top_k=TOP_K, max_tokens=MAX_TOKENS,
                                          seed=seed)
            code = answer_questions(llm, f"{model}/{name}", file, left, 0)
            if code:
                return code
        del llm
        import gc
        import torch
        gc.collect()
        torch.cuda.empty_cache()
    return 0
