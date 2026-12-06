"""Score the colour-matched moves against the single answer and against Stronger detector (detect/).

Uses detect/'s saved boxes (main detector and threshold of its pilot report), the test images (for colours), Reason-RFT's
boxes of locate/ (only a weak position hint for naming, and the first floor mapping), and the saved single answers.
Move threshold and direction vectors: chosen on one half of the pilot, scored on the other, as in locate/ and detect/.
"""
import json

import numpy as np
from scipy.optimize import linear_sum_assignment

from detect.report import evaluate as detect_evaluate
from detect.report import move_fixed, objects_found, pilot, read_detections, refit_map, rft_maps, rft_points
from detect.settings import RESULTS as DETECT_RESULTS
from detect.settings import detections_file
from improvement.report import sign_test
from locate import geometry as geo
from locate.queries import VERSIONS, apply_steps, file_hash, steps
from locate.report import MOVE, print_report, score_set, summarise
from locate.settings import RUNS, SAME_VIEW
from mark.draw import PALETTE, boxes_found, color_distance, color_of, pixels, start_labels
from mark.settings import MAX_COST, POSITION_SCALE
from reason_rft.scoring import author_scorer

from .settings import (ALIGN_MAIN, ALIGN_MIN_OTHERS, CHECK_MAIN, MAIN, RESULTS, ROBUST_MAIN, ROBUST_MIN_KEPT,
                       ROBUST_MIN_PAIRS, ROBUST_TRIM, VARIANTS)

REFERENCE = "Stronger detector"


def pair_objects(start, final_image, final_boxes, h, colours):
    """{object id: (final box, offset on the floor)}. start: {object id: box} in the starting image; colours: {object id:
    colour the object should have in the final image}. Final boxes are paired one to one with the numbered starting
    boxes; cost = distance on the floor (after mapping and removing the scene's median shift) / POSITION_SCALE + colour
    difference. Pairs costing more than the limit are dropped (a box missed in one image is not a move)."""
    ids = list(start)
    if not ids or not final_boxes:
        return {}
    s = np.array([geo.foot(start[k]) for k in ids])
    f = geo.apply(h, np.array([geo.foot(b) for b in final_boxes]))
    if not np.all(np.isfinite(f)):
        return {}
    seen = [color_of(final_image, b) for b in final_boxes]
    colour = np.array([[color_distance(PALETTE[colours[k]], c) if colours.get(k) in PALETTE else 0.0 for c in seen]
                       for k in ids])

    def costs(f):
        return np.linalg.norm(s[:, None] - f[None], axis=2) / POSITION_SCALE + colour

    rows, cols = linear_sum_assignment(costs(f))
    if len(rows) >= 4:  # remove the scene's median shift, then pair again
        f = f - np.median(f[cols] - s[rows], axis=0)
        rows, cols = linear_sum_assignment(costs(f))
    c = costs(f)
    return {ids[r]: (final_boxes[k], f[k] - s[r]) for r, k in zip(rows, cols) if c[r, k] < MAX_COST + 1}


def move_pair(start, final_image, final_boxes, h, colours):
    """(object id, offset, size) or None: the paired object with the largest offset."""
    pairs = pair_objects(start, final_image, final_boxes, h, colours)
    if not pairs:
        return None
    k = max(pairs, key=lambda k: np.linalg.norm(pairs[k][1]))
    return k, pairs[k][1], float(np.linalg.norm(pairs[k][1]))


def move_aligned(start, final_image, final_boxes, h, colours):
    """(object id, offset, size) or None. Pairs as in move_pair; each object's offset is measured after a correction
    fitted on the OTHER pairs of the scene (leave one out): an affine map from the mapped final positions to the starting
    positions if there are ALIGN_MIN_OTHERS or more other pairs, else only their median shift. The moved object cannot
    distort its own fit, and the camera error shared by the scene cancels out."""
    pairs = pair_objects(start, final_image, final_boxes, h, colours)
    if not pairs:
        return None
    ids = list(pairs)
    s = np.array([geo.foot(start[k]) for k in ids])
    f = geo.apply(h, np.array([geo.foot(pairs[k][0]) for k in ids]))
    offsets = {}
    for j, k in enumerate(ids):
        others = [i for i in range(len(ids)) if i != j]
        if len(others) >= ALIGN_MIN_OTHERS:
            a = np.c_[f[others], np.ones(len(others))]
            m, *_ = np.linalg.lstsq(a, s[others], rcond=None)  # 3x2 affine map
            predicted = np.r_[f[j], 1.0] @ m
        elif others:
            predicted = f[j] - np.median(f[others] - s[others], axis=0)
        else:
            predicted = f[j]
        offsets[k] = predicted - s[j]
    k = max(offsets, key=lambda k: np.linalg.norm(offsets[k]))
    return k, offsets[k], float(np.linalg.norm(offsets[k]))


