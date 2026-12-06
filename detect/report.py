"""Find the move from detections, name it with Reason-RFT's boxes, and score exactly as locate/ does.

Two ways to find the move from one image pair (settings.py):

fixed  Boxes above the detector's threshold. The starting box farthest from every final box is where an object left;
       the final box farthest from every starting box is where it arrived. The size of the move is the smaller of the
       two distances, so a box missed in one image does not look like a move.
known  The N best boxes per image (N = listed objects), paired one to one (Hungarian matching); the pair that moved
       farthest is the move.

For DS-L and DS-R the final image is mapped onto the starting image first (floor mapping), and the scene's median shift
is removed. The move is named after the listed object whose Reason-RFT box (median of 3, from locate/) is closest to
where the object left. Move threshold and direction vectors: chosen on one half of the pilot, scored on the other, as
in locate/.

Detector and score threshold are chosen without answers: the threshold at which the number of boxes equals the number of
listed objects in the most images, and the detector with the highest such share.

Runs without the test images: an image is found in the detections by its file name (the starting image has the same
name in all three test sets, and the same content).
"""
import json
from collections import Counter

import numpy as np
from scipy.optimize import linear_sum_assignment

from locate import geometry as geo
from locate.queries import VERSIONS, apply_steps, file_hash, listed_objects, steps, unique_descriptions
from locate.report import MOVE, print_report, score_set, summarise
from locate.settings import RUNS, SAME_VIEW, in_split, saved_answer_file
from reason_rft.predictions import read_predictions
from reason_rft.questions import core_questions, core_rows
from reason_rft.scoring import author_scorer

from .settings import (DETECTORS, FIRST_TEST_DETECTIONS, FIRST_TEST_MIN_SCORE, MAIN_MAPPING, MAIN_METHOD,
                       REFIT_RADIUS, RESULTS, RFT_BOXES, SAME_BOX_IOU, SCORE_GRID, detections_file)


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0


def objects_found(record, min_score, keep=None):
    """Feet of the detected objects: boxes above min_score, one per object, best first, at most `keep`."""
    kept = []
    for box, score in sorted(zip(record["boxes"], record["scores"]), key=lambda x: -x[1]):
        if keep is not None and len(kept) >= keep:
            break
        if score >= min_score and all(iou(box, k) < SAME_BOX_IOU for k in kept):
            kept.append(box)
    return [geo.foot(b) for b in kept]


def _name(names, point):
    return min(names, key=lambda o: np.linalg.norm(names[o] - point)) if names else None


def move_fixed(start, final, h, names):
    """(object id, offset, size) or None. start, final: feet of the detections; names: {object id: Reason-RFT point}."""
    if not start or not final or not names:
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
    return _name(names, s[left]), f[arrived] - s[left], size


def move_known(start, final, h, names):
    """Same output. start, final: the N best detections of each image; objects paired one to one."""
    if not start or not final or not names:
        return None
    s = np.array(start)
    f = geo.apply(h, np.array(final))
    if not np.all(np.isfinite(f)):
        return None
    rows, cols = linear_sum_assignment(np.linalg.norm(s[:, None] - f[None], axis=2))
    if len(rows) >= 4:  # remove the scene's median shift, then pair again
        f = f - np.median(f[cols] - s[rows], axis=0)
        rows, cols = linear_sum_assignment(np.linalg.norm(s[:, None] - f[None], axis=2))
    d = np.linalg.norm(f[cols] - s[rows], axis=1)
    j = int(d.argmax())
    return _name(names, s[rows[j]]), f[cols[j]] - s[rows[j]], float(d[j])


MOVERS = {"fixed": move_fixed, "known": move_known}


def refit_map(h, scenes):
    """Floor mapping fitted again on the detector's boxes. scenes: [(start feet, final feet)]. Starting from h, each
    final box is paired with the starting box it lands next to (both nearest to each other, within REFIT_RADIUS);
    moved objects and missed boxes are dropped by the fit's own outlier rounds."""
    pairs = []
    for start, final in scenes:
        if len(start) < 2 or len(final) < 2:
            continue
        s, f_raw = np.array(start), np.array(final)
        f = geo.apply(h, f_raw)
        if not np.all(np.isfinite(f)):
            continue
        d = np.linalg.norm(s[:, None] - f[None], axis=2)
        if len(start) >= 4:
            f = f - np.median(f[d.argmin(axis=1)] - s, axis=0)
            d = np.linalg.norm(s[:, None] - f[None], axis=2)
        for i in range(len(s)):
            j = int(d[i].argmin())
            if int(d[:, j].argmin()) == i and d[i, j] < REFIT_RADIUS:
                pairs.append((f_raw[j], s[i]))
    return geo.floor_map(pairs) if len(pairs) >= 8 else h


