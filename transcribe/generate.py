"""Ask the model: plain answers, transcriptions of the diagram, and answers that use a transcription.

2B: one worker per GPU, each with its own share of the questions (every parts-th question), so a solve pass can use
the transcription the same worker made just before. Each worker writes its own files (<pass>.part<k>.jsonl); they
are read together. Two stages, each in its own processes so GPU memory is freed in between: the base model (settings.TRANSCRIBER)
writes the transcriptions, then Reason-RFT gives the plain and the solve answers. Image size limit and sampling
settings are those of the reproduction.
"""
import re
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

from .settings import (FACTS_PREFIX, MAX_FACTS_CHARS, PASSES, RESULTS, RUN, TRANSCRIBE_PROMPT, TRANSCRIBER,
                       in_split, passes_for)

STAGES = ["transcribe", "answer"]


def folder():
    return RESULTS / RUN


def read_pass(name):
    """Every saved reply of a pass, from all workers' files, by question number."""
    found = {}
    for file in sorted(folder().glob(f"{name}.part*.jsonl")):
        found.update(read_predictions(file))
    return found


def question_text(problem):
    """The question without the hint line and the options, for the transcription prompt."""
    text = problem.split("Question:", 1)[-1]
    return text.split("Choices:", 1)[0].strip()


def facts(record):
    """The list in a transcription: the text inside <diagram> tags, else the whole reply without other tags."""
    text = record["pred"]
    found = re.search(r"<diagram>(.*?)(</diagram>|$)", text, re.S)
    if found:
        text = found.group(1)
    else:
        text = re.sub(r"<answer>.*?(</answer>|$)", "", text, flags=re.S)
        text = re.sub(r"</?(think|answer|diagram)>", "", text)
    text = text.strip()
    return text[:MAX_FACTS_CHARS] if text else "(none)"


def questions_for(name, split, transcriptions=None):
    """The questions of a pass. Solve passes need the transcriptions of their questions."""
    _, benchmark = find_run(RUN)
    base = [q for q in core_questions(benchmark, "RFT") if in_split(q["i"], split)]
    kind = PASSES[name][0]
    if kind == "plain":
        return base
    rows = core_rows(benchmark)
    out = []
    for q in base:
        if kind == "transcribe":
            text = TRANSCRIBE_PROMPT.format(Question=question_text(rows[q["i"]]["problem"]))
        else:
            if q["i"] not in transcriptions:
                continue
            text = FACTS_PREFIX.format(Facts=facts(transcriptions[q["i"]])) + q["content"][-1]["text"]
        out.append({**q, "content": q["content"][:-1] + [{"type": "text", "text": text}]})
    return out


@lru_cache(maxsize=None)
def split_numbers(split):
    _, benchmark = find_run(RUN)
    return [k for k in range(len(core_rows(benchmark))) if in_split(k, split)]


def share(i, split, parts):
    """Which worker asks question i: the same one in every pass, so its transcriptions are ready for its solves."""
    return split_numbers(split).index(i) % parts


def generate(split):
    gpus = check_gpus("vllm")
    dtype = pick_dtype("auto", gpus)
    job, _ = find_run(RUN)
    n = gpus_needed(job["size"], gpus)
    if not n:
        sys.exit("This model does not fit on this machine. On Kaggle choose GPU T4 x2.")
    groups = [[g["id"] for g in gpus[k:k + n]] for k in range(0, len(gpus) - n + 1, n)]

    for stage in STAGES:
        run_stage(split, stage, groups, n, dtype)


def run_stage(split, stage, groups, n, dtype):
    logs = RESULTS / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    print(f"Stage: {stage}", flush=True)
    workers = []
    for part, ids in enumerate(groups):
        command = [sys.executable, "-m", "transcribe.run", "worker", "--split", split, "--stage", stage,
                   "--part", str(part), "--parts", str(len(groups)), "--gpus", str(n), "--dtype", dtype]
        log = logs / f"{split}-{stage}-{part}.log"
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


def worker(split, stage, part, parts, gpus, dtype):
    """Run every pass of one stage, in order, on every parts-th question starting at part. Finished replies are kept."""
    folder().mkdir(parents=True, exist_ok=True)
    job, _ = find_run(RUN)
    model = None
    for name in passes_for(split):
        kind, temperature, seed, source = PASSES[name]
        if (kind == "transcribe") != (stage == "transcribe"):
            continue
        file = folder() / f"{name}.part{part}.jsonl"
        mine = read_predictions(file)
        if mine:
            write_predictions(file, mine)  # removes a cut-off last line
        done = read_pass(name)
        transcriptions = read_pass(source) if source else None
        mine_now = [q for q in questions_for(name, split, transcriptions) if share(q["i"], split, parts) == part]
        left = [q for q in mine_now if q["i"] not in done]
        print(f"{RUN}/{name}: {len(mine_now) - len(left)}/{len(mine_now)} already done", flush=True)
        if not left:
            continue
        if model is None:
            from reason_rft.models import VLLMModel
            path, _ = download_model(TRANSCRIBER if stage == "transcribe" else job["model"])
            model = VLLMModel(path, dtype, gpus, LIMITS["core"])
        from reason_rft.run_job import answer_questions
        from vllm import SamplingParams
        model.sampling = SamplingParams(temperature=temperature, top_p=TOP_P, top_k=TOP_K,
                                        max_tokens=MAX_NEW_TOKENS, seed=seed)
        code = answer_questions(model, f"{RUN}/{name}", file, left, 0)
        if code:
            return code
    return 0