def similarity_fit(f, s):
    """Complex numbers a, b with s ~ a * f + b (scale, rotation, shift), least squares."""
    zf, zs = f[:, 0] + 1j * f[:, 1], s[:, 0] + 1j * s[:, 1]
    (a, b), *_ = np.linalg.lstsq(np.c_[zf, np.ones(len(zf))], zs, rcond=None)
    return a, b


def move_robust(start, final_image, final_boxes, h, colours):
    """(object id, offset, size) or None. Pairs as in move_pair. One similarity correction per scene, trimmed: fitted on
    all pairs, then the pair with the largest leftover is dropped and the fit repeated, ROBUST_TRIM times at most, with
    at least ROBUST_MIN_KEPT pairs kept. Offsets are measured against the last fit. With fewer than ROBUST_MIN_PAIRS
    pairs, only the median shift is removed (as in move_pair)."""
    pairs = pair_objects(start, final_image, final_boxes, h, colours)
    if not pairs:
        return None
    ids = list(pairs)
    s = np.array([geo.foot(start[k]) for k in ids])
    f = geo.apply(h, np.array([geo.foot(pairs[k][0]) for k in ids]))
    if len(ids) >= ROBUST_MIN_PAIRS:
        kept = list(range(len(ids)))
        a, b = similarity_fit(f[kept], s[kept])
        for _ in range(ROBUST_TRIM):
            if len(kept) <= ROBUST_MIN_KEPT:
                break
            z = a * (f[:, 0] + 1j * f[:, 1]) + b
            left = np.abs(z - (s[:, 0] + 1j * s[:, 1]))
            kept.remove(max(kept, key=lambda i: left[i]))
            a, b = similarity_fit(f[kept], s[kept])
        z = a * (f[:, 0] + 1j * f[:, 1]) + b
        predicted = np.c_[z.real, z.imag]
    else:
        predicted = f - np.median(f - s, axis=0)
    offsets = predicted - s
    j = int(np.argmax(np.linalg.norm(offsets, axis=1)))
    return ids[j], offsets[j], float(np.linalg.norm(offsets[j]))


def height(box):
    return max(box[3] - box[1], 1.0)


def size_heights(questions, records, threshold):
    """{size: median box height (0-1000 units)} of the numbered objects in the starting images. No answers used."""
    found = {}
    for items in questions.values():
        for q, objects, hs, hf, names, single in items:
            if q["images"][0].exists():
                start = start_labels(objects, names["init"], boxes_found(records[hs], threshold), pixels(q["images"][0]))
                for k, box in start.items():
                    found.setdefault(objects[k]["size"], []).append(height(box))
    return {size: float(np.median(v)) for size, v in found.items()}


def check_steps(saved_steps, objects, start, pairs, final_image, sizes, kinds):
    """Saved attribute steps without the ones the images contradict (steps are only dropped, never added).
    colour: change_color(k, new) is dropped if the paired final box looks more like the listed colour than the new one.
    size:   change_size(k, new) is dropped if k's final/starting box height, relative to the scene's median ratio, is
            closer to no change than to the change the step says (log scale, size heights from size_heights). The
            object with the largest offset (the move) is not checked: its distance to the camera changed."""
    moved = max(pairs, key=lambda k: np.linalg.norm(pairs[k][1])) if pairs else None
    ratios = {k: np.log(height(pairs[k][0]) / height(start[k])) for k in pairs if k in start}
    others = [v for k, v in ratios.items() if k != moved]
    scene = float(np.median(others)) if len(others) >= 2 else 0.0
    kept, dropped = [], []
    for step in saved_steps:
        function, k, value = step
        drop = False
        if k in pairs and k in objects:
            if "colour" in kinds and function == "change_color" and value in PALETTE:
                seen = color_of(final_image, pairs[k][0])
                old = objects[k]["color"]
                drop = old in PALETTE and color_distance(PALETTE[old], seen) < color_distance(PALETTE[value], seen)
            if "size" in kinds and function == "change_size" and k != moved and k in ratios:
                old = objects[k]["size"]
                if old in sizes and value in sizes and old != value:
                    expected = np.log(sizes[value] / sizes[old])
                    observed = ratios[k] - scene
                    drop = abs(observed) < abs(observed - expected)
        (dropped if drop else kept).append(step)
    return kept, dropped


