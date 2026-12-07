"""Entry point, called by the notebook: python -m assist.run STEP --split SPLIT

  prepare    download data and both models     generate   Reason-RFT answers (starts workers)
  score      PRM scores (starts workers)        report     scores and comparisons
  worker / prmworker                            used by generate / score
"""
import argparse
import sys

from reason_rft.config import OUT
from reason_rft.download import download_model, prepare

from .settings import PRM_DTYPE, RESULTS, RUN


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "generate", "score", "report", "worker", "prmworker"])
    p.add_argument("--split", default="smoke", choices=["smoke", "pilot", "test", "all"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--gpus", type=int, default=1)
    p.add_argument("--dtype", default="float16")
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)

    if o.step == "prepare":
        from improvement.settings import find_run
        from .prm import download_prm
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        job, _ = find_run(RUN)
        print("Model:", *download_model(job["model"]))
        print("PRM:", *download_prm())
    elif o.step == "generate":
        from .generate import generate
        generate(o.split)
    elif o.step == "worker":
        from .generate import worker
        sys.exit(worker(o.split, o.part, o.parts, o.gpus, o.dtype))
    elif o.step == "score":
        from reason_rft.gpu import check_gpus
        from .generate import start_workers
        gpus = check_gpus("torch")
        start_workers("prmworker", o.split, len(gpus) if PRM_DTYPE == "float32" else 1)
    elif o.step == "prmworker":
        from .prm import worker
        sys.exit(worker(o.split, o.part, o.parts))
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
