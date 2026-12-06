"""Entry point, called by the notebook: python -m learned.run STEP

  prepare   test data, the training questions and their images (read out of the dataset's zip)
  detect    detector boxes on the training images (one worker per GPU)
  worker    one detection worker (started by detect)
  train     labels from the training questions, then the classifier
  report    check Reason-RFT's attribute steps on the pilot and score against Colour-matched objects
"""
import argparse
import json
import os
import subprocess
import sys

from .settings import RESULTS


def detector_choice():
    from detect.settings import RESULTS as DETECT_RESULTS
    r = json.loads((DETECT_RESULTS / "report_pilot_detectors.json").read_text(encoding="utf-8"))
    return r["main detector"], r["detectors"][r["main detector"]]["threshold"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "detect", "worker", "train", "report"])
    p.add_argument("--split", default="pilot", choices=["pilot"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    from .data import detect, fetch, read_train_detections, train_questions
    if o.step == "prepare":
        from reason_rft.download import prepare
        prepare(["core"])
        fetch(train_questions())
    elif o.step == "detect":
        import torch
        parts = max(torch.cuda.device_count(), 1)
        workers = []
        for part in range(parts):
            env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(part))
            workers.append(subprocess.Popen([sys.executable, "-m", "learned.run", "worker", "--part", str(part),
                                             "--parts", str(parts)], env=env))
        codes = [w.wait() for w in workers]
        if any(codes):
            sys.exit(f"A detection worker failed: {codes}")
        print("Training detections:", len(read_train_detections()), flush=True)
    elif o.step == "worker":
        detect(train_questions(), o.part, o.parts, detector_choice()[0])
    elif o.step == "train":
        from .data import local
        from .model import train, training_crops
        _, threshold = detector_choice()
        xs, fs, ys, valid = training_crops(train_questions(), read_train_detections(), threshold, local)
        train(xs, fs, ys, valid)
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
