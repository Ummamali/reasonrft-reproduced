"""Entry point, called by the notebook: python -m verifier.run STEP

  prepare   download data and model             ceiling   how much room is there above the vote
  extract   hidden states of every reply (GPU)  train     train the MLP, choose answers, compare
  worker    used by extract                     combine   one scorer on all three signals (no GPU)
"""
import argparse
import sys

from improvement.settings import find_run
from reason_rft.config import OUT
from reason_rft.download import download_model, prepare

from .settings import RESULTS, RUN


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "ceiling", "extract", "train", "combine", "worker"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--dtype", default="float16")
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)

    if o.step == "prepare":
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        job, _ = find_run(RUN)
        print("Model:", *download_model(job["model"]))
    elif o.step == "ceiling":
        from .data import ceiling
        ceiling()
    elif o.step == "extract":
        from .features import extract
        extract()
    elif o.step == "worker":
        from .features import worker
        sys.exit(worker(o.part, o.parts, o.dtype))
    elif o.step == "combine":
        from .combine import combine_and_report
        combine_and_report()
    else:
        from .train import train_and_report
        train_and_report()


if __name__ == "__main__":
    main()
