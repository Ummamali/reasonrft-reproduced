"""Run the detector on every image of the split: the starting image once (it is shared by the three test sets) and the
final image of each test set. Finished images are kept, so a stopped session can continue."""
import json
import time

from locate.queries import file_hash
from locate.settings import RUNS, in_split
from reason_rft.questions import core_questions

from .settings import DETECTIONS, DETECTOR, PROMPT, SAVE_MIN_SCORE


def images(split):
    """{file hash: path} of the split's images."""
    out = {}
    for benchmark in RUNS.values():
        for q in core_questions(benchmark, "RFT"):
            if in_split(q["i"], split):
                for path in q["images"]:
                    out.setdefault(file_hash(path), path)
    return out


def done():
    found = set()
    if DETECTIONS.exists():
        for line in DETECTIONS.read_text(encoding="utf-8").splitlines():
            try:
                found.add(json.loads(line)["hash"])
            except (ValueError, KeyError):
                pass
    return found


def detect(split):
    import torch
    from PIL import Image
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

    todo = {h: p for h, p in images(split).items() if h not in done()}
    print(f"{len(todo)} images to detect ({split})", flush=True)
    if not todo:
        return
    device = "cuda" if torch.cuda.is_available() else "cpu"
    processor = AutoProcessor.from_pretrained(DETECTOR)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(DETECTOR).to(device).eval()
    DETECTIONS.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    with DETECTIONS.open("a", encoding="utf-8") as f:
        for n, (h, path) in enumerate(todo.items(), 1):
            image = Image.open(path).convert("RGB")
            w, hgt = image.size
            inputs = processor(images=image, text=PROMPT, return_tensors="pt").to(device)
            with torch.no_grad():
                outputs = model(**inputs)
            try:
                result = processor.post_process_grounded_object_detection(
                    outputs, inputs.input_ids, threshold=SAVE_MIN_SCORE, text_threshold=SAVE_MIN_SCORE,
                    target_sizes=[(hgt, w)])[0]
            except TypeError:  # older name of the argument
                result = processor.post_process_grounded_object_detection(
                    outputs, inputs.input_ids, box_threshold=SAVE_MIN_SCORE, text_threshold=SAVE_MIN_SCORE,
                    target_sizes=[(hgt, w)])[0]
            labels = result.get("text_labels", result.get("labels"))
            boxes = [[round(float(b[0]) * 1000 / w, 1), round(float(b[1]) * 1000 / hgt, 1),
                      round(float(b[2]) * 1000 / w, 1), round(float(b[3]) * 1000 / hgt, 1)] for b in result["boxes"]]
            f.write(json.dumps({"hash": h, "image": str(path.relative_to(path.parents[1])), "size": [w, hgt],
                                "boxes": boxes, "scores": [round(float(s), 3) for s in result["scores"]],
                                "labels": [str(x) for x in labels]}) + "\n")
            f.flush()
            if n % 100 == 0 or n == len(todo):
                print(f"detect: {n}/{len(todo)} in {time.time() - start:.0f}s", flush=True)
