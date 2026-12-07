"""TRANCE train samples with side-view final images, detector boxes on them, and labelled crops."""
import json
import re
import time
from functools import lru_cache

from .settings import EVERY, RESULTS, SAMPLES, TRAIN_SPLIT, TRANCE_ROOTS, VALID_EVERY, VIEWS

SAMPLES_FILE = "trance_samples.jsonl"


@lru_cache(None)
def trance_root():
    """The folder holding TRANCE's data.jsonl and image/ (the attached Kaggle dataset)."""
    for base in TRANCE_ROOTS:
        if not base.exists():
            continue
        for depth in range(5):  # shallow search only: image/ holds about 2 million files
            for path in sorted(base.glob("*/" * depth + "data.jsonl")):
                if (path.parent / "image").is_dir():
                    return path.parent
    raise SystemExit("TRANCE not found: attach the Kaggle dataset silverhugh/trance as an input (+ Add Input).")


def image_path(name):
    return trance_root() / "image" / name


def reason_rft_scenes():
    """TRANCE sample ids (img_<idx>) of every image in Reason-RFT's Spatial Transformation files, test and training."""
    from huggingface_hub import hf_hub_download
    from learned.settings import DATASET, TRAIN_IMAGES, TRAIN_JSON
    from reason_rft.config import CORE, DATA
    names = []
    for info in CORE.values():
        if info["task"] == "ST":
            names += [n for row in json.loads((DATA / "test_jsons" / info["file"]).read_text(encoding="utf-8"))
                      for n in (row["image"] if isinstance(row["image"], list) else [row["image"]])]
    path = hf_hub_download(DATASET, TRAIN_JSON, repo_type="dataset", local_dir=TRAIN_IMAGES.parent / "train_jsons_dl")
    names += [n for row in json.loads(open(path, encoding="utf-8").read()) for n in row["image"]]
    ids = {int(m.group(1)) for n in names for m in [re.search(r"img_(\d+)", str(n))] if m}
    print(f"Reason-RFT ST images: {len(names)}, scenes: {len(ids)} "
          f"(inside TRANCE's train split: {sum(i < TRAIN_SPLIT for i in ids)})", flush=True)
    return ids


def view_image(images, view):
    """File name of the image taken by camera `view` (L or R) among a state's images, or None."""
    found = [n for n in images.values() if f".{view}." in n]
    return found[0] if len(found) == 1 else None


def select():
    """Pick the training samples once and save them: [{"idx", "valid", "images": {view: name}, "objects": [...]}]."""
    path = RESULTS / SAMPLES_FILE
    if path.exists():
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    root = trance_root()
    print("TRANCE:", root, flush=True)
    skip = reason_rft_scenes()
    out, seen, skipped, unusable = [], 0, 0, 0
    start = time.time()
    with open(root / "data.jsonl", encoding="utf-8") as f:
        for n, line in enumerate(f):
            if n >= TRAIN_SPLIT or len(out) == SAMPLES:
                break
            if n % EVERY:
                continue
            sample = json.loads(line)
            seen += 1
            if seen == 1:  # show the format once
                print("First sample, final state images:", sample["states"][-1]["images"])
                print("First sample, an object:", sample["states"][-1]["objects"][0], flush=True)
            if sample["idx"] in skip:
                skipped += 1
                continue
            final = sample["states"][-1]
            images = {v: view_image(final["images"], v) for v in VIEWS}
            if not all(images.values()) or not all(image_path(p).exists() for p in images.values()):
                unusable += 1
                continue
            objects = [{a: o[a] for a in ("shape", "size", "color", "material")} for o in final["objects"]]
            out.append({"idx": sample["idx"], "line": n, "valid": len(out) % VALID_EVERY == 0, "images": images,
                        "objects": objects})
    print(f"Samples: {len(out)} chosen of {seen} read (skipped as Reason-RFT scenes: {skipped}, without L/R image: "
          f"{unusable}), last line {n}, {time.time() - start:.0f}s", flush=True)
    assert len(out) == SAMPLES, "not enough usable samples"
    RESULTS.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(s) + "\n" for s in out), encoding="utf-8")
    return out


def detect(samples, part, parts, detector_name):
    """Detector boxes on every chosen side-view image (worker `part` of `parts`); same records as learned/."""
    import torch
    from PIL import Image
    from detect.detect import KINDS, done
    from detect.settings import DETECTORS

    names = sorted({p for s in samples for p in s["images"].values()})[part::parts]
    path = RESULTS / f"trance_detections_{part}.jsonl"
    todo = [n for n in names if n not in done(path)]
    print(f"[part {part}] {len(todo)} TRANCE images to detect", flush=True)
    if not todo:
        return
    info = DETECTORS[detector_name]
    detector = KINDS[info["kind"]](info["model"], "cuda" if torch.cuda.is_available() else "cpu")
    start = time.time()
    with path.open("a", encoding="utf-8") as f:
        for n, name in enumerate(todo, 1):
            image = Image.open(image_path(name)).convert("RGB")
            w, h = image.size
            boxes, scores, labels = detector(image)
            boxes = [[round(b[0] * 1000 / w, 1), round(b[1] * 1000 / h, 1), round(b[2] * 1000 / w, 1),
                      round(b[3] * 1000 / h, 1)] for b in boxes]
            f.write(json.dumps({"hash": name, "image": name, "size": [w, h], "boxes": boxes,
                                "scores": [round(s, 3) for s in scores], "labels": labels}) + "\n")
            f.flush()
            if n % 100 == 0 or n == len(todo):
                print(f"[part {part}] {n}/{len(todo)} in {time.time() - start:.0f}s", flush=True)


def read_detections():
    records = {}
    for path in sorted(RESULTS.glob("trance_detections_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                records[r["image"]] = r
            except ValueError:
                pass
    return records


def side_crops(samples, records, threshold):
    """Labelled crops of the side views. Returns (crops, features, labels {attribute: ids}, valid, view per crop)."""
    import numpy as np
    from learned.model import crop
    from learned.settings import ATTRIBUTES
    from mark.draw import boxes_found, pixels, start_labels

    xs, fs, ys, valid, views = [], [], {a: [] for a in ATTRIBUTES}, [], []
    counts = {v: {"objects": 0, "unique colour": 0, "crops": 0} for v in VIEWS}
    unknown = {a: set() for a in ATTRIBUTES}
    for s in samples:
        objects = dict(enumerate(s["objects"]))
        colours = [o["color"] for o in objects.values()]
        unique = {k: o for k, o in objects.items() if colours.count(o["color"]) == 1}
        for view, name in s["images"].items():
            counts[view]["objects"] += len(objects)
            counts[view]["unique colour"] += len(unique)
            if name not in records:
                continue
            image = pixels(image_path(name))
            for k, box in start_labels(unique, {}, boxes_found(records[name], threshold), image).items():
                x, f = crop(image, box)
                xs.append(x); fs.append(f); valid.append(s["valid"]); views.append(view)
                for a, values in ATTRIBUTES.items():
                    value = objects[k][a]
                    if value not in values:
                        unknown[a].add(value)
                    ys[a].append(values.index(value) if value in values else -100)
                counts[view]["crops"] += 1
    print("Side-view crops:", counts, flush=True)
    if any(unknown.values()):
        print("Attribute values not in the classifier's lists (left unlabelled):", unknown, flush=True)
    return np.stack(xs), np.stack(fs), {a: np.array(v) for a, v in ys.items()}, np.array(valid), np.array(views)
