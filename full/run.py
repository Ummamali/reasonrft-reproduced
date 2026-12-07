"""Entry point, called by the notebook: python -m full.run STEP

  check    BEFORE the long steps: rebuild the pilot scores from the saved pilot files (a few minutes)
  detect   detector boxes on the test images (one worker per GPU)
  worker   one detection worker (started by detect)
  report   freeze the settings on the pilot, score the 800 test questions of each test set

Reason-RFT's boxes in the test starting images are made by `locate.run generate --split test` (see the notebook).
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np

from detect.settings import RESULTS as DETECT_RESULTS
from detect.settings import detections_file

from .settings import COMPARISONS, MAIN, METHODS, PILOT_EXPECTED, REFERENCE, RESULTS

KEY = "Saved steps + program move"


def detector_choice():
    r = json.loads((DETECT_RESULTS / "report_pilot_detectors.json").read_text(encoding="utf-8"))
    return r["main detector"], r["detectors"][r["main detector"]]["threshold"]


# ---------------------------------------------------------------- detection
def worker(part, parts):
    import torch
    from PIL import Image
    from detect.detect import KINDS, done, images
    from detect.settings import DETECTORS

    name = detector_choice()[0]
    todo = sorted(images("test").items())[part::parts]
    path = RESULTS / f"test_detections_{part}.jsonl"
    finished = done(path)
    todo = [(h, p) for h, p in todo if h not in finished]
    print(f"[part {part}] {len(todo)} test images to detect with {name}", flush=True)
    if not todo:
        return
    info = DETECTORS[name]
    detector = KINDS[info["kind"]](info["model"], "cuda" if torch.cuda.is_available() else "cpu")
    start = time.time()
    with path.open("a", encoding="utf-8") as f:
        for n, (h, image_path) in enumerate(todo, 1):
            image = Image.open(image_path).convert("RGB")
            w, hgt = image.size
            boxes, scores, labels = detector(image)
            boxes = [[round(b[0] * 1000 / w, 1), round(b[1] * 1000 / hgt, 1), round(b[2] * 1000 / w, 1),
                      round(b[3] * 1000 / hgt, 1)] for b in boxes]
            f.write(json.dumps({"hash": h, "image": str(image_path.relative_to(image_path.parents[1])),
                                "size": [w, hgt], "boxes": boxes, "scores": [round(s, 3) for s in scores],
                                "labels": labels}) + "\n")
            f.flush()
            if n % 100 == 0 or n == len(todo):
                print(f"[part {part}] {n}/{len(todo)} in {time.time() - start:.0f}s", flush=True)


def detect():
    import torch
    parts = max(torch.cuda.device_count(), 1)
    workers = [subprocess.Popen([sys.executable, "-m", "full.run", "worker", "--part", str(part), "--parts", str(parts)],
                                env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(part))) for part in range(parts)]
    codes = [w.wait() for w in workers]
    if any(codes):
        sys.exit(f"A detection worker failed: {codes}")


def all_records():
    """Pilot detections (detect/) plus this run's test detections: ({hash: record}, {file name: hash})."""
    from detect.report import read_detections
    records, hashes = read_detections(detections_file(detector_choice()[0]))
    for path in sorted(RESULTS.glob("test_detections_*.jsonl")):
        r, h = read_detections(path)
        records.update(r)
        hashes.update(h)
    return records, hashes


# ---------------------------------------------------------------- scoring
class Scoring:
    """The four methods on one split, with the same code as the pilot reports."""

    def __init__(self):
        from detect.report import pilot, rft_maps, rft_points
        from learned.model import load_model
        from learned.settings import RESULTS as LEARNED_RESULTS
        from locate.queries import file_hash
        from reason_rft.scoring import author_scorer
        self.records, hashes = all_records()
        self.threshold = detector_choice()[1]
        self.points = rft_points()
        self.image_hash = lambda path: hashes.get(path.name) or file_hash(path)
        self.pilot_questions = pilot("pilot", self.image_hash, self.points)[0]
        self.maps = rft_maps(self.pilot_questions)
        self.scorer = author_scorer("ST-ID")
        self.model, self.device = load_model(LEARNED_RESULTS)

    def questions(self, split):
        from detect.report import pilot
        return self.pilot_questions if split == "pilot" else pilot(split, self.image_hash, self.points)[0]

    def run(self, split):
        """{method: (result with settings chosen on halves of the split, per-question rows)}."""
        from colour.report import evaluate as colour_evaluate, floor_maps
        from detect.report import evaluate as detect_evaluate
        from learned.report import evaluate as learned_evaluate
        questions = self.questions(split)
        h = floor_maps(questions, self.maps, self.records, self.threshold)
        args = (self.records, self.threshold)
        out = {"Stronger detector": detect_evaluate(questions, self.maps, *args, "fixed", "detector", self.scorer)}
        result, pooled, missing = colour_evaluate(questions, h, *args, "pair", self.scorer)
        assert not missing, f"{missing} questions without both images"
        out["pair"] = (result, pooled)
        for name in ["learned", "learned add"]:
            out[name] = learned_evaluate(questions, h, *args, self.scorer, self.model, self.device,
                                         add=name == "learned add")
        return out


