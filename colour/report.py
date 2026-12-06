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

from .settings import MAIN, RESULTS, VARIANTS

REFERENCE = "Stronger detector"


def move_pair(start, final_image, final_boxes, h, colours):
    """(object id, offset, size) or None. start: {object id: box} in the starting image; colours: {object id: colour
    the object should have in the final image}. Final boxes are paired one to one with the numbered starting boxes;
    cost = distance on the floor (after mapping and removing the scene's median shift) / POSITION_SCALE + colour
    difference. Pairs costing more than the limit are dropped (a box missed in one image is not a move)."""
    ids = list(start)
    if not ids or not final_boxes:
        return None
    s = np.array([geo.foot(start[k]) for k in ids])
    f = geo.apply(h, np.array([geo.foot(b) for b in final_boxes]))
    if not np.all(np.isfinite(f)):
        return None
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
    kept = [(r, k) for r, k in zip(rows, cols) if c[r, k] < MAX_COST + 1]
    if not kept:
        return None
    r, k = max(kept, key=lambda x: np.linalg.norm(f[x[1]] - s[x[0]]))
    offset = f[k] - s[r]
    return ids[r], offset, float(np.linalg.norm(offset))


def floor_maps(questions, maps, records, threshold):
    """Stronger detector's mapping: Reason-RFT's mapping fitted again on the detector's boxes (DS-L and DS-R)."""
    out = {}
    for run, items in questions.items():
        out[run] = maps[run] if run in SAME_VIEW else refit_map(
            maps[run], [(objects_found(records[hs], threshold), objects_found(records[hf], threshold))
                        for _, _, hs, hf, _, _ in items])
    return out


def evaluate(questions, h, records, threshold, variant, scorer):
    result, pooled, missing = {}, [], 0
    for run, items in questions.items():
        per_q = []
        for q, objects, hs, hf, names, single in items:
            gold, own = steps(q["answer"]), steps(single)
            saved_steps = [x for x in own if x[0] != MOVE]
            gold_steps = [x for x in gold if x[0] != MOVE]
            top = {v: None for v in VERSIONS}
            if all(p.exists() for p in q["images"]):
                si, fi = pixels(q["images"][0]), pixels(q["images"][1])
                start = start_labels(objects, names["init"], boxes_found(records[hs], threshold), si)
                if variant == "pair":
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
                          "saved_steps": saved_steps, "gold_steps": gold_steps,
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
    for variant in VARIANTS:
        result, pooled, missing = evaluate(questions, h, records, threshold, variant, scorer)
        if missing:
            print(f"WARNING {variant}: {missing} questions without both images (no move for them)", flush=True)
        results[variant], per_question[variant] = result, pooled

    print_report({"results": {k: {c: v[c] for c in list(RUNS) + ["Pooled"]} for k, v in results.items()}, "best": MAIN})

    out = {"split": split, "detector": detector, "threshold": threshold, "main": MAIN, "reference": REFERENCE,
           "results": results, "comparisons": {}, "moves": {}}
    print(f"\n{'':34}" + "".join(f"{r.replace('ST-2B-RFT-', ''):>18}" for r in RUNS) + f"{'Pooled':>18}")
    for variant in VARIANTS:
        for against in ["single", REFERENCE]:
            row = {}
            for run in list(RUNS) + [None]:
                mine = [p for p in per_question[variant] if run in (None, p["run"])]
                other = [p for p in per_question[REFERENCE] if run in (None, p["run"])]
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

    main, reference = results[MAIN], results[REFERENCE]
    key = "Saved steps + program move"
    wins = [main[r]["scores"][key] > main[r]["scores"]["Single answer (baseline)"] and
            main[r]["scores"][key] > reference[r]["scores"][key] for r in RUNS]
    out["go on"] = all(wins)
    print(f"\nMain variant ({MAIN}) beats the single answer and {REFERENCE} on {sum(wins)} of 3 test sets: "
          + ("GO ON" if all(wins) else "stop"))
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"report_{split}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for name, pooled in per_question.items():
        file = name.lower().replace(" ", "-")
        (RESULTS / f"report_{split}_{file}_questions.jsonl").write_text(
            "".join(json.dumps({k: p.get(k) for k in ["run", "i", "program", "points"]}, default=str) + "\n"
                    for p in pooled), encoding="utf-8")
    print("Saved", RESULTS / f"report_{split}.json")