def rft_points():
    """{query id (image hash|description): foot of the median of the 3 Reason-RFT boxes}."""
    boxes = {}
    for n in ["b0", "b1", "b2"]:
        found = {}
        for folder in RFT_BOXES:
            if (folder / f"{n}.jsonl").exists():
                found.update({r["id"]: r for r in read_predictions(folder / f"{n}.jsonl").values()})
        for r in found.values():
            boxes.setdefault(r["id"], []).append(geo.parse_box(r["pred"]))
    out = {}
    for qid, found in boxes.items():
        box = geo.median_box(found)
        if box:
            out[qid] = geo.foot(box)
    return out


def read_detections(path):
    records, hashes = {}, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        records[r["hash"]] = r
        hashes[r["image"].replace("\\", "/").split("/")[-1]] = r["hash"]
    return records, hashes


def available_detectors():
    found = {name: detections_file(name) for name in DETECTORS if detections_file(name).exists()}
    if "gdino-tiny" not in found and FIRST_TEST_DETECTIONS.exists():
        found["gdino-tiny"] = FIRST_TEST_DETECTIONS
    return {name: read_detections(path) for name, path in found.items()}


# ---------------------------------------------------------------- choosing the detector without answers
def exact_share(records, listed, threshold):
    """Share of images in which the number of boxes above threshold equals the number of listed objects."""
    hits = [len(objects_found(records[h], threshold)) == n for h, n in listed.items() if h in records]
    return sum(hits) / max(len(hits), 1)


def count_table(records, listed, threshold):
    """{view: Counter(boxes found minus listed objects)}."""
    out = {}
    for h, n in listed.items():
        if h in records:
            name = records[h]["image"].replace("\\", "/").split("/")[-1]
            view = "start" if "-init" in name else "final " + name.rsplit(".", 2)[-2]
            out.setdefault(view, Counter())[len(objects_found(records[h], threshold)) - n] += 1
    return out


# ---------------------------------------------------------------- questions (same for every detector)
def pilot(split, image_hash, points):
    """{run: [(question, listed objects, start hash, final hash, Reason-RFT points)]} and {image hash: listed count}."""
    out, listed = {}, {}
    for run, benchmark in RUNS.items():
        saved = read_predictions(saved_answer_file(run))
        rows = core_rows(benchmark)
        out[run] = []
        for q in core_questions(benchmark, "RFT"):
            if not in_split(q["i"], split):
                continue
            objects = listed_objects(rows[q["i"]]["problem"])
            after = apply_steps(objects, steps(saved[q["i"]]["pred"]))
            hs, hf = (image_hash(p) for p in q["images"])
            names = {"init": {k: points[f"{hs}|{t}"] for k, t in unique_descriptions(objects).items()
                              if f"{hs}|{t}" in points},
                     "pred": {k: points[f"{hf}|{t}"] for k, t in unique_descriptions(after).items()
                              if f"{hf}|{t}" in points}}
            out[run].append((q, objects, hs, hf, names, saved[q["i"]]["pred"]))
            listed[hs] = listed[hf] = len(objects)
    return out, listed


def rft_maps(questions):
    """{run: floor mapping fitted on Reason-RFT's boxes} (None for the same camera)."""
    return {run: None if run in SAME_VIEW else
            geo.floor_map([(names["pred"][k], names["init"][k]) for *_, names, _ in items
                           for k in names["init"] if k in names["pred"]])
            for run, items in questions.items()}


def evaluate(questions, maps, records, threshold, method, mapping, scorer):
    """Scores of one variant: {run: result, "Pooled": result}, and the per-question rows."""
    result, pooled = {}, []
    offsets = {"move": [], "none": []}
    for run, items in questions.items():
        def feet(h, n):
            return objects_found(records[h], 0, n) if method == "known" else objects_found(records[h], threshold)

        h = maps[run]
        if run not in SAME_VIEW:
            if mapping == "detector":
                h = refit_map(h, [(feet(hs, len(o)), feet(hf, len(o))) for _, o, hs, hf, _, _ in items])
        per_q = []
        for q, objects, hs, hf, names, single in items:
            n = len(objects)
            top = MOVERS[method](feet(hs, n), feet(hf, n), h, names["init"])
            gold, own = steps(q["answer"]), steps(single)
            moves = {k: v for f, k, v in gold if f == MOVE}
            if top:
                offsets["move" if moves else "none"].append(top[2])
            per_q.append({
                "run": run, "i": q["i"], "answer": q["answer"], "single": single,
                "saved_steps": [x for x in own if x[0] != MOVE], "gold_steps": [x for x in gold if x[0] != MOVE],
                "moves": moves, "objects": n, "located": n, "top": {v: top for v in VERSIONS},
            })
        result[run] = score_set(per_q, scorer)
        pooled += per_q
    result["Pooled"] = summarise(pooled, scorer, already_chosen=True)
    result["largest offset"] = {k: {"median": round(float(np.median(v)), 1), "above 60": round(float(np.mean(np.array(v) > 60)), 3)}
                                for k, v in offsets.items() if v}
    return result, pooled


