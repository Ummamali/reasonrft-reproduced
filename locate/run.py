"""Entry point, called by the notebook: python -m locate.run STEP --split SPLIT

  prepare   download data and both box models      generate  ask for the boxes (starts workers)
  report    find the moves, score                  worker    used by generate
"""
import argparse
import sys

from reason_rft.config import OUT
from reason_rft.download import download_model, prepare

from .settings import BOX_MODELS, RESULTS


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "generate", "report", "worker"])
    p.add_argument("--split", default="smoke", choices=["smoke", "pilot", "test"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--dtype", default="float16")
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)

    if o.step == "prepare":
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        for name in BOX_MODELS.values():
            print("Model:", *download_model(name))
    elif o.step == "generate":
        from .generate import generate
        generate(o.split)
    elif o.step == "worker":
        from .generate import worker
        sys.exit(worker(o.split, o.part, o.parts, o.dtype))
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
