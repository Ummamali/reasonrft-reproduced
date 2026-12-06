"""Decide where each object's number goes, draw the images of both arms, and write the questions to ask.

Output: IMAGES/<arm>/<run>/<i>-<0|1>.png, RESULTS/questions_<split>.jsonl (one line per arm and question), and
RESULTS/labels_<split>.json (how many objects got a number), plus a few example drawings in RESULTS/examples/.
"""
import colorsys
import json
from collections import Counter

import numpy as np
from scipy.optimize import linear_sum_assignment

from detect.report import exact_share, iou, pilot, read_detections, refit_map, rft_maps, rft_points
from detect.settings import RESULTS as DETECT_RESULTS
from detect.settings import SAME_BOX_IOU, SCORE_GRID, detections_file
from locate import geometry as geo
from locate.queries import file_hash
from locate.settings import SAME_VIEW

from .settings import ARMS, FALLBACK_DETECTOR, GREY_SATURATION, IMAGES, INSIDE, MAX_COST, NOTE, POSITION_SCALE, RESULTS, SCALE


def chosen_detector():
    report = DETECT_RESULTS / "report_pilot_detectors.json"
    if report.exists():
        return json.loads(report.read_text(encoding="utf-8"))["main detector"]
    return FALLBACK_DETECTOR


def boxes_found(record, threshold):
    """Boxes above threshold, one per object, best first. A box mostly inside a better one is the same object."""
    kept = []
    for box, score in sorted(zip(record["boxes"], record["scores"]), key=lambda x: -x[1]):
        if score >= threshold and all(iou(box, k) < SAME_BOX_IOU and inside(box, k) < INSIDE for k in kept):
            kept.append(box)
    return kept


def inside(a, b):
    """Share of the smaller box that lies inside the other."""
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return w * h / smaller if smaller > 0 else 0


def pixels(path):
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB"), float) / 255


def color_of(image, box):
    """Median colour (0-1) of the middle of a box (0-1000 units), away from the floor and the shadow."""
    h, w, _ = image.shape
    x1, x2 = box[0] + 0.3 * (box[2] - box[0]), box[2] - 0.3 * (box[2] - box[0])
    y1, y2 = box[1] + 0.3 * (box[3] - box[1]), box[3] - 0.3 * (box[3] - box[1])
    patch = image[int(y1 * h / 1000):max(int(y2 * h / 1000), int(y1 * h / 1000) + 1),
                  int(x1 * w / 1000):max(int(x2 * w / 1000), int(x1 * w / 1000) + 1)]
    return np.median(patch.reshape(-1, 3), axis=0)


def color_distance(a, b):
    """0 for the same colour. Rendered colours are lighter than CLEVR's palette, so hue counts most: 3 x the hue
    difference (0-0.5 of the circle). Grey (and glass showing the grey floor) has hardly any saturation: grey against
    a colour costs 1. Brightness adds a little (brown is a darker yellow-red)."""
    ha, sa, va = colorsys.rgb_to_hsv(*np.clip(a, 0, 1))
    hb, sb, vb = colorsys.rgb_to_hsv(*np.clip(b, 0, 1))
    grey_a, grey_b = sa < GREY_SATURATION, sb < GREY_SATURATION
    if grey_a or grey_b:
        return 0.3 * abs(va - vb) + (0.0 if grey_a == grey_b else 1.0)
    dh = abs(ha - hb)
    return float(3 * min(dh, 1 - dh) + 0.3 * abs(va - vb))


def start_labels(objects, names, boxes, image):
    """{object id: box} in the starting image. objects: listed objects; names: {object id: Reason-RFT foot point}.
    Cost = colour difference (listed colour vs the box's pixels) + a weaker term for the distance to Reason-RFT's box."""
    ids, out = list(objects), {}
    if not ids or not boxes:
        return out
    colors = [color_of(image, b) for b in boxes]
    feet = [geo.foot(b) for b in boxes]
    cost = np.zeros((len(ids), len(boxes)))
    for r, k in enumerate(ids):
        for c in range(len(boxes)):
            cost[r, c] = color_distance(PALETTE[objects[k]["color"]], colors[c])
            if k in names:
                cost[r, c] += min(np.linalg.norm(names[k] - feet[c]) / POSITION_SCALE, 1)
    for r, c in zip(*linear_sum_assignment(cost)):
        if cost[r, c] < MAX_COST:
            out[ids[r]] = boxes[c]
    return out


def final_labels(start, start_image, boxes, final_image, h):
    """{object id: box} in the final image. start: start_labels(); h: floor mapping final -> start.
    Cost = distance on the floor (after mapping and removing the scene's median shift) + colour difference of the two
    boxes. A pair that is far apart in both is left without a number."""
    ids = list(start)
    if not ids or not boxes:
        return {}
    s = np.array([geo.foot(start[k]) for k in ids])
    f = geo.apply(h, np.array([geo.foot(b) for b in boxes]))
    if not np.all(np.isfinite(f)):
        return {}
    colour = np.array([[color_distance(color_of(start_image, start[k]), color_of(final_image, b)) for b in boxes]
                       for k in ids])

    def costs(f):
        return np.linalg.norm(s[:, None] - f[None], axis=2) / POSITION_SCALE + colour

    rows, cols = linear_sum_assignment(costs(f))
    if len(rows) >= 4:  # remove the scene's median shift, then pair again
        f = f - np.median(f[cols] - s[rows], axis=0)
        rows, cols = linear_sum_assignment(costs(f))
    c = costs(f)
    return {ids[r]: boxes[k] for r, k in zip(rows, cols) if c[r, k] < MAX_COST + 1}


