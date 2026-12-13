"""Turn question recipes into labeled images without using benchmark scenes."""

import hashlib
import json
import random
from collections import Counter

from PIL import Image, ImageDraw

from counting.program import answer, matches, parse, plan
from .protocol import call, tagged, terms

VEHICLES = ["airplane", "bike", "bus", "car", "motorcycle"]
COLORS = ["#db484e", "#327eae", "#d9a834", "#548964", "#9674b1", "#df8242"]


def simulate(question, objects):
    steps, final = parse(question)
    remaining = list(objects)
    for op, n, pattern in steps:
        if op == "Add":
            remaining.extend([pattern] * int(n))
        else:
            hits = [i for i, obj in enumerate(remaining) if matches(obj, pattern)]
            if n != "all" and len(hits) < int(n):
                return None
            removed = set(hits if n == "all" else hits[:int(n)])
            remaining = [obj for i, obj in enumerate(remaining) if i not in removed]
    return sum(matches(obj, final) is True for obj in remaining)


def draw_vehicle(image, center, size, kind, color, mirror):
    icon = Image.new("RGBA", (80, 60))
    draw = ImageDraw.Draw(icon)
    outline = "#26323c"
    if kind == "airplane":
        draw.polygon([(7, 27), (28, 26), (23, 11), (28, 10), (49, 25), (65, 25),
                      (75, 30), (65, 35), (46, 35), (28, 50), (23, 49), (29, 34), (7, 33)],
                     fill=color, outline=outline, width=2)
    elif kind in ("bike", "motorcycle"):
        for x in (21, 59):
            draw.ellipse((x - 12, 31, x + 12, 55), outline=outline, width=4)
        draw.line([(21, 43), (32, 22), (44, 43), (21, 43)], fill=color, width=4)
        draw.line([(44, 43), (53, 21), (59, 43)], fill=color, width=4)
        draw.line([(48, 20), (58, 20)], fill=outline, width=3)
        draw.line([(26, 21), (37, 21)], fill=outline, width=4)
        if kind == "motorcycle":
            draw.rounded_rectangle((32, 23, 53, 40), radius=5, fill=color, outline=outline, width=2)
    else:
        draw.rounded_rectangle((5, 25, 74, 48), radius=7, fill=color, outline=outline, width=2)
        if kind == "bus":
            draw.rounded_rectangle((5, 12, 74, 44), radius=5, fill=color, outline=outline, width=2)
            for x in (13, 28, 43, 58):
                draw.rectangle((x, 17, x + 9, 28), fill="#cbe3ec", outline=outline)
        else:
            draw.polygon([(16, 27), (28, 15), (50, 15), (63, 27)], fill=color, outline=outline, width=2)
            draw.polygon([(25, 25), (31, 18), (48, 18), (55, 25)], fill="#cbe3ec", outline=outline)
        for x in (21, 58):
            draw.ellipse((x - 7, 40, x + 7, 54), fill=outline)
            draw.ellipse((x - 3, 44, x + 3, 50), fill="#b8bdc1")
    if mirror:
        icon = icon.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    width = 84 if size == "large" else 51
    icon = icon.resize((width, width * 3 // 4), Image.Resampling.LANCZOS)
    image.paste(icon, (center[0] - icon.width // 2, center[1] - icon.height // 2), icon)


def render(objects, rng):
    image = Image.new("RGB", (392, 336), rng.choice(["#e9e2d7", "#dce4df", "#e3e7ed", "#e7e3df"]))
    positions = [(49 + 98 * x, 56 + 112 * y) for y in range(3) for x in range(4)]
    rng.shuffle(positions)
    for (size, vehicle), (x, y) in zip(objects, positions):
        center = (x + rng.randint(-5, 5), y + rng.randint(-20, 20))
        draw_vehicle(image, center, size, vehicle, rng.choice(COLORS), rng.choice([True, False]))
    return image


def image_hash(image):
    rgb = image.convert("RGB")
    return hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()


def recipes(path):
    seen = set()
    for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or set(row) != {"question"} or not isinstance(row["question"], str):
            raise ValueError(f"{path}:{i}: expected a JSON object with just a question string")
        question = row["question"].strip()
        parsed = parse(question)
        if (parsed is None or len(parsed[0]) > 2 or plan(question) is None or len(question) > 220
                or any(op == "Add" and None in f or n != "all" and not 1 <= int(n) <= 3
                       for op, n, f in parsed[0])):
            raise ValueError(f"{path}:{i}: unsupported question: {question}")
        if question not in seen:
            seen.add(question)
            yield question


def make_dataset(recipe_file, output, scenes_per_recipe, seed):
    questions = list(recipes(recipe_file))
    if not questions:
        raise ValueError("The recipe file has no questions.")
    (output / "images").mkdir(parents=True, exist_ok=True)
    universe = [(size, vehicle) for size in ("small", "large") for vehicle in VEHICLES]
    rng = random.Random(seed)
    rows, seen_images = [], set()
    for question in questions:
        filters = terms(question)
        for _ in range(scenes_per_recipe):
            for _ in range(500):
                objects = rng.choices(universe, k=rng.randint(4, 12))
                target = simulate(question, objects)
                if target is not None:
                    break
            else:
                raise ValueError(f"Could not sample a valid scene for {question}")
            counts = [sum(matches(obj, f) is True for obj in objects) for f in filters]
            if answer(question, dict(zip(filters, counts))) != target:
                raise ValueError(f"Planner and simulation disagree for {question}")
            # Call on nontrivial compositions. Direct labels also occur for tool-eligible questions.
            chosen = call(counts) if len(counts) >= 2 and sum(n > 0 for n in counts) >= 2 else tagged(target)
            image = render(objects, rng)
            fingerprint = image_hash(image)
            if fingerprint in seen_images:
                continue
            seen_images.add(fingerprint)
            name = f"images/{len(rows):06d}.png"
            image.save(output / name)
            rows.append({"question": question, "image": name, "image_hash": fingerprint, "answer": target,
                         "target": chosen, "counts": counts, "objects": objects})
    routes = Counter("tool" if row["target"].startswith("<tool>") else "direct" for row in rows)
    if min(routes["tool"], routes["direct"]) < 0.15 * len(rows):
        raise ValueError(f"Provide a more balanced recipe mix. Generated labels: {dict(routes)}")
    (output / "train.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    print(f"{len(questions)} unique recipes, {len(rows)} images, target routes {dict(routes)}", flush=True)


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("recipes", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--scenes", type=int, default=12)
    cli.add_argument("--seed", type=int, default=31)
    args = cli.parse_args()
    if args.scenes < 1:
        cli.error("--scenes must be positive")
    make_dataset(args.recipes, args.output, args.scenes, args.seed)
