"""Check Reason-RFT's attribute steps with the trained classifier, and score against Colour-matched objects (pair)."""
import json

import numpy as np

from colour.report import compare, evaluate as colour_evaluate, floor_maps, move_breakdown, move_pair, pair_objects
from detect.report import pilot, read_detections, rft_maps, rft_points
from detect.settings import RESULTS as DETECT_RESULTS
from detect.settings import detections_file
from locate.queries import VERSIONS, apply_steps, file_hash, steps
from locate.report import MOVE, print_report, score_set, summarise
from locate.settings import RUNS
from mark.draw import boxes_found, pixels, start_labels
from reason_rft.scoring import author_scorer

from .model import crop, load_model, predict, to_tensors
from .settings import ATTRIBUTES, CONF_ADD, CONF_DROP, FUNCTION, MAIN, RESULTS, START_AGREE, VARIANTS

ATTRIBUTE_OF = {f: a for a, f in FUNCTION.items()}


def classify(model, device, image, boxes):
    """{object id: {attribute: probabilities}} for the boxes {object id: box} of one image."""
    if not boxes:
        return {}
    ids = list(boxes)
    xs, fs = zip(*(crop(image, boxes[k]) for k in ids))
    probs = predict(model, *to_tensors(np.stack(xs), np.stack(fs)), device)
    return {k: {a: probs[a][n] for a in ATTRIBUTES} for n, k in enumerate(ids)}


def checked_steps(saved_steps, objects, seen_start, seen_final, add, has_move):
    """Saved attribute steps after the classifier's check: (kept steps, dropped, added)."""
    kept, dropped = [], []
    for step in saved_steps:
        function, k, value = step
        a = ATTRIBUTE_OF.get(function)
        drop = False
        if a and k in seen_final and k in objects and objects[k][a] in ATTRIBUTES[a]:
            drop = seen_final[k][a][ATTRIBUTES[a].index(objects[k][a])] >= CONF_DROP
        (dropped if drop else kept).append(step)
    added = []
    if add:
        covered = {(ATTRIBUTE_OF.get(f), k) for f, k, v in saved_steps}
        found = []
        for k, probs in seen_final.items():
            if k not in objects or k not in seen_start:
                continue
            for a, values in ATTRIBUTES.items():
                old = objects[k][a]
                if (a, k) in covered or old not in values:
                    continue
                best = int(np.argmax(probs[a]))
                if (values[best] != old and probs[a][best] >= CONF_ADD
                        and seen_start[k][a][values.index(old)] >= START_AGREE):
                    found.append((float(probs[a][best]), (FUNCTION[a], k, values[best])))
        room = 4 - len(kept) - (1 if has_move else 0)
        added = [s for _, s in sorted(found, reverse=True)[:max(room, 0)]]
    return kept + added, dropped, added


def evaluate(questions, h, records, threshold, scorer, model, device, add):
    result, pooled = {}, []
    for run, items in questions.items():
        per_q = []
        for q, objects, hs, hf, names, single in items:
            gold, own = steps(q["answer"]), steps(single)
            saved_steps = [x for x in own if x[0] != MOVE]
            gold_steps = [x for x in gold if x[0] != MOVE]
            si, fi = pixels(q["images"][0]), pixels(q["images"][1])
            start = start_labels(objects, names["init"], boxes_found(records[hs], threshold), si)
            final_boxes = boxes_found(records[hf], threshold)
            after = {"orig": objects, "pred": apply_steps(objects, saved_steps), "gold": apply_steps(objects, gold_steps)}
            top = {v: move_pair(start, fi, final_boxes, h[run], {k: o["color"] for k, o in after[v].items()})
                   for v in VERSIONS}
            pairs = pair_objects(start, fi, final_boxes, h[run], {})  # by floor position only (no bias to the steps)
            seen_start = classify(model, device, si, {k: start[k] for k in pairs})
            seen_final = classify(model, device, fi, {k: v[0] for k, v in pairs.items()})
            new_steps, dropped, added = checked_steps(saved_steps, objects, seen_start, seen_final, add,
                                                      has_move=bool(top["pred"]))
            per_q.append({"run": run, "i": q["i"], "answer": q["answer"], "single": single,
                          "saved_steps": new_steps, "gold_steps": gold_steps, "dropped": dropped, "added": added,
                          "moves": {k: v for f, k, v in gold if f == MOVE},
                          "objects": len(objects), "located": len(objects), "top": top,
                          "start_seen": {k: {a: ATTRIBUTES[a][int(np.argmax(p))] for a, p in v.items()}
                                         for k, v in seen_start.items()}})
        result[run] = score_set(per_q, scorer)
        pooled += per_q
    result["Pooled"] = summarise(pooled, scorer, already_chosen=True)
    return result, pooled


