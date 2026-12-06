"""Find the move from detections, name it with Reason-RFT's boxes, and score exactly as locate/ does.

For each question: the detections of the starting image and of the final image (mapped onto the starting image for
DS-L and DS-R, with the scene's median shift removed). The starting detection farthest from every final detection is
where an object left; the final detection farthest from every starting detection is where it arrived. The size of
the move is the smaller of the two distances, so a detection missed in one image does not look like a move. The move is
named after the listed object whose Reason-RFT box (median of 3, from locate/) is closest to where the object left.
Threshold and direction vectors: chosen on one half of the pilot, scored on the other, as in locate/.
"""
import json
from collections import Counter

import numpy as np

from locate import geometry as geo
from locate.queries import VERSIONS, build, file_hash, steps
from locate.report import MOVE, point_table, print_report, scenes, score_set, summarise
from locate.settings import RUNS, SAME_VIEW, in_split, saved_answer_file
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions
from reason_rft.scoring import author_scorer

from .settings import DETECTIONS, MIN_SCORE, RESULTS, RFT_BOXES, SAME_BOX_IOU


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0


def objects_found(record):
    """Feet of the detected objects: boxes above MIN_SCORE, one per object."""
    kept = []
    for box, score in sorted(zip(record["boxes"], record["scores"]), key=lambda x: -x[1]):
        if score >= MIN_SCORE and all(iou(box, k) < SAME_BOX_IOU for k in kept):
            kept.append(box)
    return [geo.foot(b) for b in kept]


def detector_move(start, final, h, names):
    """(object id, offset, size) or None. start, final: feet of the detections; names: {object id: Reason-RFT point}."""
    if not start or not final:
        return None
    s = np.array(start)
    f = geo.apply(h, np.array(final))
    if not np.all(np.isfinite(f)):
        return None
    dist = np.linalg.norm(s[:, None] - f[None], axis=2)
    if len(start) >= 4:  # remove the scene's median shift (small camera differences)
        shift = np.median(f[dist.argmin(axis=1)] - s, axis=0)
        f = f - shift
        dist = np.linalg.norm(s[:, None] - f[None], axis=2)
    left = int(dist.min(axis=1).argmax())
    arrived = int(dist.min(axis=0).argmax())
    # a real move leaves a spot empty AND fills a new one; a missed detection does only one of the two
    size = float(min(dist.min(axis=1)[left], dist.min(axis=0)[arrived]))
    if not names:
        return None
    k = min(names, key=lambda o: np.linalg.norm(names[o] - s[left]))
    return k, f[arrived] - s[left], size


def report(split):
    detections = {}
    for line in DETECTIONS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        detections[r["hash"]] = objects_found(r)
    rft = {n: {i: geo.parse_box(r["pred"]) for i, r in read_predictions(RFT_BOXES / f"{n}.jsonl").items()}
           for n in ["b0", "b1", "b2"]}
    points = point_table(rft, "median")
    found = scenes(split, points)
    _, uses = build()
    scorer = author_scorer("ST-ID")

    result, counts, offsets = {}, Counter(), {"move": [], "none": []}
    pooled = []
    for run, benchmark in RUNS.items():
        saved = read_predictions(saved_answer_file(run))
        pairs = [(s["pred"][k], s["init"][k]) for (r, _), s in found.items() if r == run for k in s["init"]
                 if k in s["pred"]]
        h = None if run in SAME_VIEW else geo.floor_map(pairs)
        per_q = []
        for q in core_questions(benchmark, "RFT"):
            if not in_split(q["i"], split):
                continue
            start = detections.get(file_hash(q["images"][0]), [])
            final = detections.get(file_hash(q["images"][1]), [])
            listed = len(uses[(run, q["i"])]["init"])
            if run == "ST-2B-RFT-ID":
                counts[("start", len(start) - listed)] += 1
            counts[(f"final {run}", len(final) - listed)] += 1
            top = detector_move(start, final, h, found[(run, q["i"])]["init"])
            gold = steps(q["answer"])
            own = steps(saved[q["i"]]["pred"])
            moves = {k: v for f, k, v in gold if f == MOVE}
            if top:
                offsets["move" if moves else "none"].append(top[2])
            per_q.append({
                "run": run, "i": q["i"], "answer": q["answer"], "single": saved[q["i"]]["pred"],
                "saved_steps": [x for x in own if x[0] != MOVE], "gold_steps": [x for x in gold if x[0] != MOVE],
                "moves": moves, "objects": listed, "located": listed, "top": {v: top for v in VERSIONS},
            })
        result[run] = score_set(per_q, scorer)
        pooled += per_q
    result["Pooled"] = summarise(pooled, scorer, already_chosen=True)

    out = {"split": split, "results": {"detector": result}, "best": "detector",
           "detected minus listed objects": {f"{a} {b:+d}": n for (a, b), n in sorted(counts.items())},
           "largest offset": {k: {"median": round(float(np.median(v)), 1), "above 60": round(float(np.mean(np.array(v) > 60)), 3)}
                              for k, v in offsets.items() if v}}
    print_report(out)
    print("\nDetected minus listed objects (0 = every object found once):")
    for key in ["start"] + [f"final {r}" for r in RUNS]:
        row = {b: n for (a, b), n in counts.items() if a == key}
        exact = row.get(0, 0) / max(sum(row.values()), 1)
        print(f"  {key:22} exact {exact:.0%}  " + "  ".join(f"{b:+d}:{n}" for b, n in sorted(row.items())))
    print("Largest offset, scenes with a move vs without:", out["largest offset"])
    (RESULTS / f"report_{split}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print("\nSaved", RESULTS / f"report_{split}.json")
