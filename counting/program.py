"""Which plain counts a Visual Counting question needs, and its answer from those counts.

Both test sets are made of the same few sentences:
  Add N <description>.     Subtract N <description>.     Subtract all <description>.
  How many <description> are left? / exist?
A description is a filter: one value or None for each attribute. On VC-DS (Super-CLEVR) the attributes are size and
category ('large buses'); on VC-ID (CLEVR) they are size, color, material and shape ('big purple metal spheres').
The objects left that match the final filter F, after removing every object that matches A1 (and A2), is by
inclusion-exclusion
  count(F) - count(F and A1) - count(F and A2) + count(F and A1 and A2),
and every 'and' of two filters is again a filter, or nothing at all (large and small). So the answer needs only
counts such as 'How many large buses are there?', the kind of question the model was trained on. Added objects
are known and counted directly; 'Subtract N' removes N objects that all match F (or none of F).
"""
import re
from itertools import combinations

# word: (attribute position, value). 'objects' and 'things' match everything.
GRAMMARS = {
    "VC-DS": {
        "slots": ["size", "category"],
        "words": {"large": (0, "large"), "small": (0, "small"),
                  "airplanes": (1, "airplane"), "bikes": (1, "bike"), "buses": (1, "bus"), "cars": (1, "car"),
                  "motorcycles": (1, "motorcycle"), "objects": None},
        "nouns": {"airplane": "airplanes", "bike": "bikes", "bus": "buses", "car": "cars",
                  "motorcycle": "motorcycles", None: "objects"},
    },
    "VC-ID": {
        "slots": ["size", "color", "material", "shape"],
        "words": {**{w: (0, "large") for w in ("big", "large")}, **{w: (0, "small") for w in ("small", "tiny")},
                  **{c: (1, c) for c in ("gray", "red", "blue", "green", "brown", "purple", "cyan", "yellow")},
                  **{w: (2, "rubber") for w in ("rubber", "matte")},
                  **{w: (2, "metal") for w in ("metal", "metallic", "shiny")},
                  **{w: (3, "cube") for w in ("cubes", "blocks")}, **{w: (3, "sphere") for w in ("spheres", "balls")},
                  "cylinders": (3, "cylinder"), "objects": None, "things": None},
        "nouns": {"cube": "cubes", "sphere": "spheres", "cylinder": "cylinders", None: "objects"},
    },
}


def grammar_of(benchmark):
    if benchmark not in GRAMMARS:
        raise ValueError(f"No question grammar for {benchmark}")
    return GRAMMARS[benchmark]


def both(f, g):
    """The filter matching what both f and g match, or None if nothing can match both."""
    if f is None or g is None:
        return None
    out = []
    for a, b in zip(f, g):
        if a and b and a != b:
            return None
        out.append(a or b)
    return tuple(out)


def matches(added, f):
    """Do added objects described by 'added' match filter f? True, False, or None if it depends on what the
    description leaves out (e.g. 'Add 2 brown things. How many cylinders exist?')."""
    if both(added, f) is None:
        return False
    return True if all(b is None or a == b for a, b in zip(added, f)) else None


def query_text(f, benchmark="VC-DS"):
    """The counting question for a filter, e.g. ('large', 'bus') -> 'How many large buses are there?'"""
    g = grammar_of(benchmark)
    words = [v for v in f[:-1] if v] + [g["nouns"][f[-1]]]
    return f"How many {' '.join(words)} are there?"


def description(text, g):
    """The filter for words such as 'big purple metal spheres', or None if a word is unknown or repeated."""
    f = [None] * len(g["slots"])
    words = text.split()
    for k, word in enumerate(words):
        if word not in g["words"]:
            return None
        slot = g["words"][word]
        if slot is None:
            if k != len(words) - 1:
                return None
            continue
        if f[slot[0]] is not None:
            return None
        f[slot[0]] = slot[1]
    return tuple(f) if words and (g["words"][words[-1]] is None or g["words"][words[-1]][0] == len(f) - 1) else None


def parse(problem, benchmark="VC-DS"):
    """[(op, n, filter), ...] and the final filter, or None if the question has an unknown form."""
    g = grammar_of(benchmark)
    sentences = [s.strip() for s in problem.strip().split(".") if s.strip()]
    if not sentences:
        return None
    steps = []
    for sentence in sentences[:-1]:
        found = re.fullmatch(r"(Add|Subtract) (all|\d+) ([a-z ]+)", sentence)
        f = description(found.group(3), g) if found else None
        if f is None or (found.group(1) == "Add" and found.group(2) == "all"):
            return None
        steps.append((found.group(1), found.group(2), f))
    found = re.fullmatch(r"How many ([a-z ]+?) (?:are left|exist)\??", sentences[-1])
    final = description(found.group(1), g) if found else None
    if final is None:
        return None
    return steps, final


def plan(problem, benchmark="VC-DS"):
    """How to answer from counts: {'terms': [(sign, filter), ...], 'constant': int}. None if not possible.

    answer = constant + sum(sign * count(filter)) over the terms. 'Subtract N' needs its objects to all match the
    final filter or all miss it, and to come from the image; added objects are counted directly, minus those a later
    'Subtract all' removes.
    """
    parsed = parse(problem, benchmark)
    if parsed is None:
        return None
    steps, final = parsed
    removed_all, added, taken, constant = [], [], [], 0
    for op, n, f in steps:
        if op == "Add":
            added.append([f, int(n)])
        elif n == "all":
            if any(both(t, f) is not None for t in taken):
                return None  # the objects taken earlier might have been removed here too: counted twice
            removed_all.append(f)
            for item in added:
                hit = matches(item[0], f)
                if hit is None:
                    return None
                if hit:
                    item[1] = 0
        else:
            if both(final, f) is None:
                continue  # none of the removed objects are counted at the end
            if both(final, f) != f or added:
                return None  # the removed objects must all match the final filter, and come from the image
            taken.append(f)
            constant -= int(n)
    for f, k in added:
        hit = matches(f, final)
        if hit is None:
            return None
        constant += k if hit else 0
    terms = []
    for r in range(len(removed_all) + 1):
        for subset in combinations(removed_all, r):
            f = final
            for g in subset:
                f = both(f, g)
            if f is not None:
                terms.append(((-1) ** r, f))
    merged = {}
    for sign, f in terms:
        merged[f] = merged.get(f, 0) + sign
    return {"terms": [(s, f) for f, s in merged.items() if s], "constant": constant}


def answer(problem, counts, benchmark="VC-DS"):
    """The answer from counts {filter: int}. None if a needed count is missing. Never below 0."""
    p = plan(problem, benchmark)
    if p is None or any(counts.get(f) is None for _, f in p["terms"]):
        return None
    return max(0, p["constant"] + sum(s * counts[f] for s, f in p["terms"]))
