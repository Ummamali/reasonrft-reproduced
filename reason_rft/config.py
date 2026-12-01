"""All settings: folders, benchmarks, models, and the list of jobs to run. Read this file first."""
import os
from pathlib import Path

# ---------------------------------------------------------------- folders
WORK = Path(os.environ.get("RRFT_WORK", "/tmp/reason_rft"))  # temporary: models, data, environment
_base = next((p for p in ("/kaggle/working", "/content") if os.path.isdir(p)), ".")
OUT = Path(os.environ.get("RRFT_OUT", f"{_base}/reason_rft_out")).resolve()  # kept: predictions and results
DATA = WORK / "data"
AUTHORS = WORK / "authors"  # files from the authors' repository
PREDS = OUT / "preds"
LOGS = OUT / "logs"
META = OUT / "meta"
SMOKE = WORK / "smoke"
VENV_PY = WORK / "venv" / "bin" / "python"
ROOT = Path(__file__).resolve().parent.parent  # the cloned repository

# ---------------------------------------------------------------- authors' code (fixed version)
AUTHOR_REPO = "tanhuajie/Reason-RFT"
AUTHOR_SHA = "d0a8070ee441774b94618349018c7d8dafb007c9"
AUTHOR_FILES = {  # our name: path in their repository
    "prompts.py": "eval/eval_by_vllm_for_open_source.py",
    "scoring.py": "eval/cal_score_benchmarks_for_open_source.py",
    "requirements_rl.txt": "requirements_rl.txt",
}

# ---------------------------------------------------------------- the paper's three tasks
TASKS = {"VC": "Visual-Counting", "SP": "Structure-Perception", "ST": "Spatial-Transformation"}

CORE_DATASET = "tanhuajie2001/Reason-RFT-CoT-Dataset"

# Everything that differs between the benchmarks. The prompt and scorer names are the authors' own.
#   zero_shot_prompt  for the base model, which answers directly
#   prompt            for the trained models, which think first
#   choice_prompt     replaces prompt when the correct answer is A, B, C or D
CORE = {
    "VC-ID": {"task": "VC", "file": "Visual-Counting-id-test-1k.json",
              "zero_shot_prompt": "ZERO_SHOT_CLEVR_MATH_QUESTION_PROMPT",
              "prompt": "COT_CLEVR_MATH_QUESTION_PROMPT",
              "scorer": "get_score_clevr"},
    "VC-DS": {"task": "VC", "file": "Visual-Counting-ood-test-1k.json",
              "zero_shot_prompt": "ZERO_SHOT_CLEVR_MATH_QUESTION_PROMPT",
              "prompt": "COT_CLEVR_MATH_QUESTION_PROMPT",
              "scorer": "get_score_clevr"},
    "SP-ID": {"task": "SP", "file": "Structure-Perception-id-test-820.json",
              "zero_shot_prompt": "ZERO_SHOT_GEOMATH_QUESTION_PROMPT",
              "prompt": "COT_GEOMATH_NON_CHOICE_QUESTION_PROMPT",
              "choice_prompt": "COT_GEOMATH_CHOICE_QUESTION_PROMPT",
              "scorer": "get_score_geomath"},
    "SP-DS": {"task": "SP", "file": "Structure-Perception-ood-test-800.json",
              "zero_shot_prompt": "ZERO_SHOT_GEOMATH_QUESTION_PROMPT",
              "prompt": "COT_GEOMETRY_QUESTION_PROMPT",
              "scorer": "get_score_geometry3k"},
    "ST-ID": {"task": "ST", "file": "Spatial-Transformation-id-test-1k.json",
              "zero_shot_prompt": "ZERO_SHOT_TRANCE_QUESTION_PROMPT",
              "prompt": "COT_TRANCE_QUESTION_PROMPT",
              "scorer": "get_score_trance"},  # gives partial credit
    "ST-DSL": {"task": "ST", "file": "Spatial-Transformation-ood-left-test-1k.json",
               "zero_shot_prompt": "ZERO_SHOT_TRANCE_QUESTION_PROMPT",
               "prompt": "COT_TRANCE_QUESTION_PROMPT",
               "scorer": "get_score_trance"},
    "ST-DSR": {"task": "ST", "file": "Spatial-Transformation-ood-right-test-1k.json",
               "zero_shot_prompt": "ZERO_SHOT_TRANCE_QUESTION_PROMPT",
               "prompt": "COT_TRANCE_QUESTION_PROMPT",
               "scorer": "get_score_trance"},
}

