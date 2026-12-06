"""From boxes to a move: read the boxes, align the two images, find the moved object and its direction. No model.

Coordinates: Qwen2-VL's 0-1000 image units, x to the right, y down. An object's point is the middle of its box's lower
edge, where it stands on the floor.
"""
import re

import numpy as np

# Direction of each move in the starting image, as (x to the right, y up). "front" is toward the camera, as in CLEVR.
# Used when no calibration is given; the report also calibrates them on half of the pilot.
PRIOR = {
    "front": (0, -1), "behind": (0, 1), "left": (-1, 0), "right": (1, 0),
    "front_left": (-1, -1), "front_right": (1, -1), "behind_left": (-1, 1), "behind_right": (1, 1),
}

NUMBER = r"(\d+(?:\.\d+)?)"
BOX_PATTERNS = [
    rf"\(\s*{NUMBER}\s*,\s*{NUMBER}\s*\)\s*,?\s*\(\s*{NUMBER}\s*,\s*{NUMBER}\s*\)",  # (x1,y1),(x2,y2): Qwen2-VL
    rf"\[\s*{NUMBER}\s*,\s*{NUMBER}\s*,\s*{NUMBER}\s*,\s*{NUMBER}\s*\]",             # [x1, y1, x2, y2]
]


def parse_box(text):
    """[x1, y1, x2, y2] from a reply, or None. Uses the <answer> part if there is one, and the last box in it."""
    m = re.search(r"<answer>(.*?)</answer>", text, re.S)
    part = m.group(1) if m else text
    for pattern in BOX_PATTERNS:
        found = re.findall(pattern, part)
        if found:
            x1, y1, x2, y2 = map(float, found[-1])
            if x1 == x2 or y1 == y2:
                return None
            return [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
    return None


def median_box(boxes):
    boxes = [b for b in boxes if b]
    return [float(v) for v in np.median(np.array(boxes), axis=0)] if boxes else None


def foot(box):
    return np.array([(box[0] + box[2]) / 2, box[3]])


# ---------------------------------------------------------------- aligning the final image to the starting image
# The cameras are fixed per test set, so one mapping of the floor per test set is fitted from the objects of all its
# questions (most objects do not move; no correct answers are used). Each scene then removes its own median shift.
def _normalise(points):
    centre = points.mean(axis=0)
    scale = np.sqrt(2) / max(np.linalg.norm(points - centre, axis=1).mean(), 1e-9)
    return np.array([[scale, 0, -scale * centre[0]], [0, scale, -scale * centre[1]], [0, 0, 1]])


def _homography(src, dst):
    """3x3 matrix H with dst ~ H src (least squares, normalised DLT)."""
    ts, td = _normalise(src), _normalise(dst)
    s = (ts @ np.c_[src, np.ones(len(src))].T).T
    d = (td @ np.c_[dst, np.ones(len(dst))].T).T
    rows = []
    for (x, y, _), (u, v, _) in zip(s, d):
        rows.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        rows.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    h = np.linalg.svd(np.array(rows), full_matrices=False)[2][-1].reshape(3, 3)
    return np.linalg.inv(td) @ h @ ts


def apply(h, points):
    points = np.asarray(points, float)
    if h is None:
        return points
    p = h @ np.c_[points, np.ones(len(points))].T
    with np.errstate(divide="ignore", invalid="ignore"):
        return (p[:2] / p[2]).T


def floor_map(pairs, rounds=4):
    """A homography taking final-image points to starting-image points, from [(final point, start point)] of many
    scenes. Points far off (moved objects, bad boxes) are dropped and the fit repeated. None if too few points."""
    src = np.array([f for f, _ in pairs], float)
    dst = np.array([s for _, s in pairs], float)
    keep = np.ones(len(src), bool)
    h = None
    for _ in range(rounds):
        if keep.sum() < 8:
            return h
        h = _homography(src[keep], dst[keep])
        errors = np.linalg.norm(apply(h, src) - dst, axis=1)
        keep = errors <= 3 * max(np.nanmedian(errors[keep]), 2)
    return h


def offsets(start, final, h):
    """{object id: offset [dx, dy] in the starting image}. start, final: {object id: point}; h: floor_map(), or None
    for the same camera.

    The final point is mapped onto the starting image; the offset is where the object lands minus where it started.
    With 4 or more objects, the scene's median offset is removed (small camera differences between scenes)."""
    keys = [k for k in start if k in final]
    if not keys:
        return {}
    d = apply(h, [final[k] for k in keys]) - np.array([start[k] for k in keys])
    if len(keys) >= 4:
        d = d - np.median(d, axis=0)
    return {k: v for k, v in zip(keys, d) if np.all(np.isfinite(v))}


# ---------------------------------------------------------------- the move
def largest(offs):
    """(object id, offset, length) of the largest offset, or None."""
    if not offs:
        return None
    k = max(offs, key=lambda o: np.linalg.norm(offs[o]))
    return k, offs[k], float(np.linalg.norm(offs[k]))


def direction(d, centres=None):
    """The direction whose vector is closest in angle to the offset d (image units, y down)."""
    centres = centres or PRIOR
    v = np.array([d[0], -d[1]], float)
    v /= max(np.linalg.norm(v), 1e-9)
    return max(centres, key=lambda label: float(v @ _unit(centres[label])))


def calibrate(pairs):
    """Direction vectors from examples [(offset, correct direction)]: the mean unit offset per direction. Directions
    without examples keep their PRIOR vector."""
    centres = dict(PRIOR)
    for label in PRIOR:
        vs = [_unit(np.array([d[0], -d[1]], float)) for d, l in pairs if l == label]
        if vs:
            centres[label] = tuple(np.mean(vs, axis=0))
    return centres


def _unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)