def floor_maps(questions, maps, records, threshold):
    """Stronger detector's mapping: Reason-RFT's mapping fitted again on the detector's boxes (DS-L and DS-R)."""
    out = {}
    for run, items in questions.items():
        out[run] = maps[run] if run in SAME_VIEW else refit_map(
            maps[run], [(objects_found(records[hs], threshold), objects_found(records[hf], threshold))
                        for _, _, hs, hf, _, _ in items])
    return out


CHECKS = {"check": ("colour", "size"), "check colour": ("colour",), "check size": ("size",)}


def evaluate(questions, h, records, threshold, variant, scorer, sizes=None):
    result, pooled, missing = {}, [], 0
    for run, items in questions.items():
        per_q = []
        for q, objects, hs, hf, names, single in items:
            gold, own = steps(q["answer"]), steps(single)
            saved_steps = [x for x in own if x[0] != MOVE]
            gold_steps = [x for x in gold if x[0] != MOVE]
            top = {v: None for v in VERSIONS}
            dropped = []
            if all(p.exists() for p in q["images"]):
                si, fi = pixels(q["images"][0]), pixels(q["images"][1])
                start = start_labels(objects, names["init"], boxes_found(records[hs], threshold), si)
                if variant in CHECKS:  # moves of pair, attribute steps checked
                    final_boxes = boxes_found(records[hf], threshold)
                    after = {"orig": objects, "pred": apply_steps(objects, saved_steps), "gold": apply_steps(objects, gold_steps)}
                    for v in VERSIONS:
                        top[v] = move_pair(start, fi, final_boxes, h[run], {k: o["color"] for k, o in after[v].items()})
                    # pairs for the check by floor position only: the colours of the saved steps would bias it to agree
                    pairs = pair_objects(start, fi, final_boxes, h[run], {})
                    saved_steps, dropped = check_steps(saved_steps, objects, start, pairs, fi, sizes, CHECKS[variant])
                elif variant == "robust":
                    after = {"orig": objects, "pred": apply_steps(objects, saved_steps), "gold": apply_steps(objects, gold_steps)}
                    for v in VERSIONS:
                        top[v] = move_robust(start, fi, boxes_found(records[hf], threshold), h[run],
                                             {k: o["color"] for k, o in after[v].items()})
                elif variant == "align":
                    after = {"orig": objects, "pred": apply_steps(objects, saved_steps), "gold": apply_steps(objects, gold_steps)}
                    for v in VERSIONS:
                        top[v] = move_aligned(start, fi, boxes_found(records[hf], threshold), h[run],
                                              {k: o["color"] for k, o in after[v].items()})
                elif variant == "pair":
                    after = {"orig": objects, "pred": apply_steps(objects, saved_steps), "gold": apply_steps(objects, gold_steps)}
                    for v in VERSIONS:
                        top[v] = move_pair(start, fi, boxes_found(records[hf], threshold), h[run],
                                           {k: o["color"] for k, o in after[v].items()})
                else:  # rename
                    found = move_fixed(objects_found(records[hs], threshold), objects_found(records[hf], threshold),
                                       h[run], {k: np.array(geo.foot(b)) for k, b in start.items()})
                    top = {v: found for v in VERSIONS}
            else:
                missing += 1
            per_q.append({"run": run, "i": q["i"], "answer": q["answer"], "single": single,
                          "saved_steps": saved_steps, "gold_steps": gold_steps, "dropped": dropped,
                          "moves": {k: v for f, k, v in gold if f == MOVE},
                          "objects": len(objects), "located": len(objects), "top": top})
        result[run] = score_set(per_q, scorer)
        pooled += per_q
    result["Pooled"] = summarise(pooled, scorer, already_chosen=True)
    return result, pooled, missing


