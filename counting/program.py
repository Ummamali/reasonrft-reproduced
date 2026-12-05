"""Which plain counts a VC-DS question needs, and its answer from those counts.

Every VC-DS question is made of the same few sentences:
  Add N (large|small) <category>s.           Subtract N [large|small] <category or objects>.
  Subtract all [large|small] <category or objects>.
  How many [large|small] <category or objects> are left?
A filter is (size or None, category or None). The objects left that match the final filter F, after removing every
object that matches A1 (and A2), is by inclusion-exclusion
  count(F) - count(F and A1) - count(F and A2) + count(F and A1 and A2),
and every 'and' of two filters is again a filter, or nothing at all (large and small). So the answer needs only
counts such as 'How many large buses are there?', the kind of question the model was trained on. Added objects
are known and counted directly; 'Subtract N' removes N objects that all match F.
"""
import re
from itertools import combinations

PLURAL = {"airplanes": "airplane", "bikes": "bike", "buses": "bus", "cars": "car", "motorcycles": "motorcycle",
          "objects": None}
NOUN = {cat: noun for noun, cat in PLURAL.items()}


def both(f, g):
    """The filter matching what both f and g match, or None if nothing can match both."""
    if f is None or g is None:
        return None
    size = f[0] or g[0]
    cat = f[1] or g[1]
    if (f[0] and g[0] and f[0] != g[0]) or (f[1] and g[1] and f[1] != g[1]):
        return None
    return (size, cat)


def matches(obj, f):
    return (f[0] is None or obj[0] == f[0]) and (f[1] is None or obj[1] == f[1])


def query_text(f):
    """The counting question for a filter, e.g. ('large', 'bus') -> 'How many large buses are there?'"""
    size, cat = f
    return f"How many {size + ' ' if size else ''}{NOUN[cat]} are there?"


def parse(problem):
    """[(op, n, filter), ...] and the final filter, or None if the question has an unknown form."""
    sentences = [s.strip() for s in problem.strip().split(".") if s.strip()]
    steps = []
    for sentence in sentences[:-1]:
        found = re.fullmatch(r"(Add|Subtract) (all|\d+) (?:(large|small) )?(\w+)", sentence)
        if not found or found.group(4) not in PLURAL:
            return None
        op, n, size, noun = found.groups()
        steps.append((op, n, (size, PLURAL[noun])))
    found = re.fullmatch(r"How many (?:(large|small) )?(\w+) are left\??", sentences[-1]) if sentences else None
    if not found or found.group(2) not in PLURAL:
        return None
    return steps, (found.group(1), PLURAL[found.group(2)])


def plan(problem):
    """How to answer from counts: {'terms': [(sign, filter), ...], 'constant': int}. None if not possible.

    answer = constant + sum(sign * count(filter)) over the terms. 'Subtract N' needs its objects to match the final
    filter (true for every VC-DS question); 'Add' is counted directly, minus added objects a later 'Subtract all'
    removes.
    """
    parsed = parse(problem)
    if parsed is None:
        return None
    steps, final = parsed
    removed_all, added, constant = [], [], 0
    for op, n, f in steps:
        if op == "Add":
            if f[1] is None:
                return None
            added.append([f, int(n)])
        elif n == "all":
            removed_all.append(f)
            for item in added:
                if matches(item[0], f):
                    item[1] = 0
        else:
            if both(final, f) != f or added:
                return None  # the removed objects must all match the final filter, and come from the image
            constant -= int(n)
    constant += sum(k for f, k in added if matches(f, final))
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


def answer(problem, counts):
    """The answer from counts {filter: int}. None if a needed count is missing. Never below 0."""
    p = plan(problem)
    if p is None or any(counts.get(f) is None for _, f in p["terms"]):
        return None
    return max(0, p["constant"] + sum(s * counts[f] for s, f in p["terms"]))
