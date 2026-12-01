"""Quick check on a few questions before spending GPU hours."""
import json
import re
import shutil
import subprocess
import sys
import time

from .config import JOBS, LOGS, OUT, ROOT, SMOKE, WORK
from .environment import clean_env
from .gpu import check_gpus, gpus_needed, pick_dtype
from .paper import PAPER
from .predictions import read_predictions
from .questions import load_questions
from .run_all import job_command
from .scoring import score_run

SMOKE_JOBS = {"2B": ["core-2B-RFT-VC", "core-2B-ZS"], "7B": ["core-7B-RFT-VC"]}
SMOKE_N = 16
LOWEST_OK = 60  # Reason-RFT should score about 96 on CLEVR-Math


def smoke(sizes, backend, dtype):
    gpus = check_gpus(backend)
    dtype = pick_dtype(dtype, gpus)
    WORK.mkdir(parents=True, exist_ok=True)
    print(f"dtype {dtype}, backend {backend}, free disk {shutil.disk_usage(WORK).free / 1e9:.0f} GB", flush=True)
    shutil.rmtree(SMOKE, ignore_errors=True)

    report, problems, tested = {}, [], []
    for size in sizes:
        n_gpus = gpus_needed(size, gpus)
        if not n_gpus:
            print(f"{size}: skipped, not enough GPU memory (use Kaggle GPU T4 x2)")
            report[size] = "skipped"
            continue
        tested.append(size)
        for job_id in SMOKE_JOBS[size]:
            problems += test_job(job_id, backend, dtype, gpus[:n_gpus], report)

    report["problems"] = problems
    path = OUT / "smoke_results.json"
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {path}")
    if problems:
        sys.exit("SMOKE TEST FAILED\n  " + "\n  ".join(problems))
    if not tested:
        sys.exit("SMOKE TEST DID NOT RUN: no selected model size fits on this machine.")
    not_tested = [f" ({size} NOT tested)" for size in sizes if size not in tested]
    print("SMOKE TEST PASSED for " + ", ".join(tested) + "".join(not_tested))


def test_job(job_id, backend, dtype, gpus, report):
    """Run one job, check its scores and add them to the report. Returns a list of problems."""
    print(f"--- {job_id} on {len(gpus)} GPU(s), downloading and loading the model...", flush=True)
    start = time.time()
    error = run_smoke_job(job_id, backend, dtype, gpus)
    print(f"   {'FAILED' if error else 'finished'} after {(time.time() - start) / 60:.1f} min", flush=True)
    if error:
        report[job_id] = {"error": error}
        return [f"{job_id}: {error}"]

    problems = []
    for run_id, benchmark in JOBS[job_id]["runs"].items():
        report[run_id] = check_run(JOBS[job_id], run_id, benchmark)
        score = report[run_id]["score"]
        if run_id.endswith("RFT-ID") and score < LOWEST_OK:
            problems.append(f"{run_id}: {score:.1f}, but the paper reports {PAPER[run_id]}")
    return problems


def run_smoke_job(job_id, backend, dtype, gpus):
    """Run the job on a few questions and show its progress. Returns an error message or None."""
    process = subprocess.Popen(
        job_command(job_id, backend, dtype, len(gpus), "--limit", str(SMOKE_N)),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        cwd=ROOT, env=clean_env(CUDA_VISIBLE_DEVICES=",".join(g["id"] for g in gpus)))
    output = ""
    for line in process.stdout:
        output += line
        if re.match(r"(VC|SP|ST)-", line):
            print("   " + line, end="", flush=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    log = LOGS / f"smoke-{job_id}.log"
    log.write_text(output, encoding="utf-8")
    if process.wait():
        print(output[-6000:])
        return f"stopped with code {process.returncode}, see {log}"
    return None


def check_run(job, run_id, benchmark):
    """Score one run. Returns its entry in the report."""
    questions = load_questions(job, benchmark)[:SMOKE_N]
    preds = read_predictions(SMOKE / f"{run_id}.jsonl")
    scores, checks = score_run(job, benchmark, questions, preds)
    print(f"   {run_id}: {scores['Overall']:.1f} on {len(questions)} questions | answer {questions[0]['answer']!r} | "
          f"output {preds[0]['pred'][-100:]!r}", flush=True)
    examples = [{"answer": q["answer"], "output": preds[q["i"]]["pred"]} for q in questions[:3]]
    return {"score": scores["Overall"], "checks": checks, "examples": examples}
