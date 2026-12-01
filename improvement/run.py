"""Entry point, called by the notebook: python -m improvement.run STEP

  prepare   download data and model, make the views     generate  ask the model (starts workers)
  report    vote, score and compare                     worker    used by generate
"""
import argparse
import sys

from reason_rft.config import OUT
from reason_rft.download import download_model, prepare
from reason_rft.questions import core_questions

from .generate import generate, worker
from .report import report
from .settings import RESULTS, find_run, in_split
from .views import make_views


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "generate", "report", "worker"])
    p.add_argument("--run", required=True, help="for example VC-2B-RFT-DS")
    p.add_argument("--split", default="pilot", choices=["smoke", "pilot", "test"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--gpus", type=int, default=1)
    p.add_argument("--dtype", default="float16")
    o = p.parse_args()
    job, benchmark = find_run(o.run)
    if not benchmark.startswith("VC"):
        sys.exit("These views are only safe for Visual Counting.")
    RESULTS.mkdir(parents=True, exist_ok=True)

    if o.step == "prepare":
        OUT.mkdir(parents=True, exist_ok=True)
        prepare(["core"])
        questions = [q for q in core_questions(benchmark, job["method"]) if in_split(q["i"], o.split)]
        largest = make_views(questions, o.split)
        print(f"Views ready for {len(questions)} questions. Largest original image: {largest} pixels.")
        if largest > 480000:
            print("WARNING: the reproduction shrank images above 480000 pixels, so 'original' is not the same here.")
        if largest * 4 > 1300000:
            print("WARNING: the 2x view is above the pixel limit, so the model will shrink it.")
        print("Model:", *download_model(job["model"]))
    elif o.step == "generate":
        generate(o.run, o.split)
    elif o.step == "worker":
        sys.exit(worker(o.run, o.split, o.part, o.parts, o.gpus, o.dtype))
    else:
        report(o.run, o.split)


if __name__ == "__main__":
    main()