def step_breakdown(pooled):
    """Dropped steps (right to drop / real change dropped) and added steps (right / wrong), by step type."""
    out = {}
    for p in pooled:
        gold = set(steps(p["answer"]))
        gold_keys = {(f, k) for f, k, v in gold}
        for f, k, v in p["dropped"]:
            row = out.setdefault(f, {"dropped, right": 0, "dropped, real change": 0, "added, right": 0, "added, wrong": 0})
            row["dropped, real change" if (f, k) in gold_keys else "dropped, right"] += 1
        for f, k, v in p["added"]:
            row = out.setdefault(f, {"dropped, right": 0, "dropped, real change": 0, "added, right": 0, "added, wrong": 0})
            row["added, right" if (f, k, v) in gold else "added, wrong"] += 1
    return out


def start_accuracy(pooled, questions):
    """Classifier against the LISTED attributes in the starting images (no answers needed): does it read test objects?"""
    listed = {(run, q["i"]): objects for run, items in questions.items() for q, objects, *_ in items}
    hits = {a: [0, 0] for a in ATTRIBUTES}
    for p in pooled:
        objects = listed[(p["run"], p["i"])]
        for k, seen in p["start_seen"].items():
            for a, v in seen.items():
                hits[a][0] += v == objects[k][a]
                hits[a][1] += 1
    return {a: round(h / max(n, 1), 4) for a, (h, n) in hits.items()}


def report(split, results_dir=None, model_dir=None):
    """Write the report to results_dir (default RESULTS) with the classifier saved in model_dir (default results_dir)."""
    out_dir = results_dir or RESULTS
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
    model, device = load_model(model_dir or out_dir)

    results, per_question = {}, {}
    results["pair"], per_question["pair"], _ = colour_evaluate(questions, h, records, threshold, "pair", scorer)
    for variant in VARIANTS:
        results[variant], per_question[variant] = evaluate(questions, h, records, threshold, scorer, model, device,
                                                           add=variant == "learned add")
    print_report({"results": {k: {c: v[c] for c in list(RUNS) + ["Pooled"]} for k, v in results.items()}, "best": MAIN})

    out = {"split": split, "main": MAIN, "results": results, "comparisons": {}, "steps": {}, "moves": {},
           "classifier on test starting objects (listed attributes)": start_accuracy(per_question[MAIN], questions)}
    print("\nClassifier on the test starting objects (against the listed attributes, no answers):",
          out["classifier on test starting objects (listed attributes)"])
    key = "Saved steps + program move"
    print(f"\n{'':30}" + "".join(f"{r.replace('ST-2B-RFT-', ''):>18}" for r in RUNS) + f"{'Pooled':>18}")
    for variant in VARIANTS:
        row = {}
        for run in list(RUNS) + [None]:
            mine = [p for p in per_question[variant] if run in (None, p["run"])]
            other = [p for p in per_question["pair"] if run in (None, p["run"])]
            assert [p["i"] for p in mine] == [p["i"] for p in other]
            row[run or "Pooled"] = compare([p["points"]["method"] for p in mine], [p["points"]["method"] for p in other])
        out["comparisons"][f"{variant} vs pair"] = row
        print(f"{(variant + ' vs pair +/-/p'):30}" + "".join(
            f"{'%d/%d/%.3f' % (c['better'], c['worse'], c['p']):>18}" for c in row.values()))
        out["steps"][variant] = {run: step_breakdown([p for p in per_question[variant] if p["run"] == run]) for run in RUNS}
        out["steps"][variant]["Pooled"] = step_breakdown(per_question[variant])
        out["moves"][variant] = move_breakdown(per_question[variant])
        print(f"  steps changed by {variant}:", out["steps"][variant]["Pooled"])

    main, pair = results[MAIN], results["pair"]
    d = {r: main[r]["scores"][key] - pair[r]["scores"][key] for r in list(RUNS) + ["Pooled"]}
    out["go on"] = d["Pooled"] > 0 and d["ST-2B-RFT-DSL"] > 0 and d["ST-2B-RFT-DSR"] > 0 and d["ST-2B-RFT-ID"] >= 0
    print(f"\nLearned attribute checker ({MAIN}) vs pair: " + ", ".join(f"{r[-6:]} {v:+.2f}" for r, v in d.items())
          + (" GO ON" if out["go on"] else " stop") + " (better overall and on DS-L and DS-R, not worse on ID)")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"report_{split}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for name, pooled in per_question.items():
        (out_dir / f"report_{split}_{name.replace(' ', '-')}_questions.jsonl").write_text(
            "".join(json.dumps({k: p.get(k) for k in ["run", "i", "program", "points", "dropped", "added"]},
                               default=str) + "\n" for p in pooled), encoding="utf-8")
    print("Saved", out_dir / f"report_{split}.json")
    return out, per_question
