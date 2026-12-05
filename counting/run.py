"""Entry point, called by the notebook: python -m counting.run STEP --run RUN --split SPLIT

  prepare   download data and model       generate  ask the model (starts workers)
  report    program, votes, scores        worker    used by generate
"""
import argparse
import sys

from reason_rft.config import OUT
from reason_rft.download import download_model, prepare

from .settings import RESULTS, RUNS, splits_for


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "generate", "report", "worker"])
    p.add_argument("--run", default="VC-2B-RFT-DS", choices=RUNS)
    p.add_argument("--split", default="smoke", choices=["smoke", "pilot", "test", "all"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--gpus", type=int, default=1)
    p.add_argument("--dtype", default="float16")
    o = p.parse_args()
    if o.split not in splits_for(o.run):
        sys.exit(f"{o.run} uses the splits {splits_for(o.run)}, not {o.split}.")
    RESULTS.mkdir(parents=True, exist_ok=True)

    if o.step == "prepare":
        from improvement.settings import find_run
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        job, _ = find_run(o.run)
        print("Model:", *download_model(job["model"]))
    elif o.step == "generate":
        from .generate import generate
        generate(o.run, o.split)
    elif o.step == "worker":
        from .generate import worker
        sys.exit(worker(o.run, o.split, o.part, o.parts, o.gpus, o.dtype))
    else:
        from .report import report
        report(o.run, o.split)


if __name__ == "__main__":
    main()