def compare(a, b):
    better = sum(x > y + 1e-9 for x, y in zip(a, b))
    worse = sum(x < y - 1e-9 for x, y in zip(a, b))
    return {"better": better, "worse": worse, "p": round(sign_test(better, worse), 4)}


def drop_breakdown(pooled):
    """Dropped attribute steps: right to drop (not in the truth) or wrong (a real change), by step type."""
    out = {}
    for p in pooled:
        gold = {(f, k) for f, k, v in steps(p["answer"])}
        for f, k, v in p.get("dropped", []):
            row = out.setdefault(f, {"right to drop": 0, "real change dropped": 0})
            row["real change dropped" if (f, k) in gold else "right to drop"] += 1
    return out


def move_breakdown(pooled):
    """How the moves come out: exact, wrong object, wrong direction, missed, and moves added where there is none."""
    out = {"exact": 0, "right object, wrong direction": 0, "wrong object": 0, "missed": 0, "added where there is none": 0}
    for p in pooled:
        prog = p["program"]
        if not p["moves"]:
            out["added where there is none"] += bool(prog)
        elif not prog:
            out["missed"] += 1
        elif prog[1] not in p["moves"]:
            out["wrong object"] += 1
        elif p["moves"][prog[1]] == prog[2]:
            out["exact"] += 1
        else:
            out["right object, wrong direction"] += 1
    return out


