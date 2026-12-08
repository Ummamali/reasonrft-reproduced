"""Measure a diagram and check an answer against it. Pure Python, no model.

A reading is {"points": {"A": [x, y], ...}, "labels": [{"text": "3x+2", "type": "angle" | "length", "at": [...]}]}
in the original image's pixels. It comes from the VLM (read.py) or from Inter-GPS logic forms (from_logic_forms).
"""
import json
import math
import re

# ---------------------------------------------------------------- expressions ("3x + 2", "2\sqrt{3}", "\frac{1}{2}")
TOKEN = re.compile(r"(\d+\.\d*|\d+|\.\d+|sqrt|pi|[a-z]|\*\*|[-+*/()])")
VALUE = re.compile(r"[\d.]+|pi|[a-z]|\)")  # a token a value ends with
START = re.compile(r"[\d.]+|pi|sqrt|[a-z]|\(")  # a token a value starts with


def clean(text):
    t = str(text).strip().lower()
    t = re.sub(r"\^\s*\{?\\circ\}?|\\circ|°|\\degree|degrees?|\$|\\left|\\right|\\,|\\!|\\ ", "", t)
    t = re.sub(r"\\(?:mathrm|text|operatorname)\{([^{}]*)\}", r"\1", t)
    t = t.replace("\\pi", "pi").replace("π", "pi").replace("\\cdot", "*").replace("\\times", "*").replace("×", "*")
    t = t.replace("−", "-").replace("–", "-")
    for _ in range(3):
        t = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", t)
        t = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", t)
    t = re.sub(r"\\sqrt\s*(\d+(?:\.\d+)?|[a-z])", r"sqrt(\1)", t)
    t = t.replace("√", "sqrt").replace("{", "(").replace("}", ")").replace("^", "**").replace("\\", "")
    t = re.sub(r"sqrt\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)  # 1,000
    t = re.sub(r"\s+", "", t)
    return t


def compile_expr(text):
    """(code, variable or None), or None if it is not a simple expression in at most one variable."""
    t = clean(text)
    if not t or len(t) > 40:
        return None
    tokens, pos = [], 0
    while pos < len(t):
        m = TOKEN.match(t, pos)
        if not m:
            return None
        tokens.append(m.group(1))
        pos = m.end()
    out = []
    for tok in tokens:
        if out and VALUE.fullmatch(out[-1]) and START.fullmatch(tok):
            out.append("*")  # 3x, 2sqrt(3), (x+1)(x-1), 2pi
        out.append(tok)
    names = {tok for tok in tokens if re.fullmatch(r"[a-z]", tok)}
    if len(names) > 1:
        return None
    try:
        code = compile("".join(out), "<expr>", "eval")
    except SyntaxError:
        return None
    return code, (names.pop() if names else None)


def evaluate(compiled, value=None):
    if compiled is None:
        return None
    code, name = compiled
    scope = {"sqrt": math.sqrt, "pi": math.pi, "__builtins__": {}}
    if name:
        if value is None:
            return None
        scope[name] = value
    try:
        v = eval(code, scope)
    except Exception:
        return None
    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None


def number(text):
    """The value of a constant expression ('12', '2\\sqrt{3}', '\\frac{15}{2}'), else None."""
    c = compile_expr(text)
    return evaluate(c) if c and c[1] is None else None


# ---------------------------------------------------------------- what the question asks
ANGLE3 = re.compile(r"(?:m\s*)?(?:\\angle|∠|angle)\s*\$?\s*([A-Z])\s*([A-Z])\s*([A-Z])(?![A-Za-z])")
VAR = re.compile(r"(?:find|solve\s+for|value\s+of|what\s+is)\s*\$?\s*([a-z])\s*\$?\s*(?:[.?,]|$|\s+(?:if|when|so|in|to)\b)",
                 re.I)
SEGMENT = re.compile(r"(?:find|length\s+of|measure\s+of|what\s+is)\s+(?:the\s+)?(?:length\s+of\s+)?(?:side\s+|segment\s+)?"
                     r"\$?\s*(?:\\overline\{)?([A-Z])\s*([A-Z])\}?\s*\$?\s*(?:[.?,]|$|\s)", re.I)


def target(problem):
    """('angle', [A, B, C]) | ('length', [A, B]) | ('var', 'x') | None, from the question text."""
    text = problem.split("Choices:")[0]
    m = re.search(r"(?:find|what\s+is|determine)[^.?]*", text, re.I)
    ask = m.group(0) if m else text
    if re.search(r"area|perimeter|circumference|ratio|arc|\\widehat|radius|diameter|probability|sin|cos|tan", ask, re.I):
        return None
    a = ANGLE3.search(ask)
    if a:
        return ("angle", list(a.groups()))
    v = VAR.search(ask)
    if v and v.group(1).islower():
        return ("var", v.group(1))
    s = SEGMENT.search(ask)
    if s and s.group(1).isupper() and s.group(2).isupper():
        return ("length", [s.group(1), s.group(2)])
    return None


# ---------------------------------------------------------------- measuring
def angle_deg(P, a, b, c):
    (ax, ay), (bx, by), (cx, cy) = P[a], P[b], P[c]
    u, v = (ax - bx, ay - by), (cx - bx, cy - by)
    nu, nv = math.hypot(*u), math.hypot(*v)
    if nu < 1e-6 or nv < 1e-6:
        return None
    cos = max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / (nu * nv)))
    return math.degrees(math.acos(cos))


