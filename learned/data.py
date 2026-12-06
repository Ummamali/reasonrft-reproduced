"""Training questions and their images (read out of the dataset's zip with HTTP range requests), and detector boxes."""
import json
import struct
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

from .settings import (DATASET, FETCH_THREADS, RESULTS, TRAIN_IMAGES, TRAIN_JSON, TRAIN_QUESTIONS, TRAIN_ZIP,
                       VALID_EVERY)

ZIP_URL = f"https://huggingface.co/datasets/{DATASET}/resolve/main/{TRAIN_ZIP}"


def train_questions():
    """[{"id", "images": [start, final] (paths in the zip), "problem", "answer", "valid"}], the first TRAIN_QUESTIONS."""
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(DATASET, TRAIN_JSON, repo_type="dataset", local_dir=TRAIN_IMAGES.parent / "train_jsons_dl")
    rows = json.loads(open(path, encoding="utf-8").read())
    rows = sorted(rows, key=lambda r: r["id"])[:TRAIN_QUESTIONS]
    out = []
    for n, r in enumerate(rows):
        answer = r.get("answer") or r["solution"]
        assert all(".C." in p for p in r["image"]), "training images must be the centre view"
        out.append({"id": r["id"], "images": r["image"], "problem": r["problem"], "answer": answer,
                    "valid": n % VALID_EVERY == 0})
    return out


def local(name):
    return TRAIN_IMAGES / name


def fetch(questions):
    """Download the images of the questions that are not here yet, straight out of the zip."""
    import requests
    from remotezip import RemoteZip
    wanted = sorted({p for q in questions for p in q["images"] if not local(p).exists()})
    print(f"Training images to fetch: {len(wanted)}", flush=True)
    if not wanted:
        return
    with RemoteZip(ZIP_URL) as z:  # reads only the zip's directory (about 40 s)
        infos = {i.filename.split("train_images/", 1)[-1]: i for i in z.infolist()}
    url = requests.head(ZIP_URL, allow_redirects=True, timeout=60).url  # the file's CDN address

    def one(name):
        info = infos[name]
        for attempt in range(5):
            try:
                end = info.header_offset + 30 + len(info.orig_filename.encode()) + 1024 + info.compress_size
                r = requests.get(url, headers={"Range": f"bytes={info.header_offset}-{end}"}, timeout=60)
                data = r.content
                name_len, extra_len = struct.unpack("<HH", data[26:30])
                body = data[30 + name_len + extra_len:30 + name_len + extra_len + info.compress_size]
                raw = body if info.compress_type == 0 else zlib.decompress(body, -15)
                path = local(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                return
            except Exception:  # timeouts on the CDN: try again
                time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"Could not fetch {name}")

    start = time.time()
    with ThreadPoolExecutor(FETCH_THREADS) as pool:
        for n, _ in enumerate(pool.map(one, wanted), 1):
            if n % 250 == 0 or n == len(wanted):
                print(f"  {n}/{len(wanted)} in {time.time() - start:.0f}s", flush=True)


def detections_path():
    return RESULTS / "train_detections.jsonl"


def detect(questions, part, parts, detector_name):
    """Detector boxes for every training image (worker `part` of `parts`); same record format as detect/."""
    import torch
    from PIL import Image
    from detect.detect import KINDS, done
    from detect.settings import DETECTORS

    names = sorted({p for q in questions for p in q["images"]})[part::parts]
    path = RESULTS / f"train_detections_{part}.jsonl"
    todo = [n for n in names if n not in done(path)]
    print(f"[part {part}] {len(todo)} training images to detect", flush=True)
    if not todo:
        return
    info = DETECTORS[detector_name]
    detector = KINDS[info["kind"]](info["model"], "cuda" if torch.cuda.is_available() else "cpu")
    start = time.time()
    with path.open("a", encoding="utf-8") as f:
        for n, name in enumerate(todo, 1):
            image = Image.open(local(name)).convert("RGB")
            w, h = image.size
            boxes, scores, labels = detector(image)
            boxes = [[round(b[0] * 1000 / w, 1), round(b[1] * 1000 / h, 1), round(b[2] * 1000 / w, 1),
                      round(b[3] * 1000 / h, 1)] for b in boxes]
            f.write(json.dumps({"hash": name, "image": name, "size": [w, h], "boxes": boxes,
                                "scores": [round(s, 3) for s in scores], "labels": labels}) + "\n")
            f.flush()
            if n % 100 == 0 or n == len(todo):
                print(f"[part {part}] {n}/{len(todo)} in {time.time() - start:.0f}s", flush=True)


def read_train_detections():
    records = {}
    for path in sorted(RESULTS.glob("train_detections_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                records[r["image"]] = r
            except ValueError:
                pass
    return records