def report(split):
    detector_report = json.loads((DETECT_RESULTS / "report_pilot_detectors.json").read_text(encoding="utf-8"))
    detector = detector_report["main detector"]
    threshold = detector_report["detectors"][detector]["threshold"]
    records, hashes = read_detections(detections_file(detector))

    def image_hash(path):
        return hashes.get(path.name) or file_hash(path)

    points = rft_points()
    questions, _ = pilot(split, image_hash, points)
    maps = rft_maps(questions if split == "pilot" else pilot("pilot", image_hash, points)[0])
    h = floor_maps(questions, maps, records, threshold)
    scorer = author_scorer("ST-ID")
    print(f"Detector {detector}, threshold {threshold} (from {DETECT_RESULTS.name}/report_pilot_detectors.json)", flush=True)

    results, per_question = {}, {}
    ref, ref_pooled = detect_evaluate(questions, maps, records, threshold, "fixed", "detector", scorer)
    results[REFERENCE] = ref
    per_question[REFERENCE] = ref_pooled
    sizes = size_heights(questions, records, threshold)
    print("Median box height of the numbered starting objects by size (no answers used):",
          {k: round(v, 1) for k, v in sorted(sizes.items())}, flush=True)
    for variant in VARIANTS:
        result, pooled, missing = evaluate(questions, h, records, threshold, variant, scorer, sizes)
        if missing:
            print(f"WARNING {variant}: {missing} questions without both images (no move for them)", flush=True)
        results[variant], per_question[variant] = result, pooled

    print_report({"results": {k: {c: v[c] for c in list(RUNS) + ["Pooled"]} for k, v in results.items()}, "best": MAIN})

    out = {"split": split, "detector": detector, "threshold": threshold, "main": MAIN, "reference": REFERENCE,
           "size heights": sizes, "results": results, "comparisons": {}, "moves": {}, "dropped steps": {}}
    print(f"\n{'':34}" + "".join(f"{r.replace('ST-2B-RFT-', ''):>18}" for r in RUNS) + f"{'Pooled':>18}")
    for variant in VARIANTS:
        for against in ["single", REFERENCE] + (["pair"] if variant in CHECKS or variant in (ALIGN_MAIN, ROBUST_MAIN) else []):
            row = {}
            for run in list(RUNS) + [None]:
                mine = [p for p in per_question[variant] if run in (None, p["run"])]
                other = [p for p in per_question[REFERENCE if against == "single" else against] if run in (None, p["run"])]
                assert [p["i"] for p in mine] == [p["i"] for p in other]
                a = [p["points"]["method"] for p in mine]
                b = [p["points"]["single"] for p in mine] if against == "single" else [p["points"]["method"] for p in other]
                row[run or "Pooled"] = compare(a, b)
            out["comparisons"][f"{variant} vs {against}"] = row
            print(f"{(variant + ' vs ' + against + ' +/-/p')[:34]:34}" + "".join(
                f"{'%d/%d/%.3f' % (c['better'], c['worse'], c['p']):>18}" for c in row.values()))
    print("\nMoves (all test sets):")
    for name, pooled in per_question.items():
        out["moves"][name] = {run: move_breakdown([p for p in pooled if p["run"] == run]) for run in RUNS}
        out["moves"][name]["Pooled"] = move_breakdown(pooled)
        print(f"  {name:18}", out["moves"][name]["Pooled"])
    print("\nAttribute steps dropped by the checks (all test sets):")
    for name in CHECKS:
        if name in per_question:
            out["dropped steps"][name] = {run: drop_breakdown([p for p in per_question[name] if p["run"] == run])
                                          for run in RUNS}
            out["dropped steps"][name]["Pooled"] = drop_breakdown(per_question[name])
            print(f"  {name:14}", out["dropped steps"][name]["Pooled"])

    main, reference = results[MAIN], results[REFERENCE]
    key = "Saved steps + program move"
    wins = [main[r]["scores"][key] > main[r]["scores"]["Single answer (baseline)"] and
            main[r]["scores"][key] > reference[r]["scores"][key] for r in RUNS]
    out["go on"] = all(wins)
    print(f"\nMain variant ({MAIN}) beats the single answer and {REFERENCE} on {sum(wins)} of 3 test sets: "
          + ("GO ON" if all(wins) else "stop"))
    if ALIGN_MAIN in results:
        a, pr = results[ALIGN_MAIN], results[MAIN]
        d = {r: a[r]["scores"][key] - pr[r]["scores"][key] for r in list(RUNS) + ["Pooled"]}
        out["align go on"] = d["Pooled"] > 0 and d["ST-2B-RFT-DSL"] > 0 and d["ST-2B-RFT-DSR"] > 0 and d["ST-2B-RFT-ID"] >= 0
        print(f"Per-scene alignment ({ALIGN_MAIN}) vs {MAIN}: " + ", ".join(f"{r[-6:]} {v:+.2f}" for r, v in d.items())
              + (" GO ON" if out["align go on"] else " stop") + " (better overall and on DS-L and DS-R, not worse on ID)")
    if ROBUST_MAIN in results:
        a, pr = results[ROBUST_MAIN], results[MAIN]
        d = {r: a[r]["scores"][key] - pr[r]["scores"][key] for r in list(RUNS) + ["Pooled"]}
        out["robust go on"] = d["Pooled"] > 0 and d["ST-2B-RFT-DSL"] > 0 and d["ST-2B-RFT-DSR"] > 0 and d["ST-2B-RFT-ID"] >= 0
        print(f"Robust per-scene alignment ({ROBUST_MAIN}) vs {MAIN}: " + ", ".join(f"{r[-6:]} {v:+.2f}" for r, v in d.items())
              + (" GO ON" if out["robust go on"] else " stop") + " (better overall and on DS-L and DS-R, not worse on ID)")
    if CHECK_MAIN in results:
        c, pr = results[CHECK_MAIN], results[MAIN]
        ok = {r: c[r]["scores"][key] - pr[r]["scores"][key] for r in RUNS}
        out["check go on"] = ok["ST-2B-RFT-DSL"] > 0 and ok["ST-2B-RFT-DSR"] > 0 and ok["ST-2B-RFT-ID"] >= 0
        print(f"Check attribute steps ({CHECK_MAIN}) vs {MAIN}: " + ", ".join(f"{r[-3:]} {d:+.2f}" for r, d in ok.items())
              + (" GO ON" if out["check go on"] else " stop") + " (better on DS-L and DS-R, not worse on ID)")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"report_{split}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for name, pooled in per_question.items():
        file = name.lower().replace(" ", "-")
        (RESULTS / f"report_{split}_{file}_questions.jsonl").write_text(
            "".join(json.dumps({k: p.get(k) for k in ["run", "i", "program", "points", "dropped"]}, default=str) + "\n"
                    for p in pooled), encoding="utf-8")
    print("Saved", RESULTS / f"report_{split}.json")
