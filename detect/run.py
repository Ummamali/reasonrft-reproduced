"""Entry point, called by the notebook: python -m detect.run STEP --split SPLIT

  prepare  download the test data      detect  run the detector      report  find the moves, score
"""
import argparse

from reason_rft.download import prepare

from .settings import RESULTS


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "detect", "report"])
    p.add_argument("--split", default="pilot", choices=["smoke", "pilot", "test"])
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if o.step == "prepare":
        prepare(["core"])
    elif o.step == "detect":
        from .detect import detect
        detect(o.split)
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
