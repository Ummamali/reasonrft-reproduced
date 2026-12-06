"""Run the detectors on every image of the split: the starting image once (it is shared by the three test sets) and the
final image of each test set. Finished images are kept, so a stopped session can continue."""
import json
import time

from locate.queries import file_hash
from locate.settings import RUNS, in_split
from reason_rft.questions import core_questions

from .settings import DETECTORS, GDINO_PROMPT, OWL_QUERIES, SAVE_MIN_SCORE, detections_file


def images(split):
    """{file hash: path} of the split's images."""
    out = {}
    for benchmark in RUNS.values():
        for q in core_questions(benchmark, "RFT"):
            if in_split(q["i"], split):
                for path in q["images"]:
                    out.setdefault(file_hash(path), path)
    return out


def done(path):
    found = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                found.add(json.loads(line)["hash"])
            except (ValueError, KeyError):
                pass
    return found


class GroundingDino:
    def __init__(self, model_id, device):
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        self.processor = AutoProcessor.from_pretrained(model_id)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(model_id).to(device).eval()
        self.device = device

    def __call__(self, image):
        import torch
        w, h = image.size
        inputs = self.processor(images=image, text=GDINO_PROMPT, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self.model(**inputs)
        try:
            r = self.processor.post_process_grounded_object_detection(
                outputs, inputs.input_ids, threshold=SAVE_MIN_SCORE, text_threshold=SAVE_MIN_SCORE,
                target_sizes=[(h, w)])[0]
        except TypeError:  # older name of the argument
            r = self.processor.post_process_grounded_object_detection(
                outputs, inputs.input_ids, box_threshold=SAVE_MIN_SCORE, text_threshold=SAVE_MIN_SCORE,
                target_sizes=[(h, w)])[0]
        labels = r.get("text_labels", r.get("labels"))
        return r["boxes"].tolist(), r["scores"].tolist(), [str(x) for x in labels]


class Owlv2:
    def __init__(self, model_id, device):
        from transformers import Owlv2ForObjectDetection, Owlv2Processor
        self.processor = Owlv2Processor.from_pretrained(model_id)
        self.model = Owlv2ForObjectDetection.from_pretrained(model_id).to(device).eval()
        self.device = device

    def __call__(self, image):
        import torch
        w, h = image.size
        inputs = self.processor(text=[OWL_QUERIES], images=image, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self.model(**inputs)
        side = max(w, h)  # OWLv2 pads the image to a square (bottom and right) before resizing
        r = self.processor.post_process_object_detection(outputs, threshold=SAVE_MIN_SCORE,
                                                         target_sizes=torch.tensor([[side, side]]))[0]
        boxes = [[max(0, b[0]), max(0, b[1]), min(w, b[2]), min(h, b[3])] for b in r["boxes"].tolist()]
        return boxes, r["scores"].tolist(), [OWL_QUERIES[int(k)].split()[-1] for k in r["labels"].tolist()]


KINDS = {"gdino": GroundingDino, "owlv2": Owlv2}


def detect(split, names=None):
    import torch
    from PIL import Image

    device = "cuda" if torch.cuda.is_available() else "cpu"
    all_images = images(split)
    for name in names or DETECTORS:
        path = detections_file(name)
        todo = {h: p for h, p in all_images.items() if h not in done(path)}
        print(f"{name}: {len(todo)} images to detect ({split})", flush=True)
        if not todo:
            continue
        info = DETECTORS[name]
        detector = KINDS[info["kind"]](info["model"], device)
        path.parent.mkdir(parents=True, exist_ok=True)
        start = time.time()
        with path.open("a", encoding="utf-8") as f:
            for n, (h, image_path) in enumerate(todo.items(), 1):
                image = Image.open(image_path).convert("RGB")
                w, hgt = image.size
                boxes, scores, labels = detector(image)
                boxes = [[round(b[0] * 1000 / w, 1), round(b[1] * 1000 / hgt, 1),
                          round(b[2] * 1000 / w, 1), round(b[3] * 1000 / hgt, 1)] for b in boxes]
                f.write(json.dumps({"hash": h, "image": str(image_path.relative_to(image_path.parents[1])),
                                    "size": [w, hgt], "boxes": boxes, "scores": [round(s, 3) for s in scores],
                                    "labels": labels}) + "\n")
                f.flush()
                if n % 100 == 0 or n == len(todo):
                    print(f"{name}: {n}/{len(todo)} in {time.time() - start:.0f}s", flush=True)
        del detector
        if device == "cuda":
            torch.cuda.empty_cache()