def freeze(pilot_rows, scorer):
    """{(run, steps): (direction vectors, move threshold)} chosen on all the pilot questions of each test set."""
    from locate.report import choose
    from locate.settings import RUNS
    return {(run, attributes): choose([p for p in pilot_rows if p["run"] == run], scorer, attributes)
            for run in RUNS for attributes in ["saved_steps", "gold_steps"]}


def apply_frozen(rows, frozen, scorer):
    """Replace every row's move with the one the frozen settings give; then score. Returns {run or Pooled: result}."""
    from locate import geometry as geo
    from locate.report import predicted_move, summarise
    from locate.settings import RUNS
    for p in rows:
        for attributes, key in [("saved_steps", "program"), ("gold_steps", "program_gold")]:
            centres, threshold = frozen[(p["run"], attributes)]
            move = predicted_move(p, "pred", centres, threshold)
            p[key] = list(move) if move else None
        centres = frozen[(p["run"], "saved_steps")][0]
        p["prior_direction"] = geo.direction(p["top"]["pred"][1]) if p["top"]["pred"] else None
        p["calibrated_direction"] = geo.direction(p["top"]["pred"][1], centres) if p["top"]["pred"] else None
    result = {run: summarise([p for p in rows if p["run"] == run], scorer, already_chosen=True) for run in RUNS}
    result["Pooled"] = summarise(rows, scorer, already_chosen=True)
    return result


def check():
    """Pilot scores as in the earlier reports, and the frozen-settings code run end to end on the pilot."""
    s = Scoring()
    for name, (result, rows) in s.run("pilot").items():
        got = result["Pooled"]["scores"][KEY]
        frozen = apply_frozen(rows, freeze(rows, s.scorer), s.scorer)["Pooled"]["scores"][KEY]
        ok = abs(got - PILOT_EXPECTED[name]) < 0.15
        print(f"{name:18} pilot {got:6.2f} (expected {PILOT_EXPECTED[name]}) {'OK' if ok else 'DIFFERS'}; "
              f"with settings chosen on the whole pilot {frozen:6.2f}", flush=True)
        if not ok:
            sys.exit("The pilot is not reproduced. Stop and look before the long steps.")


def report():
    from colour.report import compare
    from locate.report import print_report
    from locate.settings import RUNS
    s = Scoring()
    pilot_rows = {name: rows for name, (_, rows) in s.run("pilot").items()}
    test_rows = {name: rows for name, (_, rows) in s.run("test").items()}
    columns = list(RUNS) + ["Pooled"]
    out = {"split": "test", "main comparison": f"{MAIN} vs {REFERENCE}, pooled", "results": {}, "frozen": {},
           "comparisons": {}}
    for name in METHODS:
        frozen = freeze(pilot_rows[name], s.scorer)
        out["frozen"][name] = {run: frozen[(run, "saved_steps")][1] for run in RUNS}
        out["results"][name] = apply_frozen(test_rows[name], frozen, s.scorer)
    print_report({"results": out["results"], "best": MAIN})
    print("\nMove thresholds frozen from the pilot:", out["frozen"])

    print(f"\n{'':34}" + "".join(f"{c.replace('ST-2B-RFT-', ''):>20}" for c in columns))
    for name, against in COMPARISONS:
        row = {}
        for column in columns:
            mine = [p for p in test_rows[name] if column in ("Pooled", p["run"])]
            other = [p for p in test_rows["pair" if against == "single" else against] if column in ("Pooled", p["run"])]
            assert [(p["run"], p["i"]) for p in mine] == [(p["run"], p["i"]) for p in other]
            a = [p["points"]["method"] for p in mine]
            b = [p["points"]["single" if against == "single" else "method"] for p in other]
            row[column] = dict(compare(a, b), diff=round(100 * float(np.mean(a) - np.mean(b)), 2))
        out["comparisons"][f"{name} vs {against}"] = row
        print(f"{(name + ' vs ' + against)[:34]:34}" + "".join(
            f"{'%+.1f %d/%d p%.3f' % (c['diff'], c['better'], c['worse'], c['p']):>20}" for c in row.values()))
    main = out["comparisons"][f"{MAIN} vs {REFERENCE}"]["Pooled"]
    out["confirmed"] = bool(main["diff"] > 0 and main["p"] < 0.05)
    print(f"\nMAIN: {MAIN} vs {REFERENCE} over {len(test_rows[MAIN])} test questions: {main['diff']:+.2f}, "
          f"+{main['better']} -{main['worse']}, p {main['p']}: " + ("CONFIRMED" if out["confirmed"] else "not confirmed"))
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "report_test.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for name, rows in test_rows.items():
        (RESULTS / f"report_test_{name.replace(' ', '-')}_questions.jsonl").write_text(
            "".join(json.dumps({k: p.get(k) for k in ["run", "i", "program", "points", "dropped", "added"]},
                               default=str) + "\n" for p in rows), encoding="utf-8")
    print("Saved", RESULTS / "report_test.json")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["check", "detect", "worker", "report"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if o.step == "worker":
        worker(o.part, o.parts)
    else:
        {"check": check, "detect": detect, "report": report}[o.step]()


if __name__ == "__main__":
    main()
