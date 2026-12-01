"""Turn test rows into questions for the model, using the authors' prompts.

A question is a dictionary:
  i        position in the test file          id       the dataset's own ID
  images   image files                        content  chat message: images, then text
  answer   correct answer                     group    question type (for the appendix tables)
"""
import ast
import json
import re

from .config import AUTHORS, CORE, DATA, GENERAL
from .general import general_questions


def load_questions(job, benchmark, light=False):
    """Questions for any benchmark. light=True skips image data, which scoring does not need."""
    if job["stage"] == "core":
        return core_questions(benchmark, job["method"])
    return general_questions(benchmark, job["method"], light)


def count_questions(job, benchmark):
    if job["stage"] == "core":
        return len(core_rows(benchmark))
    return GENERAL[benchmark]["questions"]


def core_questions(benchmark, method):
    prompts = author_prompts()
    questions = []
    for i, row in enumerate(core_rows(benchmark)):
        prompt = prompts[prompt_name(benchmark, method, row["answer"])]
        images = [DATA / "test_images" / name for name in image_names(row)]
        text = prompt.format(Question=row["problem"])
        questions.append({
            "i": i,
            "id": row["id"],
            "images": images,
            "answer": row["answer"],
            "group": question_type(benchmark, row),
            "content": [{"type": "image"}] * len(images) + [{"type": "text", "text": text}],
        })
    return questions


def core_rows(benchmark):
    return json.loads((DATA / "test_jsons" / CORE[benchmark]["file"]).read_text(encoding="utf-8"))


def image_names(row):
    return row["image"] if isinstance(row["image"], list) else [row["image"]]


def is_choice(answer):
    return answer in ["A", "B", "C", "D"]


def prompt_name(benchmark, method, answer):
    info = CORE[benchmark]
    if method == "ZS":
        return info["zero_shot_prompt"]
    if "choice_prompt" in info and is_choice(answer):
        return info["choice_prompt"]
    return info["prompt"]


def author_prompts():
    """All prompts in the authors' script, as {name: text}. The script is read, not run."""
    tree = ast.parse((AUTHORS / "prompts.py").read_text(encoding="utf-8"))
    prompts = {}
    for node in tree.body:
        # Keep lines of the form NAME = "text".
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            prompts[node.targets[0].id] = node.value.value
    return prompts


def question_type(benchmark, row):
    task = CORE[benchmark]["task"]
    if task == "SP":
        return "choice" if is_choice(row["answer"]) else "non-choice"
    if task == "ST":
        return f"Level {row['answer'].count('(')}"  # number of steps in the answer
    # VC: the type is the last part of the dataset's ID.
    if benchmark == "VC-ID":
        kind = row["id"].split("-", 4)[-1]
    else:
        kind = re.sub(r"^super_clevr_scene_\d+-", "", row["id"])
    short_names = {"subtraction-multihop": "sub-multi", "Subtraction_multihop": "sub-multi",
                   "Addition_Subtraction": "add-sub"}
    return short_names.get(kind, kind)
