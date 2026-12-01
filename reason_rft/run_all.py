"""Run every selected model: two 2B models side by side, 7B models one at a time on both GPUs."""
import subprocess
import sys
import time

from .config import LOGS, ROOT, select_jobs
from .environment import clean_env
from .gpu import check_gpus, gpus_needed, pick_dtype
from .predictions import job_complete, restore_previous_session
from .results import write_results
from .run_job import FINISHED, TIME_LIMIT

GRACE_SECONDS = 900  # extra time for a batch to finish after the limit


def run_all(stages, sizes, hours, backend, dtype):
    gpus = check_gpus(backend)
    dtype = pick_dtype(dtype, gpus)
    deadline = time.time() + hours * 3600
    restore_previous_session()
    LOGS.mkdir(parents=True, exist_ok=True)

    waiting = find_waiting_jobs(stages, sizes, gpus)
    print(f"{len(waiting)} models to run, dtype {dtype}, time limit {hours} h", flush=True)

    failed = run_jobs(waiting, gpus, backend, dtype, deadline)
    if failed:
        print("FAILED:", ", ".join(failed))
    if waiting:
        print(f"Not started before the time limit: {len(waiting)} models. Run again to continue.")
    write_results()


def find_waiting_jobs(stages, sizes, gpus):
    """Selected jobs that are not finished yet and fit on the GPUs."""
    waiting, skipped = [], []
    for job in select_jobs(stages, sizes):
        if job_complete(job):
            continue
        if gpus_needed(job["size"], gpus):
            waiting.append(job)
        else:
            skipped.append(job["id"])
    if skipped:
        print("SKIPPED, not enough GPU memory:", ", ".join(skipped))
    return waiting


def run_jobs(waiting, gpus, backend, dtype, deadline):
    """Start jobs as GPUs become free, and remove them from waiting. Returns the IDs of failed jobs."""
    free_gpus = [g["id"] for g in gpus]
    running, failed = [], []
    while waiting or running:
        # Start the next job whenever enough GPUs are free.
        while waiting and time.time() < deadline:
            n = gpus_needed(waiting[0]["size"], gpus)
            if len(free_gpus) < n:
                break
            running.append(start_job(waiting.pop(0), backend, dtype, free_gpus[:n], deadline))
            free_gpus = free_gpus[n:]
        if not running:
            break  # the time limit has passed

        time.sleep(10)
        still_running = []
        for item in running:
            if item["process"].poll() is None:  # not finished
                if time.time() > deadline + GRACE_SECONDS:
                    item["process"].kill()
                still_running.append(item)
            else:
                free_gpus += item["gpu_ids"]
                if not finished_well(item):
                    failed.append(item["id"])
        running = still_running
    return failed


def job_command(job_id, backend, dtype, n_gpus, *extra):
    """The command that runs one job. Start it from the ROOT folder."""
    return [sys.executable, "-m", "reason_rft.run", "job", job_id, "--backend", backend, "--dtype", dtype,
            "--gpus", str(n_gpus), *extra]


def start_job(job, backend, dtype, gpu_ids, deadline):
    command = job_command(job["id"], backend, dtype, len(gpu_ids), "--deadline", str(deadline))
    log = open(LOGS / f"{job['id']}.log", "w")
    process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT,
                               env=clean_env(CUDA_VISIBLE_DEVICES=",".join(gpu_ids)))
    print(f"[{now()}] start {job['id']} on GPU {','.join(gpu_ids)}", flush=True)
    return {"id": job["id"], "process": process, "gpu_ids": gpu_ids, "started": time.time()}


def finished_well(item):
    """Print how a job ended. Returns False if it failed."""
    code, job_id = item["process"].returncode, item["id"]
    minutes = (time.time() - item["started"]) / 60
    state = {FINISHED: "done", TIME_LIMIT: "paused at time limit"}.get(code, f"FAILED (code {code})")
    print(f"[{now()}] {state}: {job_id} after {minutes:.0f} min", flush=True)
    if code in (FINISHED, TIME_LIMIT):
        return True
    last_lines = (LOGS / f"{job_id}.log").read_text(errors="replace").splitlines()[-25:]
    print("   " + "\n   ".join(last_lines), flush=True)
    return False


def now():
    return time.strftime("%H:%M")
