"""Ask the model. Two 2B processes run side by side, each doing half of the passes. 7B uses both GPUs."""
import subprocess
import sys
import time

from reason_rft.config import MAX_NEW_TOKENS, ROOT, TOP_K, TOP_P
from reason_rft.download import model_folder
from reason_rft.environment import clean_env
from reason_rft.gpu import check_gpus, gpus_needed, pick_dtype
from reason_rft.predictions import read_predictions, write_predictions
from reason_rft.questions import core_questions
from reason_rft.run_job import answer_questions

from .settings import LIMITS, PASSES, RESULTS, find_run, in_split
from .views import view_file


def generate(run_id, split):
    """Start one worker per GPU (2B) or one worker on both GPUs (7B), and wait for them."""
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    job, _ = find_run(run_id)
    n = gpus_needed(job["size"], gpus)
    if not n:
        sys.exit("This model does not fit on this machine. On Kaggle choose GPU T4 x2.")
    groups = [[g["id"] for g in gpus[k:k + n]] for k in range(0, len(gpus) - n + 1, n)]

    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for part, ids in enumerate(groups):
        command = [sys.executable, "-m", "improvement.run", "worker", "--run", run_id, "--split", split,
                   "--part", str(part), "--parts", str(len(groups)), "--gpus", str(n), "--dtype", dtype]
        log = logs / f"{run_id}-{part}.log"
        process = subprocess.Popen(command, stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=ROOT,
                                   env=clean_env(CUDA_VISIBLE_DEVICES=",".join(ids)))
        workers.append((process, log))

    while any(process.poll() is None for process, _ in workers):
        time.sleep(30)
        for _, log in workers:
            progress = [x for x in log.read_text(errors="replace").splitlines() if x.startswith(run_id)]
            print(time.strftime("[%H:%M]"), progress[-1] if progress else "loading the model...", flush=True)
    for process, log in workers:
        if process.returncode:
            print("\n".join(log.read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"A worker stopped with code {process.returncode}. Run again to continue.")


def worker(run_id, split, part, parts, gpus, dtype):
    """Run every parts-th pass, starting with pass number part. Finished answers are kept. Returns an exit code."""
    job, benchmark = find_run(run_id)
    questions = [q for q in core_questions(benchmark, job["method"]) if in_split(q["i"], split)]
    folder = RESULTS / run_id
    folder.mkdir(parents=True, exist_ok=True)

    remaining = []
    for name in list(PASSES)[part::parts]:
        file = folder / f"{name}.jsonl"
        done = read_predictions(file)
        if done:
            write_predictions(file, done)  # removes a cut-off last line
        left = [q for q in questions if q["i"] not in done]
        print(f"{run_id}/{name}: {len(questions) - len(left)}/{len(questions)} already done", flush=True)
        if left:
            remaining.append((name, file, left))
    if not remaining:
        return 0

    from reason_rft.models import VLLMModel
    from vllm import SamplingParams
    model = VLLMModel(str(model_folder(job["model"])), dtype, gpus, LIMITS)
    for name, file, left in remaining:
        view, temperature, seed = PASSES[name]
        model.sampling = SamplingParams(temperature=temperature, top_p=TOP_P, top_k=TOP_K,
                                        max_tokens=MAX_NEW_TOKENS, seed=seed)
        left = [{**q, "images": [view_file(f, view) for f in q["images"]]} for q in left]
        code = answer_questions(model, f"{run_id}/{name}", file, left, 0)
        if code:
            return code
    return 0
