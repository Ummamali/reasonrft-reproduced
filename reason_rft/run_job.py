"""Run one model on its benchmarks. Started as its own process, so GPU memory is freed when it ends."""
import json
import shutil
import time

from .config import LIMITS, META, PREDS, SMOKE
from .download import download_model, model_folder
from .models import load_model
from .predictions import append_predictions, read_predictions, write_predictions
from .questions import load_questions

# Exit codes
FINISHED, TIME_LIMIT, BROKEN = 0, 3, 4


def run_job(job, backend, dtype, gpus, limit, deadline):
    """Returns an exit code."""
    folder = SMOKE if limit else PREDS  # a smoke test must not mix with real answers
    folder.mkdir(parents=True, exist_ok=True)
    remaining = find_remaining(job, folder, limit)
    if not remaining:
        return FINISHED

    path, version = download_model(job["model"])
    if not limit:
        save_settings(job, version, backend, dtype, gpus)
    model = load_model(backend, path, dtype, gpus, LIMITS[job["stage"]])

    code = FINISHED
    for run_id, file, questions in remaining:
        code = answer_questions(model, run_id, file, questions, deadline)
        if code != FINISHED:
            break

    del model
    shutil.rmtree(model_folder(job["model"]), ignore_errors=True)  # make room for the next model
    return code


def find_remaining(job, folder, limit):
    """Questions that still need an answer, as (run ID, output file, questions)."""
    remaining = []
    for run_id, benchmark in job["runs"].items():
        questions = load_questions(job, benchmark)
        if limit:
            questions = questions[:limit]
        file = folder / f"{run_id}.jsonl"
        done = read_predictions(file)
        if done:
            write_predictions(file, done)  # removes a cut-off last line
        left = [q for q in questions if q["i"] not in done]
        print(f"{run_id}: {len(questions) - len(left)}/{len(questions)} already done", flush=True)
        if left:
            remaining.append((run_id, file, left))
    return remaining


def save_settings(job, version, backend, dtype, gpus):
    META.mkdir(parents=True, exist_ok=True)
    (META / f"{job['id']}.json").write_text(json.dumps({
        "repo": job["model"], "revision": version, "backend": backend, "dtype": dtype, "tensor_parallel": gpus}))


def answer_questions(model, run_id, file, questions, deadline):
    """Answer in batches and save after each one. Returns an exit code."""
    start = time.time()
    for k in range(0, len(questions), model.batch_size):
        if deadline and time.time() > deadline:
            print("Time limit reached, stopping. Progress is saved.", flush=True)
            return TIME_LIMIT
        batch = questions[k:k + model.batch_size]
        results = model.generate(batch)
        if looks_broken(results):
            print("Most outputs in this batch are empty or garbled. Example:", repr(results[0][0][:200]), flush=True)
            return BROKEN
        append_predictions(file, batch, results)
        print(f"{run_id}: {k + len(batch)}/{len(questions)} in {time.time() - start:.0f}s", flush=True)
    return FINISHED


def looks_broken(results):
    """True if more than half of a batch is empty or garbled."""
    bad = 0
    for text, _ in results:
        if not text.strip() or "!!!!!!" in text:
            bad += 1
    return len(results) >= 4 and bad > len(results) / 2
