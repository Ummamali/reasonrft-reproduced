"""Entry point, called by the notebook: python -m colour.run STEP --split SPLIT

  prepare   test data (no model needed)
  report    score the variants against the single answer and Stronger detector
"""
import argparse

from .settings import RESULTS


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "report"])
    p.add_argument("--split", default="pilot", choices=["pilot", "test"])
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if o.step == "prepare":
        from reason_rft.download import prepare
        prepare(["core"])
        print("Test data ready.", flush=True)
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