# CLEVR's colours (CLEVR properties.json, 0-255), used only to compare hues.
PALETTE = {name: np.array(rgb) / 255 for name, rgb in {
    "gray": [87, 87, 87], "red": [173, 35, 35], "blue": [42, 75, 215], "green": [29, 105, 20],
    "brown": [129, 74, 25], "purple": [129, 38, 192], "cyan": [41, 208, 208], "yellow": [255, 238, 51]}.items()}


def label_spot(box):
    """Where the number is written (0-1000 units): just above the box."""
    return (box[0] + box[2]) / 2, box[1] - 30


def draw(path, labels, out):
    from PIL import Image, ImageDraw, ImageFont
    image = Image.open(path).convert("RGB")
    w, h = image.size
    image = image.resize((w * SCALE, h * SCALE), Image.BICUBIC)
    if labels is not None:
        pen = ImageDraw.Draw(image)
        try:
            font = ImageFont.load_default(size=7 * SCALE)
        except TypeError:  # older Pillow
            font = ImageFont.load_default()
        for k, box in sorted(labels.items()):
            x, y = label_spot(box)
            x, y = x * w * SCALE / 1000, y * h * SCALE / 1000
            text = str(k)
            left, top, right, bottom = pen.textbbox((0, 0), text, font=font)
            tw, th = right - left, bottom - top
            x = min(max(x - tw / 2, 2), w * SCALE - tw - 6)
            y = min(max(y - th, 2), h * SCALE - th - 6)
            pen.rectangle([x - 3, y - 3, x + tw + 3, y + th + 5], fill=(255, 255, 255), outline=(0, 0, 0))
            pen.text((x - left, y - top), text, fill=(0, 0, 0), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)


def make(split, draw_images=True):
    detector = chosen_detector()
    records, hashes = read_detections(detections_file(detector))

    def image_hash(path):
        return hashes.get(path.name) or file_hash(path)

    points = rft_points()
    questions, listed = pilot(split, image_hash, points)
    threshold = max(SCORE_GRID, key=lambda t: (exact_share(records, listed, t), -t))
    maps = rft_maps(questions if split == "pilot" else pilot("pilot", image_hash, points)[0])
    print(f"Detector {detector}, threshold {threshold} (boxes = listed objects in "
          f"{exact_share(records, listed, threshold):.1%} of images)", flush=True)

    counts = Counter()
    lines = []
    examples = Counter()
    for run, items in questions.items():
        h = maps[run]
        if run not in SAME_VIEW:
            h = refit_map(h, [([geo.foot(b) for b in boxes_found(records[hs], threshold)],
                               [geo.foot(b) for b in boxes_found(records[hf], threshold)])
                              for _, _, hs, hf, _, _ in items])
        for q, objects, hs, hf, names, _ in items:
            start_image, final_image = pixels(q["images"][0]), pixels(q["images"][1])
            start = start_labels(objects, names["init"], boxes_found(records[hs], threshold), start_image)
            final = final_labels(start, start_image, boxes_found(records[hf], threshold), final_image, h)
            counts["listed objects"] += len(objects)
            counts["numbered in start"] += len(start)
            counts["numbered in final"] += len(final)
            for arm in ARMS:
                paths = [IMAGES / arm / run / f"{q['i']}-{n}.png" for n in (0, 1)]
                labels = [start, final] if arm == "marks" else [None, None]
                if draw_images:
                    for source, labelled, out in zip(q["images"], labels, paths):
                        draw(source, labelled, out)
                text = q["content"][-1]["text"]
                if arm == "marks":
                    text = add_note(text)
                lines.append({"arm": arm, "run": run, "i": q["i"], "id": q["id"],
                              "images": [str(p) for p in paths], "text": text})
            if draw_images and examples[run] < 3:  # a few examples per test set, kept with the results
                for n in (0, 1):
                    target = RESULTS / "examples" / f"{run}-{q['i']}-{n}.png"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes((IMAGES / "marks" / run / f"{q['i']}-{n}.png").read_bytes())
                examples[run] += 1
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"questions_{split}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    info = {"detector": detector, "threshold": threshold, **counts}
    (RESULTS / f"labels_{split}.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps(info, indent=1))
    return lines


def add_note(text):
    """The note goes right after the list of objects (the last line that starts with '('), before the instructions."""
    lines = text.split("\n")
    last = max((n for n, line in enumerate(lines) if line.lstrip().startswith("(")), default=None)
    if last is None:
        return text + NOTE
    return "\n".join(lines[:last + 1] + [NOTE.strip()] + lines[last + 1:])
