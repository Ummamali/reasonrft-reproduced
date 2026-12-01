"""Questions and scoring for the optional general benchmarks (Table 7).

The paper does not give its prompts or scoring for these, so everything in this file is our own choice.
"""
import ast
import re

from .config import DATA

THINK = "Output the thinking process in <think> </think> and final answer in <answer> </answer> tags."
MAX_IMAGES = 8


def general_rows(bench, light=False):
    """Rows of one benchmark. light=True leaves out the images, which scoring does not need."""
    import pyarrow.parquet as pq
    files = sorted((DATA / "general" / bench).rglob("validation-*.parquet" if bench == "MMMU" else "test-*.parquet"))
    out = []
    for file in files:
        columns = [c for c in pq.read_schema(file).names if "image" not in c] if light else None
        out += pq.read_table(file, columns=columns).to_pylist()
    return out


def read_row(bench, row, method):
    """Returns question text, options, images, answer and kind (choice, open, math or exact)."""
    text, answer, options = row["question"], row["answer"], []
    if bench == "MMMU":
        images = [row.get(f"image_{k}") for k in range(1, 8)]
        options = ast.literal_eval(row["options"])
        kind = "choice" if row["question_type"] == "multiple-choice" else "open"
    elif bench == "AI2D":
        images, options, kind = [row.get("image")], list(row["options"]), "choice"
        answer = "ABCDEFGH"[int(answer)]
    elif bench == "MathVision":
        images, options = [row.get("decoded_image")], list(row["options"] or [])
        kind = "choice" if options else "math"
        text = re.sub(r"<image\d+>", "", text).strip()
    else:  # RealWorldQA
        images, kind = [row.get("image")], "exact"
        if method != "ZS":  # this line would contradict the request to think first
            text = re.sub(r"\n?Please answer directly.*$", "", text, flags=re.S)
    return text, options, images, answer, kind


def add_instructions(text, options, kind, method):
    letters = "ABCDEFGHIJ"[:len(options)]
    if options and list(options) != list(letters):
        text += "\n" + "\n".join(f"({c}) {o}" for c, o in zip(letters, options))
    if method == "ZS":
        return text + {"choice": "\nAnswer with the option's letter from the given choices directly.",
                       "open": "\nAnswer the question using a single word or phrase.",
                       "math": "\nAnswer the question using a single number or expression.",
                       "exact": ""}[kind]
    if kind == "choice":
        text += "\nPlease select the correct answer by writing the letter that precedes your choice."
    return text + "\n" + THINK


def build_content(bench, text, images):
    """Chat message and the images it uses. MMMU places images inside the text."""
    if bench != "MMMU":
        used = [image["bytes"] for image in images if image]
        return [{"type": "image"}] * len(used) + [{"type": "text", "text": text}], used
    content, used = [], []
    for piece in re.split(r"(<image \d>)", text):
        marker = re.fullmatch(r"<image (\d)>", piece)
        if marker and images[int(marker.group(1)) - 1] and len(used) < MAX_IMAGES:
            content.append({"type": "image"})
            used.append(images[int(marker.group(1)) - 1]["bytes"])
        elif piece.strip():
            content.append({"type": "text", "text": piece})
    return content, used


def general_questions(bench, method, light=False):
    out = []
    for i, row in enumerate(general_rows(bench, light)):
        text, options, images, answer, kind = read_row(bench, row, method)
        content, used = build_content(bench, add_instructions(text, options, kind, method), images)
        out.append({"i": i, "id": str(row.get("id", i)), "images": used, "answer": answer, "group": kind,
                    "content": content, "options": options})
    return out


# ---------------------------------------------------------------- scoring


def final_answer(text):
    found = re.search(r"<answer>(.*?)</answer>", text, re.S)
    return (found.group(1) if found else text).strip()


def pick_letter(text, options):
    """The option letter chosen in a reply, or None."""
    letters = "ABCDEFGHIJ"[:max(len(options), 4)]
    reply = final_answer(text)
    patterns = [(rf"^\W*([{letters}])\s*(?:$|[.):,\n])", 0),              # "B", "(B) ...", "B. ..."
                (rf"answer(?: is|:)?\s*\(?([{letters}])\b", re.I),        # "the answer is B"
                (rf"\(([{letters}])\)", 0)]                               # "... (B) ..."
    for pattern, flags in patterns:
        found = re.search(pattern, reply, flags)
        if found:
            return found.group(1).upper()
    same_text = [c for c, o in zip(letters, options)
                 if str(o).strip() and str(o).strip().lower() == reply.lower().rstrip(".")]
    if len(same_text) == 1:
        return same_text[0]
    found = re.match(rf"([{letters}])\s", reply)
    return found.group(1) if found else None


def normalize(x):
    return re.sub(r"[\s,$]+", " ", str(x).lower()).strip(" .")


def score_general(question, text):
    """1.0 if correct, otherwise 0.0."""
    kind, answer = question["group"], question["answer"]
    if kind == "choice":
        return float(pick_letter(text, question["options"]) == answer)
    if kind == "exact" and answer in list("ABCDEF"):
        return float(pick_letter(text, [""] * 6) == answer)
    reply = final_answer(text)
    accepted = ast.literal_eval(answer) if answer.startswith("[") else [answer]
    if any(normalize(reply) == normalize(x) for x in accepted):
        return 1.0
    if kind == "exact":
        return 0.0
    try:
        from math_verify import parse, verify
        return float(any(verify(parse(reply), parse(str(x))) for x in accepted))
    except Exception:
        return 0.0