# ---------------------------------------------------------------- optional general benchmarks (Table 7)
GENERAL = {
    "MMMU": {"dataset": "MMMU/MMMU", "version": "876ce5cb130f7f7e290ce4d9984357737d4db5cf", "questions": 900},
    "RealWorldQA": {"dataset": "xai-org/RealworldQA", "version": "17e7f75e092e47169732462ea3cdfebe911105dd", "questions": 765},
    "MathVision": {"dataset": "MathLLMs/MathVision", "version": "2837ddb3f13abaf6b3997c12d80753e5470bd46a", "questions": 3040},
    "AI2D": {"dataset": "lmms-lab-encoder/ai2d", "version": "c83a9b9692933aff8349157c88a413df9d02c4e5", "questions": 3088},
}

# ---------------------------------------------------------------- generation
MAX_NEW_TOKENS, TEMPERATURE, TOP_P, TOP_K = 768, 0.1, 0.9, 50  # same as the authors' script
LIMITS = {  # most images per question, largest image in pixels, longest input + output in tokens
    "core": {"images": 2, "pixels": 480000, "ctx": 8192},
    "general": {"images": 8, "pixels": 1003520, "ctx": 12288},
}


# ---------------------------------------------------------------- jobs
def model_name(size, method, task):
    """Hugging Face name. The base model (ZS) is not specific to a task."""
    if method == "ZS":
        return f"Qwen/Qwen2-VL-{size}-Instruct"
    if method == "ZERO":
        return f"tanhuajie2001/Reason-RFT-Zero-{TASKS[task]}-Qwen2-VL-{size}"
    return f"tanhuajie2001/Reason-RFT-{TASKS[task]}-Qwen2-VL-{size}"


def core_runs(size, method, task):
    """{run ID: benchmark}. Run IDs match the tracker, e.g. VC-2B-RFT-ID is model VC-2B-RFT on benchmark VC-ID."""
    runs = {}
    for benchmark, info in CORE.items():
        if task is None or task == info["task"]:
            test_set = benchmark.split("-")[1]
            runs[f"{info['task']}-{size}-{method}-{test_set}"] = benchmark
    return runs


def general_runs(size, method, task):
    """{run ID: benchmark}. The ending @VC, @SP or @ST says which trained model was used."""
    ending = f"@{task}" if task else ""
    return {f"GEN-{size}-{method}-{benchmark}{ending}": benchmark for benchmark in GENERAL}


def make_job(stage, size, method, task):
    """One job = one model, loaded once and run on all of its benchmarks."""
    job_id = f"{stage}-{size}-{method}"
    if task:
        job_id += f"-{task}"
    make_runs = core_runs if stage == "core" else general_runs
    return {"id": job_id, "stage": stage, "size": size, "method": method,
            "model": model_name(size, method, task), "runs": make_runs(size, method, task)}


def make_all_jobs():
    """Every job, in the order they run."""
    jobs = []
    for stage in ("core", "general"):
        for size in ("2B", "7B"):
            jobs.append(make_job(stage, size, "ZS", None))  # the base model runs every task
            for method in ("ZERO", "RFT"):  # a trained model only runs the task it was trained on
                for task in TASKS:
                    jobs.append(make_job(stage, size, method, task))
    return {job["id"]: job for job in jobs}


JOBS = make_all_jobs()


def select_jobs(stages, sizes):
    return [job for job in JOBS.values() if job["stage"] in stages and job["size"] in sizes]
