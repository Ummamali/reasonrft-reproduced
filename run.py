"""Entry point. The notebook calls this file with one of these steps:

  setup    install packages                 smoke    quick check on a few questions
  prepare  download the test data           all      run every selected model
  score    recompute the results            job      run one model (started by smoke and all)
"""
import argparse
import os
import subprocess
import sys

from rrft.config import JOBS, OUT
from rrft.download import prepare
from rrft.environment import clean_env, setup
from rrft.results import write_results
from rrft.run_all import run_all
from rrft.run_job import run_job
from rrft.smoke import smoke


def read_options():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=["setup", "prepare", "smoke", "all", "job", "score"])
    p.add_argument("--stages", nargs="+", default=["core"], choices=["core", "general"])
    p.add_argument("--sizes", nargs="+", default=["2B", "7B"], choices=["2B", "7B"])
    p.add_argument("--hours", type=float, default=10.5)
    p.add_argument("--backend", default="vllm", choices=["vllm", "hf"])
    p.add_argument("--dtype", default="auto", choices=["auto", "float16", "bfloat16", "float32"])
    # Only for the job step:
    p.add_argument("job_id", nargs="?")
    p.add_argument("--gpus", type=int, default=1)
    p.add_argument("--limit", type=int, default=0, help="only the first questions, 0 means all")
    p.add_argument("--deadline", type=float, default=0, help="stop after this time, 0 means never")
    return p.parse_args()


def main():
    o = read_options()

    # Python reads PYTHONHASHSEED only when it starts, so restart once with the settings in clean_env.
    if o.step != "setup" and os.environ.get("PYTHONHASHSEED") != "0":
        command = [sys.executable, os.path.abspath(__file__)] + sys.argv[1:]
        sys.exit(subprocess.call(command, env=clean_env()))

    OUT.mkdir(parents=True, exist_ok=True)
    if o.step == "setup":
        setup()
    elif o.step == "prepare":
        prepare(o.stages)
    elif o.step == "smoke":
        smoke(o.sizes, o.backend, o.dtype)
    elif o.step == "all":
        run_all(o.stages, o.sizes, o.hours, o.backend, o.dtype)
    elif o.step == "job":
        sys.exit(run_job(JOBS[o.job_id], o.backend, o.dtype, o.gpus, o.limit, o.deadline))
    else:
        write_results()


if __name__ == "__main__":
    main()
