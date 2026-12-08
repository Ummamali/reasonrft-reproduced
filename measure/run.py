"""Entry point, called by the notebook: python -m measure.run STEP --split SPLIT

  prepare   download the test data, the authors' scoring code and the diagram reader
  read      the reader reads every diagram of the split (both GPUs)
  report    measure, vote, score and compare (no model)
"""
import argparse

from reason_rft.config import OUT

from .settings import RESULTS


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "read", "report"])
    p.add_argument("--split", default="smoke", choices=["smoke", "pilot"])
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if o.step == "prepare":
        from reason_rft.download import prepare
        from .read import download_reader
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        print("Reader:", *download_reader())
    elif o.step == "read":
        from reason_rft.gpu import check_gpus
        check_gpus("vllm")
        from .read import read
        read(o.split)
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
