"""Entry point, called by the notebook: python -m mix.run STEP --split SPLIT

  prepare   download the test data, the authors' scoring code and InternVL3.5-2B   (reproduction venv)
  generate  InternVL's 8 replies, one worker per GPU                                (reproduction venv)
  worker    used by generate                                                        (second venv, generate.setup)
  report    votes, scores and comparisons                                           (reproduction venv)
"""
import argparse
import sys

from .settings import RESULTS


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "generate", "worker", "report"])
    p.add_argument("--split", default="smoke", choices=["smoke", "pilot"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if o.step == "prepare":
        from reason_rft.config import OUT
        from reason_rft.download import prepare
        from .generate import download_other
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        print("Model:", *download_other())
    elif o.step == "generate":
        from .generate import generate
        generate(o.split)
    elif o.step == "worker":
        from .generate import worker
        sys.exit(worker(o.split, o.part, o.parts))
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
