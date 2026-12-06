"""Entry point, called by the notebook: python -m mark.run STEP --split SPLIT

  prepare   test data and the ST-2B-RFT model (download retried)
  detect    the detector's boxes on the split (skipped if detect/ already made them)
  draw      where the numbers go; images of both arms
  generate  answers of both arms (starts one worker per GPU)
  report    scores against the saved single answer
"""
import argparse
import sys
import time

from .settings import ARMS, RESULTS


def prepare():
    from reason_rft.download import download_model, prepare as prepare_data
    from .generate import MODEL
    prepare_data(["core"])
    for attempt in range(10):
        try:
            print("Model:", *download_model(MODEL), flush=True)
            return
        except Exception as error:  # the Hugging Face CDN gave timeouts and 502 errors on 2026-12-06
            print(f"Model download failed ({type(error).__name__}), retrying in 60 s", flush=True)
            time.sleep(60)
    sys.exit("Model download failed 10 times.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "detect", "draw", "generate", "worker", "report"])
    p.add_argument("--split", default="pilot", choices=["smoke", "pilot", "test"])
    p.add_argument("--arms", default=",".join(ARMS))
    p.add_argument("--dtype", default="float16")
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if o.step == "prepare":
        prepare()
    elif o.step == "detect":
        from detect.detect import detect
        from .draw import chosen_detector
        detect(o.split, [chosen_detector()])
    elif o.step == "draw":
        from .draw import make
        make(o.split)
    elif o.step == "generate":
        from .generate import generate
        generate(o.split)
    elif o.step == "worker":
        from .generate import worker
        sys.exit(worker(o.split, o.arms.split(","), o.dtype))
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
