"""Ask the model the counting questions. One worker per GPU, each doing some of the passes.

Same model folder, image size limit and sampling settings as the saved replies in improvement/, so the only change
is the question.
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
from .settings import COUNTS, PASSES, RESULTS, RUN, SMOKE_PASSES, in_split


def counting_questions(split=None):
    """Every counting question, in a fixed order over all 1000 questions, so its number 'i' never changes.

    Each one: the image of VC-DS question 'question', asking for the count of 'filter'. Only those of the split's
    questions are returned.
    """
    job, benchmark = find_run(RUN)
    prompt = author_prompts()["COT_CLEVR_MATH_QUESTION_PROMPT"]  # the prompt of every saved reply
    rows = core_rows(benchmark)
    out = []
    for q in core_questions(benchmark, job["method"]):
        p = plan(rows[q["i"]]["problem"])
        for _, f in (p["terms"] if p else []):
            text = query_text(f)
            out.append({**q, "i": len(out), "question": q["i"], "filter": f, "id": f"{q['id']}|{text}",
                        "content": [{"type": "image"}] * len(q["images"]) +
                                   [{"type": "text", "text": prompt.format(Question=text)}]})
    return [c for c in out if split is None or in_split(c["question"], split)]


def passes_for(split):
    return SMOKE_PASSES if split == "smoke" else list(PASSES)


def generate(split):
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    job, _ = find_run(RUN)
    n = gpus_needed(job["size"], gpus)
    if not n:
        sys.exit("This model does not fit on this machine. On Kaggle choose GPU T4 x2.")
    make_large_image_folder(job)
    groups = [[g["id"] for g in gpus[k:k + n]] for k in range(0, len(gpus) - n + 1, n)]

    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for part, ids in enumerate(groups):
        command = [sys.executable, "-m", "counting.run", "worker", "--split", split,
                   "--part", str(part), "--parts", str(len(groups)), "--gpus", str(n), "--dtype", dtype]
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
    """Run every parts-th pass, starting with pass number part. Finished counts are kept. Returns an exit code."""
    job, _ = find_run(RUN)
    questions = counting_questions(split)
    COUNTS.mkdir(parents=True, exist_ok=True)

    remaining = []
    for name in passes_for(split)[part::parts]:
        file = COUNTS / f"{name}.jsonl"
        done = read_predictions(file)
        if done:
            write_predictions(file, done)  # removes a cut-off last line
        left = [q for q in questions if q["i"] not in done]
        print(f"{RUN}/{name}: {len(questions) - len(left)}/{len(questions)} already done", flush=True)
        if left:
            remaining.append((name, file, left))
    if not remaining:
        return 0

    from reason_rft.models import VLLMModel
    from vllm import SamplingParams
    model = VLLMModel(str(large_image_folder(job)), dtype, gpus, LIMITS)
    for name, file, left in remaining:
        temperature, seed = PASSES[name]
        model.sampling = SamplingParams(temperature=temperature, top_p=TOP_P, top_k=TOP_K,
                                        max_tokens=MAX_NEW_TOKENS, seed=seed)
        from reason_rft.run_job import answer_questions
        code = answer_questions(model, f"{RUN}/{name}", file, left, 0)
        if code:
            return code
    return 0
