"""Find the GPUs and decide how to use them."""
import subprocess
import sys


def find_gpus():
    try:
        text = subprocess.check_output(["nvidia-smi", "--query-gpu=index,name,memory.total,compute_cap",
                                        "--format=csv,noheader,nounits"], text=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    rows = [[cell.strip() for cell in line.split(",")] for line in text.strip().splitlines()]
    return [{"id": r[0], "name": r[1], "gb": float(r[2]) / 1024, "cap": float(r[3])} for r in rows]


def check_gpus(backend):
    gpus = find_gpus()
    if not gpus:
        sys.exit("No GPU found. On Kaggle choose Settings > Accelerator > GPU T4 x2.")
    print("GPUs:", ", ".join(f"{g['name']} {g['gb']:.0f} GB" for g in gpus), flush=True)
    if backend == "vllm" and gpus[0]["cap"] < 7:
        sys.exit(f"vLLM does not support {gpus[0]['name']}. On Kaggle choose GPU T4 x2.")
    return gpus


def pick_dtype(choice, gpus):
    """T4 GPUs cannot use bfloat16 in vLLM, so they get float16."""
    if choice != "auto":
        return choice
    return "bfloat16" if gpus[0]["cap"] >= 8 else "float16"


def gpus_needed(size, gpus):
    """GPUs for one model: 2B fits on one T4, 7B needs two. 0 means it does not fit."""
    if size == "2B" or gpus[0]["gb"] >= 22:
        return 1
    return 2 if len(gpus) >= 2 else 0