def report(split):
    detectors = available_detectors()
    if not detectors:
        raise SystemExit("No detections found. Run the detect step first.")
    hashes = {}
    for _, names in detectors.values():
        hashes.update(names)

    def image_hash(path):
        return hashes.get(path.name) or file_hash(path)

    points = rft_points()
    questions, listed = pilot(split, image_hash, points)
    maps = rft_maps(questions if split == "pilot" else pilot("pilot", image_hash, points)[0])
    names_found = sum(bool(x[4]["init"]) for items in questions.values() for x in items)
    print(f"Questions with Reason-RFT boxes in the starting image: {names_found} of {sum(map(len, questions.values()))}")
    scorer = author_scorer("ST-ID")

    # 1. threshold and main detector, without answers (the test split takes them from the pilot)
    pilot_file = RESULTS / "report_pilot_detectors.json"
    fixed_choice = json.loads(pilot_file.read_text(encoding="utf-8")) if split != "pilot" and pilot_file.exists() else None
    choice = {}
    for name, (records, _) in detectors.items():
        shares = {t: exact_share(records, listed, t) for t in SCORE_GRID}
        best = max(SCORE_GRID, key=lambda t: (shares[t], -t))
        if fixed_choice and name in fixed_choice["detectors"]:
            best = fixed_choice["detectors"][name]["threshold"]
            shares[best] = exact_share(records, listed, best)
        missing = sum(h not in records for h in listed)
        choice[name] = {"threshold": best, "exact count": round(shares[best], 3),
                        f"exact count at {FIRST_TEST_MIN_SCORE}": round(exact_share(records, listed, FIRST_TEST_MIN_SCORE), 3),
                        "images missing": missing,
                        "found minus listed": {view: dict(sorted(c.items())) for view, c in
                                               sorted(count_table(records, listed, best).items())}}
    complete = [n for n in choice if choice[n]["images missing"] == 0] or list(choice)
    main = max(complete, key=lambda n: choice[n]["exact count"])
    if fixed_choice:
        main = fixed_choice["main detector"]
        if main not in complete:
            raise SystemExit(f"The pilot's main detector {main} has not been run on all {split} images.")
        print(f"Main detector and thresholds taken from the pilot ({pilot_file.name}).")
    print("Detectors (threshold chosen without answers: number of boxes = number of listed objects):")
    for name, c in choice.items():
        print(f"  {name:12} threshold {c['threshold']:.3f}  exact count {c['exact count']:.1%}"
              f"  (at {FIRST_TEST_MIN_SCORE}: {c[f'exact count at {FIRST_TEST_MIN_SCORE}']:.1%})"
              + (f"  MISSING {c['images missing']} images" if c["images missing"] else "")
              + ("   <- main" if name == main else ""))
        for view, row in c["found minus listed"].items():
            print(f"      {view:8} " + "  ".join(f"{b:+d}:{k}" for b, k in row.items()))

    # 2. the variants
    best = f"{main}, {MAIN_METHOD}, {MAIN_MAPPING} map"
    variants = {best: (main, MAIN_METHOD, MAIN_MAPPING)}
    for name in complete:
        for mapping in ["detector", "rft"]:
            variants.setdefault(f"{name}, fixed, {mapping} map", (name, "fixed", mapping))
    variants[f"{main}, known, detector map"] = (main, "known", "detector")
    out = {"split": split, "detectors": choice, "main detector": main, "best": best, "results": {}}
    for label, (name, method, mapping) in variants.items():
        records = detectors[name][0]
        result, pooled = evaluate(questions, maps, records, choice[name]["threshold"], method, mapping, scorer)
        out["results"][label] = result
        file = label.replace(", ", "_").replace(" ", "-")
        (RESULTS / f"report_{split}_{file}_questions.jsonl").write_text(
            "".join(json.dumps({k: p[k] for k in ["run", "i", "program", "points"]}, default=str) + "\n" for p in pooled),
            encoding="utf-8")

    print_report({"results": {k: {c: v[c] for c in list(RUNS) + ["Pooled"]} for k, v in out["results"].items()},
                  "best": best})
    print("\nLargest offset, scenes with a move vs without:")
    for label, result in out["results"].items():
        print(f"  {label:40} {result['largest offset']}")
    main_result = out["results"][best]
    wins = [main_result[r]["scores"]["Saved steps + program move"] > main_result[r]["scores"]["Single answer (baseline)"]
            for r in RUNS]
    out["go on"] = all(wins)
    print(f"\nMain variant ({best}) beats the single answer on {sum(wins)} of 3 test sets: "
          + ("GO ON" if all(wins) else "stop"))
    (RESULTS / f"report_{split}_detectors.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print("\nSaved", RESULTS / f"report_{split}_detectors.json")
