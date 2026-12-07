"""Turn Inter-GPS diagram logic forms into short English facts for the prompt.

Example: ['Equals(LengthOf(Line(A, B)), 13)', 'Perpendicular(Line(D, A), Line(D, B))'] becomes
    AB = 13
    DA is perpendicular to DB (right angle at D)
plus a line that says where each point is, because the annotators also named points that have no label in the picture.
The same function is used for the hand-annotated and the parser facts, so only the facts differ between the two arms.
"""
import re

ORDER = ["length", "angle", "equal", "perpendicular", "parallel", "circle", "on line", "other"]


def parse(text):
    """'F(a, G(b))' -> ('F', ['a', ('G', ['b'])]). Plain arguments stay strings. Returns None if it cannot be read."""
    text = text.replace(" ", "")
    pos = 0

    def node():
        nonlocal pos
        start = pos
        while pos < len(text) and text[pos] not in "(),":
            pos += 1
        name = text[start:pos]
        if pos < len(text) and text[pos] == "(" and re.fullmatch(r"[A-Za-z]+", name or "-"):
            pos += 1
            args = []
            while True:
                args.append(node())
                if pos >= len(text):
                    raise ValueError
                if text[pos] == ",":
                    pos += 1
                    continue
                if text[pos] == ")":
                    pos += 1
                    return (name, args)
                raise ValueError
        # a value such as 2x+7 or (y+2): read up to the comma or bracket that closes it
        depth = 0
        while pos < len(text) and not (depth == 0 and text[pos] in ",)"):
            depth += {"(": 1, ")": -1}.get(text[pos], 0)
            pos += 1
        return text[start:pos]

    try:
        tree = node()
        return tree if pos >= len(text) - 2 else None  # some forms end with one ')' too many
    except (ValueError, IndexError):
        return None


class Names:
    """Short names for points the parser left unnamed (point_32 -> P1)."""

    def __init__(self):
        self.map = {}

    def __call__(self, name):
        if name.startswith("point_"):
            self.map.setdefault(name, f"P{len(self.map) + 1}")
            return self.map[name]
        return name


def value(x, names):
    """A value as text: a number, an expression, or a length / angle."""
    if isinstance(x, str):
        x = x.strip()
        if re.fullmatch(r"\(.*\)", x):
            x = x[1:-1]
        x = x.replace("^{", "^").replace("}", "")
        return re.sub(r"(\d)([a-z])", r"\1\2", x)
    name, args = x
    if name == "LengthOf":
        return segment(args[0], names)
    if name == "MeasureOf":
        return angle(args[0], names)
    return None


def segment(x, names):
    if isinstance(x, tuple) and x[0] == "Line" and len(x[1]) == 2 and all(isinstance(a, str) for a in x[1]):
        return names(x[1][0]) + names(x[1][1])
    return None


def angle(x, names):
    if isinstance(x, str):  # 'angle 3' (spaces are removed when parsing)
        found = re.fullmatch(r"angle(\w+)", x)
        return f"the angle named {found.group(1)}" if found else None
    if isinstance(x, tuple) and x[0] in ("Angle", "angle") and all(isinstance(a, str) for a in x[1]):
        args = [names(a) for a in x[1]]
        if len(args) == 1:
            return f"the angle named {args[0]}"
        return "angle " + "".join(args)
    return None


def sentence(tree, names):
    """(kind, text) for one logic form, or None."""
    name, args = tree
    if name == "Equals" and len(args) == 2:
        left, right = args
        if isinstance(left, tuple) and left[0] == "LengthOf":
            a, b = segment(left[1][0], names), value(right, names)
            if a and b:
                return ("equal" if isinstance(right, tuple) else "length",
                        f"{a} = {b}" + (" (marked equal)" if isinstance(right, tuple) else ""))
        if isinstance(left, tuple) and left[0] == "MeasureOf":
            a = angle(left[1][0], names)
            if a and isinstance(right, tuple) and right[0] == "MeasureOf":
                b = angle(right[1][0], names)
                if b and b.startswith("the angle named"):
                    number = b.split()[-1]
                    return ("angle", f"{a} is the angle labelled {number} ({number} is its name, not its size)")
                if b:
                    return ("equal", f"{a} = {b} (marked equal)")
            b = value(right, names)
            if a and b:
                return ("angle", f"{a} = {b} degrees")
    if name in ("Perpendicular", "Parallel") and len(args) == 2:
        a, b = segment(args[0], names), segment(args[1], names)
        if a and b:
            if name == "Parallel":
                return ("parallel", f"{a} is parallel to {b}")
            common = set(a) & set(b)
            at = f" (right angle at {common.pop()})" if len(common) == 1 else ""
            return ("perpendicular", f"{a} is perpendicular to {b}{at}")
    if name == "PointLiesOnLine" and len(args) == 2:
        p, line = args
        s = segment(line, names)
        if isinstance(p, str) and s:
            return ("on line", f"{names(p)} on {s}")
    if name == "PointLiesOnCircle" and len(args) == 2:
        p, circle = args
        if isinstance(p, str) and isinstance(circle, tuple) and circle[0] == "Circle":
            return ("circle", f"{names(p)} lies on the circle with centre {names(circle[1][0])}")
    return None


def where(points, names):
    """'A top left, B bottom right, ...' from the point positions (image coordinates, y grows downwards)."""
    if not points:
        return ""
    xs = [p[0] for p in points.values()]
    ys = [p[1] for p in points.values()]
    out = []
    for name, (x, y) in sorted(points.items(), key=lambda kv: names(kv[0])):
        col = third(x, min(xs), max(xs), ["left", "centre", "right"])
        row = third(y, min(ys), max(ys), ["top", "middle", "bottom"])
        place = "centre" if (row, col) == ("middle", "centre") else f"{row} {col}"
        out.append(f"{names(name)} {place}")
    return "Where the points are: " + ", ".join(out) + "."


def third(v, lo, hi, words):
    if hi - lo < 1e-6:
        return words[1]
    k = min(2, int(3 * (v - lo) / (hi - lo)))
    return words[k]


def describe(entry, max_chars=1500):
    """The facts of one diagram as text for the prompt. entry: {'diagram_logic_forms': [...], 'point_positions': {...}}"""
    names = Names()
    found = {kind: [] for kind in ORDER}
    for form in entry["diagram_logic_forms"]:
        tree = parse(form)
        said = sentence(tree, names) if isinstance(tree, tuple) else None
        kind, text = said if said else ("other", form.strip())
        if text and text not in found[kind]:
            found[kind].append(text)
    lines = []
    for kind in ORDER:
        if not found[kind]:
            continue
        if kind == "on line":
            lines.append("Points on segments: " + "; ".join(found[kind]) + ".")
        else:
            lines.extend(f"- {t}." for t in found[kind])
    place = where(entry.get("point_positions") or {}, names)
    if place:
        lines.append(place)
    text = "\n".join(lines) if lines else "(none)"
    return text[:max_chars]
