"""Ask the model the counting questions (and, for the new runs, the original question 5 times at T=0.7).

One worker per GPU for 2B, one worker on both GPUs for 7B. Same model folder, image size limit and sampling settings
as the saved replies in improvement/, so the only change is the question.
"""
import subprocess
import sys
import time

from improvement.generate import large_image_folder, make_large_image_folder
from improvement.settings import LIMITS, find_run
from reason_rft.config import MAX_NEW_TOKENS, ROOT, TOP_K, TOP_P
from reason_rft.environment import clean_env
from reason_rft.gpu import check_gpus, gpus_needed, pick_dtype
from reason_rft.predictions import read_predictions, write_predictions
from reason_rft.questions import author_prompts, core_questions, core_rows

from .program import plan, query_text
from .settings import (ANSWER_PASSES, FIRST_RUN, PASSES, RESULTS, SMOKE_PASSES, answers_folder, counts_folder,
                       in_split)


def counting_questions(run, split=None):
    """Every counting question, in a fixed order over all 1000 questions, so its number 'i' never changes.

    Each one: the image of VC question 'question', asking for the count of 'filter'. Only those of the split's
    questions are returned.
    """
    job, benchmark = find_run(run)
    prompt = author_prompts()["COT_CLEVR_MATH_QUESTION_PROMPT"]  # the prompt of every saved reply
    rows = core_rows(benchmark)
    out = []
    for q in core_questions(benchmark, job["method"]):
        p = plan(rows[q["i"]]["problem"], benchmark)
        for _, f in (p["terms"] if p else []):
            text = query_text(f, benchmark)
            out.append({**q, "i": len(out), "question": q["i"], "filter": f, "id": f"{q['id']}|{text}",
                        "content": [{"type": "image"}] * len(q["images"]) +
                                   [{"type": "text", "text": prompt.format(Question=text)}]})
    return [c for c in out if split is None or in_split(c["question"], split)]


def passes_for(split):
    return SMOKE_PASSES if split == "smoke" else list(PASSES)


def work_list(run, split):
    """[(pass name, output file, questions, (temperature, seed))]: the answer passes first, then the counts."""
    job, benchmark = find_run(run)
    work = []
    if run != FIRST_RUN:  # the first run reuses the answers of improvement/
        questions = [q for q in core_questions(benchmark, job["method"]) if in_split(q["i"], split)]
        work += [(name, answers_folder(run) / f"{name}.jsonl", questions, ANSWER_PASSES[name]) for name in ANSWER_PASSES]
    counts = counting_questions(run, split)
    work += [(name, counts_folder(run) / f"{name}.jsonl", counts, PASSES[name]) for name in passes_for(split)]
    return work


def generate(run, split):
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    job, _ = find_run(run)
    n = gpus_needed(job["size"], gpus)
    if not n:
        sys.exit("This model does not fit on this machine. On Kaggle choose GPU T4 x2.")
    make_large_image_folder(job)
    groups = [[g["id"] for g in gpus[k:k + n]] for k in range(0, len(gpus) - n + 1, n)]

    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for part, ids in enumerate(groups):
        command = [sys.executable, "-m", "counting.run", "worker", "--run", run, "--split", split,
                   "--part", str(part), "--parts", str(len(groups)), "--gpus", str(n), "--dtype", dtype]
        log = logs / (f"{split}-{part}.log" if run == FIRST_RUN else f"{run}-{split}-{part}.log")
        process = subprocess.Popen(command, stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=ROOT,
                                   env=clean_env(CUDA_VISIBLE_DEVICES=",".join(ids)))
        workers.append((process, log))

    while any(process.poll() is None for process, _ in workers):
        time.sleep(30)
        for _, log in workers:
            progress = [x for x in log.read_text(errors="replace").splitlines() if x.startswith(run)]
            print(time.strftime("[%H:%M]"), progress[-1] if progress else "loading the model...", flush=True)
    for process, log in workers:
        if process.returncode:
            print("\n".join(log.read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"A worker stopped with code {process.returncode}. Run again to continue.")


def worker(run, split, part, parts, gpus, dtype):
    """Run every parts-th pass, starting with pass number part. Finished replies are kept. Returns an exit code."""
    job, _ = find_run(run)
    remaining = []
    for name, file, questions, sampling in work_list(run, split)[part::parts]:
        file.parent.mkdir(parents=True, exist_ok=True)
        done = read_predictions(file)
        if done:
            write_predictions(file, done)  # removes a cut-off last line
        left = [q for q in questions if q["i"] not in done]
        print(f"{run}/{name}: {len(questions) - len(left)}/{len(questions)} already done", flush=True)
        if left:
            remaining.append((name, file, left, sampling))
    if not remaining:
        return 0

    from reason_rft.models import VLLMModel
    from reason_rft.run_job import answer_questions
    from vllm import SamplingParams
    model = VLLMModel(str(large_image_folder(job)), dtype, gpus, LIMITS)
    for name, file, left, (temperature, seed) in remaining:
        model.sampling = SamplingParams(temperature=temperature, top_p=TOP_P, top_k=TOP_K,
                                        max_tokens=MAX_NEW_TOKENS, seed=seed)
        code = answer_questions(model, f"{run}/{name}", file, left, 0)
        if code:
            return code
    return 0