def length_px(P, a, b):
    (ax, ay), (bx, by) = P[a], P[b]
    d = math.hypot(ax - bx, ay - by)
    return d if d > 1e-6 else None


def usable_labels(reading):
    """Labels whose points are known, with their compiled text and measured size (degrees or pixels)."""
    P = reading.get("points") or {}
    out = []
    for lab in reading.get("labels") or []:
        at, kind = lab.get("at") or [], lab.get("type")
        if not all(isinstance(p, str) and p in P for p in at):
            continue
        c = compile_expr(lab.get("text", ""))
        if c is None:
            continue
        if kind == "angle" and len(at) == 3:
            m = angle_deg(P, *at)
        elif kind == "length" and len(at) == 2:
            m = length_px(P, *at)
        else:
            continue
        if m:
            out.append({"kind": kind, "at": at, "expr": c, "measured": m, "text": lab.get("text")})
    return out


def checks(reading, goal, value, tolerances):
    """Normalised errors of every check this answer value allows (empty: the drawing says nothing about it)."""
    angle_tol, length_tol = tolerances
    P = reading.get("points") or {}
    labels = usable_labels(reading)
    out = []

    def angle_check(measured, implied):
        out.append(abs(measured - implied) / angle_tol if implied is not None and 0 < implied < 360 else 9.0)

    def length_check(ratio):
        out.append(abs(math.log(ratio)) / math.log(1 + length_tol) if ratio and ratio > 0 else 9.0)

    def scale(lengths):
        """Pixels per unit, the median over labelled lengths with a positive value."""
        s = sorted(lab["measured"] / val for lab, val in lengths if val and val > 0)
        return s[len(s) // 2] if s else None

    kind = goal[0]
    if kind == "angle":
        if all(p in P for p in goal[1]):
            m = angle_deg(P, *goal[1])
            if m:
                angle_check(m, value)
    elif kind == "length":
        if all(p in P for p in goal[1]):
            px = length_px(P, *goal[1])
            fixed = [(lab, evaluate(lab["expr"])) for lab in labels if lab["kind"] == "length" and lab["expr"][1] is None
                     and set(lab["at"]) != set(goal[1])]
            s = scale(fixed)
            if px and s and value and value > 0:
                length_check(px / s / value)
    elif kind == "var":
        name = goal[1]
        lengths = []
        for lab in labels:
            uses = lab["expr"][1] == name
            if lab["expr"][1] not in (None, name):
                continue
            val = evaluate(lab["expr"], value)
            if lab["kind"] == "angle" and uses:
                angle_check(lab["measured"], val)
            elif lab["kind"] == "length":
                lengths.append((lab, val, uses))
        if any(uses for _, _, uses in lengths) and len(lengths) >= 2:
            s = scale([(lab, val) for lab, val, _ in lengths])
            for lab, val, uses in lengths:
                if uses:
                    length_check(lab["measured"] / s / val if s and val and val > 0 else None)
    return out


def mismatch(reading, goal, value, tolerances):
    """Mean normalised error, or None if the drawing cannot say anything about this answer."""
    if reading is None or goal is None or value is None:
        return None
    errs = checks(reading, goal, value, tolerances)
    return sum(errs) / len(errs) if errs else None


# ---------------------------------------------------------------- readings from the VLM's text
def parse_reading(text):
    """The VLM's JSON, cleaned; None if it cannot be read."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    raw = m.group(0)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        try:  # cut off after the last complete label
            cut = raw[:raw.rfind("}") + 1]
            data = json.loads(cut + "]}") if '"labels"' in cut else None
        except json.JSONDecodeError:
            return None
    if not isinstance(data, dict):
        return None
    points = {}
    for k, v in (data.get("points") or {}).items():
        if isinstance(k, str) and re.fullmatch(r"[A-Z]'?", k.strip()) and isinstance(v, (list, tuple)) and len(v) >= 2:
            try:
                points[k.strip()] = [float(v[0]), float(v[1])]
            except (TypeError, ValueError):
                pass
    labels = []
    for lab in data.get("labels") or []:
        if isinstance(lab, dict) and isinstance(lab.get("at"), list):
            labels.append({"text": str(lab.get("text", "")), "type": str(lab.get("type", "")).lower(),
                           "at": [str(p).strip() for p in lab["at"]]})
    return {"points": points, "labels": labels}


def rescale(reading, sx, sy):
    if reading is None:
        return None
    return {"points": {k: [x * sx, y * sy] for k, (x, y) in reading["points"].items()}, "labels": reading["labels"]}


# ---------------------------------------------------------------- readings from Inter-GPS logic forms
LEN = re.compile(r"Equals\(LengthOf\(Line\((\w+),\s*(\w+)\)\),\s*(.+)\)$")
ANG = re.compile(r"Equals\(MeasureOf\(Angle\((\w+),\s*(\w+),\s*(\w+)\)\),\s*(.+)\)$")


def from_logic_forms(entry):
    """Inter-GPS {'diagram_logic_forms': [...], 'point_positions': {...}} as a reading."""
    points = {k: [float(x), float(y)] for k, (x, y) in (entry.get("point_positions") or {}).items()}
    labels = []
    for form in entry.get("diagram_logic_forms") or []:
        form = form.strip()
        m = LEN.match(form)
        if m and compile_expr(m.group(3)):
            labels.append({"text": m.group(3), "type": "length", "at": [m.group(1), m.group(2)]})
            continue
        m = ANG.match(form)
        if m and compile_expr(m.group(4)):
            labels.append({"text": m.group(4), "type": "angle", "at": [m.group(1), m.group(2), m.group(3)]})
    return {"points": points, "labels": labels}


def same_label(a, b):
    """Same kind, same angle (vertex and arms) or segment, and the same text value."""
    if a["type"] != b["type"]:
        return False
    if a["type"] == "length" and set(a["at"]) != set(b["at"]):
        return False
    if a["type"] == "angle" and (len(a["at"]) != 3 or len(b["at"]) != 3 or a["at"][1] != b["at"][1]
                                 or {a["at"][0], a["at"][2]} != {b["at"][0], b["at"][2]}):
        return False
    ca, cb = compile_expr(a["text"]), compile_expr(b["text"])
    if not ca or not cb or ca[1] != cb[1]:
        return False
    va, vb = evaluate(ca, 1.37), evaluate(cb, 1.37)
    return va is not None and vb is not None and abs(va - vb) <= 1e-6 + 1e-3 * abs(vb)
