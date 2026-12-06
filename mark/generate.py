"""Ask ST-2B-RFT every question of both arms: same prompt (plus the note for "marks"), same decoding as the
reproduction (T=0.1, 768 tokens). One worker per arm, each on its own GPU. Finished answers are kept."""
import json
import subprocess
import sys
import time

from reason_rft.config import LIMITS, ROOT, model_name
from reason_rft.download import model_folder
from reason_rft.environment import clean_env
from reason_rft.gpu import check_gpus, pick_dtype
from reason_rft.predictions import read_predictions, write_predictions

from .settings import ARMS, RESULTS

MODEL = model_name("2B", "RFT", "ST")


def answers_file(arm, run):
    return RESULTS / "preds" / arm / f"{run}.jsonl"


def questions(split, arm):
    """{run: [question]} for one arm, in the reproduction's question format."""
    out = {}
    for line in (RESULTS / f"questions_{split}.jsonl").read_text(encoding="utf-8").splitlines():
        x = json.loads(line)
        if x["arm"] == arm:
            out.setdefault(x["run"], []).append({
                "i": x["i"], "id": x["id"], "images": x["images"],
                "content": [{"type": "image"}] * len(x["images"]) + [{"type": "text", "text": x["text"]}]})
    return out


def generate(split):
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    workers = []
    for n, arms in enumerate([ARMS[k::len(gpus[:len(ARMS)])] for k in range(len(gpus[:len(ARMS)]))]):
        log = logs / f"{split}-{n}.log"
        command = [sys.executable, "-m", "mark.run", "worker", "--split", split, "--arms", ",".join(arms),
                   "--dtype", dtype]
        process = subprocess.Popen(command, stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=ROOT,
                                   env=clean_env(CUDA_VISIBLE_DEVICES=gpus[n]["id"]))
        workers.append((process, log))
    while any(p.poll() is None for p, _ in workers):
        time.sleep(30)
        for _, log in workers:
            lines = [x for x in log.read_text(errors="replace").splitlines() if x.split("/")[0] in ARMS]
            print(time.strftime("[%H:%M]"), lines[-1] if lines else "loading the model...", flush=True)
    for process, log in workers:
        if process.returncode:
            print("\n".join(log.read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"A worker stopped with code {process.returncode}. Run again to continue.")


def worker(split, arms, dtype):
    from reason_rft.models import VLLMModel
    from reason_rft.run_job import answer_questions
    llm = None
    for arm in arms:
        for run, qs in questions(split, arm).items():
            file = answers_file(arm, run)
            file.parent.mkdir(parents=True, exist_ok=True)
            done = read_predictions(file)
            if done:
                write_predictions(file, done)  # removes a cut-off last line
            left = [q for q in qs if q["i"] not in done]
            print(f"{arm}/{run}: {len(qs) - len(left)}/{len(qs)} already done", flush=True)
            if not left:
                continue
            if llm is None:
                llm = VLLMModel(str(model_folder(MODEL)), dtype, 1, LIMITS["core"])
            code = answer_questions(llm, f"{arm}/{run}", file, left, 0)
            if code:
                return code
    return 0
