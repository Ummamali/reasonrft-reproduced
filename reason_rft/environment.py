"""Install the authors' exact package versions in a separate Python 3.10 environment."""
import os
import subprocess
import sys
import urllib.request

from .config import AUTHOR_FILES, AUTHOR_REPO, AUTHOR_SHA, AUTHORS, OUT, VENV_PY, WORK

# Anything not pinned here is pinned by the authors' requirements_rl.txt, used as a constraint file.
PACKAGES = [
    "vllm==0.7.3", "torch==2.5.1", "torchvision==0.20.1", "transformers==4.50.0",
    "math-verify==0.3.3", "latex2sympy2_extended==0.9.3", "antlr4-python3-runtime==4.13.2",
    "accelerate", "pandas", "pyarrow", "pillow", "huggingface-hub", "tqdm", "setuptools<81",
    "scipy",  # detect/: OWLv2 image processor, Hungarian matching
]


def clean_env(**extra):
    """Environment variables for child processes, without notebook settings that cause conflicts."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH" and not k.startswith("UV_")}
    env.update(
        PYTHONHASHSEED="0",  # the authors' spatial scoring loops over a set, so fix its order
        VLLM_WORKER_MULTIPROC_METHOD="spawn", TOKENIZERS_PARALLELISM="false",
        VLLM_NO_USAGE_STATS="1", DO_NOT_TRACK="1", HF_HUB_DISABLE_TELEMETRY="1",  # no usage reporting
        HF_HOME=str(WORK / "hf"), RRFT_WORK=str(WORK), RRFT_OUT=str(OUT),
        PYTHONUNBUFFERED="1", PYTHONUTF8="1",
    )
    env.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "120")  # the default 10 s timed out on Kaggle (2026-12-06)
    env.setdefault("HF_HUB_ETAG_TIMEOUT", "60")
    env.update({k: str(v) for k, v in extra.items()})
    return env


def fetch_author_files():
    """Download the authors' prompts, scoring functions and package list."""
    AUTHORS.mkdir(parents=True, exist_ok=True)
    for name, path in AUTHOR_FILES.items():
        if not (AUTHORS / name).exists():
            url = f"https://raw.githubusercontent.com/{AUTHOR_REPO}/{AUTHOR_SHA}/{path}"
            (AUTHORS / name).write_bytes(urllib.request.urlopen(url, timeout=60).read())


def setup():
    fetch_author_files()
    ready = WORK / "venv" / ".ready"
    if ready.exists():
        print("Environment already installed.")
        return
    env = clean_env()
    uv = [sys.executable, "-m", "uv"]
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-U", "uv"], env=env)
    subprocess.check_call(uv + ["venv", "-q", "--clear", "--python", "3.10", str(WORK / "venv")], env=env)
    subprocess.check_call(uv + ["pip", "install", "-q", "--only-binary", ":all:", "--python", str(VENV_PY),
                                "-c", str(AUTHORS / "requirements_rl.txt")] + PACKAGES, env=env)
    # The authors' pyarrow 19.0.0 cannot read the MMMU files. The bug is fixed in 19.0.1.
    subprocess.check_call(uv + ["pip", "install", "-q", "--only-binary", ":all:", "--python", str(VENV_PY),
                                "--no-deps", "pyarrow==19.0.1"], env=env)
    ready.touch()
    print("Environment installed.")
