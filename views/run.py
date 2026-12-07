"""Entry point, called by the notebook: python -m views.run STEP

  prepare   test data, learned/'s training images (centre view), and the TRANCE train samples (side views)
  detect    detector boxes on the TRANCE side-view images (one worker per GPU)
  worker    one detection worker (started by detect)
  train     centre crops (learned/) + side-view crops (TRANCE), the classifier, accuracy per view against learned/'s
  report    check Reason-RFT's attribute steps on the pilot; compare with pair and with learned/'s checker
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

from .settings import RESULTS, VIEWS


def accuracy_by_view(folder, xs, fs, ys, valid, views):
    """Held-out accuracy per view and attribute of the checker saved in `folder`."""
    from learned.model import accuracy, load_model, to_tensors
    import torch
    model, device = load_model(folder)
    x, f = to_tensors(xs, fs)
    out = {}
    for view in ["C"] + VIEWS:
        idx = np.where(valid & (views == view))[0]
        out[view] = {a: round(v, 4) for a, v in accuracy(
            model, x[idx], f[idx], {a: torch.from_numpy(v[idx]).long() for a, v in ys.items()}, device).items()}
        out[view]["crops"] = int(len(idx))
    return out


def train_step():
    from learned.data import local, read_train_detections, train_questions
    from learned.model import train, training_crops
    from learned.run import detector_choice
    from learned.settings import RESULTS as LEARNED_RESULTS
    from .data import read_detections, select, side_crops
    _, threshold = detector_choice()
    cx, cf, cy, cv = training_crops(train_questions(), read_train_detections(), threshold, local)
    sx, sf, sy, sv, views = side_crops(select(), read_detections(), threshold)
    xs, fs = np.concatenate([cx, sx]), np.concatenate([cf, sf])
    ys = {a: np.concatenate([cy[a], sy[a]]) for a in cy}
    valid = np.concatenate([cv, sv])
    views = np.concatenate([np.array(["C"] * len(cx)), views])
    print("Crops per view (train / held out):", {v: (int(((views == v) & ~valid).sum()), int(((views == v) & valid).sum()))
                                                  for v in ["C"] + VIEWS}, flush=True)
    train(xs, fs, ys, valid, folder=RESULTS)
    result = {"all views (this run)": accuracy_by_view(RESULTS, xs, fs, ys, valid, views),
              "centre only (learned/)": accuracy_by_view(LEARNED_RESULTS, xs, fs, ys, valid, views)}
    for name, r in result.items():
        print(f"\nHeld-out accuracy, {name}:")
        for view, row in r.items():
            print(f"  {view}: " + ", ".join(f"{a} {v:.1%}" for a, v in row.items() if a != "crops")
                  + f" ({row['crops']} crops)")
    (RESULTS / "accuracy_by_view.json").write_text(json.dumps(result, indent=1), encoding="utf-8")


def report_step():
    from colour.report import compare
    from learned.report import report
    from learned.settings import RESULTS as LEARNED_RESULTS
    from locate.settings import RUNS
    out, per_question = report("pilot", results_dir=RESULTS)
    old = [json.loads(line) for line in
           (LEARNED_RESULTS / "report_pilot_learned_questions.jsonl").read_text(encoding="utf-8").splitlines()]
    new = per_question["learned"]
    assert [(p["run"], p["i"]) for p in new] == [(p["run"], p["i"]) for p in old]
    row = {}
    for run in list(RUNS) + [None]:
        a = [p["points"]["method"] for p in new if run in (None, p["run"])]
        b = [p["points"]["method"] for p in old if run in (None, p["run"])]
        row[run or "Pooled"] = dict(compare(a, b), new=round(100 * np.mean(a), 2), old=round(100 * np.mean(b), 2))
    print("\nlearned, all views vs learned, centre only (learned/):")
    for k, c in row.items():
        print(f"  {k:16} {c['new']:6.2f} vs {c['old']:6.2f}  +{c['better']} -{c['worse']}  p {c['p']:.3f}")
    acc = json.loads((RESULTS / "accuracy_by_view.json").read_text(encoding="utf-8"))
    mean = {name: np.mean([r[v][a] for v in VIEWS for a in r[v] if a != "crops"]) for name, r in acc.items()}
    helped = mean["all views (this run)"] > mean["centre only (learned/)"]
    out["vs learned, centre only"] = row
    out["side-view accuracy helped"] = bool(helped)
    out["go on (both rules)"] = bool(out["go on"] and helped)
    print(f"\nSide-view held-out accuracy (mean over L, R and attributes): all views {mean['all views (this run)']:.1%}"
          f" vs centre only {mean['centre only (learned/)']:.1%}")
    print("GO ON" if out["go on (both rules)"] else "stop",
          f"(rule 1, as in learned/: {out['go on']}; rule 2, side views read better: {helped})")
    (RESULTS / "report_pilot.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "detect", "worker", "train", "report"])
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    from .data import detect, read_detections, select
    if o.step == "prepare":
        from learned.data import fetch, train_questions
        from reason_rft.download import prepare
        prepare(["core"])
        fetch(train_questions())
        select()
    elif o.step == "detect":
        import torch
        parts = max(torch.cuda.device_count(), 1)
        workers = []
        for part in range(parts):
            env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(part))
            workers.append(subprocess.Popen([sys.executable, "-m", "views.run", "worker", "--part", str(part),
                                             "--parts", str(parts)], env=env))
        codes = [w.wait() for w in workers]
        if any(codes):
            sys.exit(f"A detection worker failed: {codes}")
        print("TRANCE detections:", len(read_detections()), flush=True)
    elif o.step == "worker":
        from learned.run import detector_choice
        detect(select(), o.part, o.parts, detector_choice()[0])
    elif o.step == "train":
        train_step()
    else:
        report_step()


if __name__ == "__main__":
    main()
