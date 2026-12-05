"""Read an object list from a reply, and answer a VC-DS question from it with a short program.

Every VC-DS question is made of the same few sentences:
  Add N [large|small] <category>s.            Subtract N [large|small] <category or objects>.
  Subtract all [large|small] <category or objects>.
  How many [large|small] <category or objects> are left?
So the answer depends only on how many objects of each size and category the image holds. No model is needed here.
"""
import re

from .settings import CATEGORIES

PLURAL = {"airplanes": "airplane", "bikes": "bike", "buses": "bus", "cars": "car", "motorcycles": "motorcycle",
          "objects": None}
# Longest words first, so "dirt bike" is a motorcycle and "school bus" is not read as something shorter.
WORDS = sorted(((w, c) for c, ws in CATEGORIES.items() for w in ws), key=lambda x: -len(x[0]))
PATTERNS = [(re.compile(r"\b" + re.escape(w) + r"(?:s|es)?\b", re.I), c) for w, c in WORDS]


def category(text):
    """The category of an object description, or None if it names no vehicle (e.g. 'a small cube')."""
    for pattern, cat in PATTERNS:
        if pattern.search(text):
            return cat
    return None


def size(text):
    """'large' or 'small', whichever is written first; None if neither."""
    found = re.search(r"\b(large|big|small|tiny|little)\b", text, re.I)
    if not found:
        return None
    return "large" if found.group(1).lower() in ("large", "big") else "small"


def thinking(pred):
    found = re.search(r"<think>(.*?)</think>", pred, re.S)
    return found.group(1) if found else pred


def first_list(text):
    """The items of the first numbered list (1., 2., 3., ...). Blank lines inside it are allowed."""
    items, started = [], False
    for line in text.split("\n"):
        found = re.match(r"\s*(?:[-*]\s*)?(\d+)[.)]\s+(.*)", line)
        if found and int(found.group(1)) == len(items) + 1:
            items.append(found.group(2))
            started = True
        elif started and line.strip():
            break
    return items


def read_inventory(pred):
    """{'objects': [(size, category), ...], 'dropped': lines naming no vehicle} or None if there is no list.

    Lines that name no vehicle are dropped: Super-CLEVR scenes hold only vehicles, so 'a small cube' is not there.
    """
    items = first_list(thinking(pred))
    if not items:
        return None
    objects = [(size(x), category(x)) for x in items]
    kept = [o for o in objects if o[1] is not None]
    if not kept:
        return None
    return {"objects": kept, "dropped": len(objects) - len(kept)}


def _matches(obj, sz, cat):
    return (sz is None or obj[0] == sz) and (cat is None or obj[1] == cat)


def execute(problem, objects):
    """The answer to a VC-DS question, given the objects in the image. None if the question cannot be read, or if
    it filters by size and an object has no size."""
    sentences = [s.strip() for s in problem.strip().split(".") if s.strip()]
    if not sentences:
        return None
    objects = list(objects)
    for sentence in sentences[:-1]:
        found = re.fullmatch(r"(Add|Subtract) (all|\d+) (?:(large|small) )?(\w+)", sentence)
        if not found or found.group(4) not in PLURAL:
            return None
        op, n, sz, noun = found.groups()
        cat = PLURAL[noun]
        if sz and any(o[0] is None for o in objects if cat is None or o[1] == cat):
            return None
        if op == "Add":
            objects += [(sz, cat)] * int(n)
        elif n == "all":
            objects = [o for o in objects if not _matches(o, sz, cat)]
        else:
            left, kept = int(n), []
            for o in objects:
                if left and _matches(o, sz, cat):
                    left -= 1
                else:
                    kept.append(o)
            objects = kept
    found = re.fullmatch(r"How many (?:(large|small) )?(\w+) are left\??", sentences[-1])
    if not found or found.group(2) not in PLURAL:
        return None
    sz, cat = found.group(1), PLURAL[found.group(2)]
    if sz and any(o[0] is None for o in objects if cat is None or o[1] == cat):
        return None
    return sum(_matches(o, sz, cat) for o in objects)


def answer_from(pred, problem):
    """The program's answer from one reply, or None if the reply holds no usable object list."""
    inventory = read_inventory(pred)
    return None if inventory is None else execute(problem, inventory["objects"])


def consensus(inventories):
    """One object list from several: for each (size, category), the median of the counts, rounded down."""
    from collections import Counter
    counts = [Counter(inv["objects"]) for inv in inventories]
    cells = set().union(*counts) if counts else set()
    out = []
    for cell in sorted(cells, key=str):
        values = sorted(c[cell] for c in counts)
        out += [cell] * values[(len(values) - 1) // 2]
    return out
