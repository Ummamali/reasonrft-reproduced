"""Turn the Spatial Transformation questions into box queries: one object, one image.

For every question and every listed object:
  init         the starting image, with the object's listed attributes
  final orig   the final image, with the listed attributes
  final pred   the final image, after the attribute steps of the saved answer (the version the method uses)
  final gold   the final image, after the correct attribute steps (diagnostic only)
A query is the pair (image content, description). The starting image is the same file content in all three test
sets, so its queries are shared. A description that fits two objects of the scene is not used.
"""
import hashlib
import re
from functools import lru_cache

from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions, core_rows

from .settings import BOX_PROMPT, RUNS, START_ONLY, in_split, saved_answer_file

ATTRIBUTES = {
    "shape": ["cube", "sphere", "cylinder"],
    "size": ["small", "medium", "large"],
    "color": ["yellow", "gray", "cyan", "blue", "brown", "green", "red", "purple"],
    "material": ["glass", "metal", "rubber"],
}
CHANGES = {"change_shape": "shape", "change_size": "size", "change_color": "color", "change_material": "material"}
STEP = re.compile(r"(\w+)\((\w+),\s*'?(\w+)'?\)")  # the authors' extract_items pattern
VERSIONS = ["orig", "pred", "gold"]


def listed_objects(problem):
    """{object id: {shape, size, color, material}} from lines such as (0, cube, large, yellow, glass)."""
    found = re.findall(r"^\((\d+),\s*(\w+),\s*(\w+),\s*(\w+),\s*(\w+)\)", problem, re.M)
    return {k: {"shape": s, "size": z, "color": c, "material": m} for k, s, z, c, m in found}


def answer_part(text):
    m = re.search(r"<answer>(.*?)</answer>", text, re.S)
    return m.group(1) if m else text


def steps(text):
    """[(function, object id, value)] without repeats, in order of appearance."""
    out = []
    for item in STEP.findall(answer_part(text)):
        if item not in out:
            out.append(item)
    return out


def apply_steps(objects, items):
    """The objects after the attribute steps. Moves and unknown values are ignored."""
    out = {k: dict(v) for k, v in objects.items()}
    for function, k, value in items:
        attribute = CHANGES.get(function)
        if attribute and k in out and value in ATTRIBUTES[attribute]:
            out[k][attribute] = value
    return out


def describe(o):
    return f"the {o['size']} {o['color']} {o['material']} {o['shape']}"


def unique_descriptions(objects):
    """{object id: description}, without descriptions shared by two objects."""
    texts = {k: describe(o) for k, o in objects.items()}
    shared = {t for t in texts.values() if list(texts.values()).count(t) > 1}
    return {k: t for k, t in texts.items() if t not in shared}


@lru_cache(maxsize=None)
def file_hash(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def build():
    """(queries, uses).

    queries  list of model questions, numbered by 'i' over all 1000 questions of every test set, so the numbers never
             change. Each also has 'questions': the question numbers that use it.
    uses     {(run, question number): {"init": {k: query i}, "orig"|"pred"|"gold": {k: query i}}}
    """
    queries, index, uses = [], {}, {}

    def query(path, text, question):
        key = (file_hash(path), text)
        if key not in index:
            index[key] = len(queries)
            queries.append({"i": len(queries), "id": f"{key[0]}|{text}", "images": [path], "questions": set(),
                            "content": [{"type": "image"},
                                        {"type": "text", "text": BOX_PROMPT.format(object=text)}]})
        queries[index[key]]["questions"].add(question)
        return index[key]

    for run, benchmark in RUNS.items():
        saved = read_predictions(saved_answer_file(run))
        rows = core_rows(benchmark)
        for q in core_questions(benchmark, "RFT"):
            i = q["i"]
            start, final = q["images"]
            objects = listed_objects(rows[i]["problem"])
            after = {"orig": objects, "pred": apply_steps(objects, steps(saved[i]["pred"])),
                     "gold": apply_steps(objects, steps(q["answer"]))}
            use = {"init": {k: query(start, t, i) for k, t in unique_descriptions(objects).items()}}
            for version in VERSIONS:
                use[version] = {k: query(final, t, i) for k, t in unique_descriptions(after[version]).items()}
            uses[(run, i)] = use
    return queries, uses


def split_queries(split):
    """The split's queries (only those of the starting images if START_ONLY; numbers 'i' stay the same)."""
    queries, _ = build()
    return [q for q in queries if any(in_split(i, split) for i in q["questions"])
            and (not START_ONLY or "-init" in str(q["images"][0]).replace("\\", "/").split("/")[-1])]
