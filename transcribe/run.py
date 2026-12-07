"""Entry point, called by the notebook: python -m transcribe.run STEP --split SPLIT

  prepare   download data and model       generate  ask the model (starts workers)
  report    votes, scores, comparison     worker    used by generate
"""
import argparse
import sys

from reason_rft.config import OUT
from reason_rft.download import download_model, prepare

from .settings import RESULTS, RUN, TRANSCRIBER


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "generate", "report", "worker"])
    p.add_argument("--split", default="smoke", choices=["smoke", "pilot"])  # the test split is not run without asking
    p.add_argument("--stage", default="answer", choices=["transcribe", "answer"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--gpus", type=int, default=1)
    p.add_argument("--dtype", default="float16")
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)

    if o.step == "prepare":
        from improvement.settings import find_run
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        job, _ = find_run(RUN)
        print("Model:", *download_model(job["model"]))
        print("Transcriber:", *download_model(TRANSCRIBER))
    elif o.step == "generate":
        from .generate import generate
        generate(o.split)
    elif o.step == "worker":
        from .generate import worker
        sys.exit(worker(o.split, o.stage, o.part, o.parts, o.gpus, o.dtype))
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
