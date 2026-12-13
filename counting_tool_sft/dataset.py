"""Build the training-only Kaggle Dataset file and stage it for training."""

import argparse
import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

from .recipes import default_recipes
from .synthetic import image_hash, make_dataset

ARCHIVE_NAME = "counting_tool_sft_data.zip"
CONFIG_NAME = "training_data.json"
RECIPE_NAME = "recipes.jsonl"
TRACES_NAME = "train.jsonl"
READY_NAME = ".training_data_ready"


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def render_dataset(recipes, data, scenes, seed):
    (data / RECIPE_NAME).write_bytes(recipes)
    make_dataset(data / RECIPE_NAME, data, scenes, seed)
    manifest = {"schema": 1, "seed": seed, "scenes_per_recipe": scenes,
                "recipes_sha256": sha256(recipes),
                "traces_sha256": sha256((data / TRACES_NAME).read_bytes())}
    (data / CONFIG_NAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def build(recipes, archive, scenes, seed):
    archive.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=archive.parent) as tmp:
        data = Path(tmp)
        render_dataset(recipes.read_bytes(), data, scenes, seed)
        temporary_zip = data / ARCHIVE_NAME
        with ZipFile(temporary_zip, "w", compression=ZIP_DEFLATED) as bundle:
            for filename in (CONFIG_NAME, RECIPE_NAME, TRACES_NAME):
                bundle.write(data / filename, filename)
            for image in sorted((data / "images").glob("*.png")):
                bundle.write(image, image.relative_to(data).as_posix())
        temporary_zip.replace(archive)
    print(f"Kaggle Dataset upload file: {archive.resolve()}", flush=True)


def generate(output):
    output.parent.mkdir(parents=True, exist_ok=True)
    recipes = "".join(json.dumps({"question": question}) + "\n" for question in default_recipes())
    with TemporaryDirectory(dir=output.parent) as tmp:
        data = Path(tmp)
        render_dataset(recipes.encode("utf-8"), data, scenes=12, seed=31)
        stage(data, output)


def training_rows(data):
    manifest = json.loads((data / CONFIG_NAME).read_bytes())
    traces = (data / TRACES_NAME).read_bytes()
    if (manifest["schema"] != 1 or manifest["traces_sha256"] != sha256(traces)
            or manifest["recipes_sha256"] != sha256((data / RECIPE_NAME).read_bytes())):
        raise ValueError("Training dataset files do not match their manifest.")
    rows = [json.loads(line) for line in traces.splitlines()]
    if not rows:
        raise ValueError("The training dataset contains no examples.")
    return rows


def validated_image_hashes(data):
    verified = set()
    for index, row in enumerate(training_rows(data)):
        relative = f"images/{index:06d}.png"
        if row["image"] != relative:
            raise ValueError(f"Unexpected image path in training row {index}.")
        with Image.open(data / relative) as image:
            digest = image_hash(image)
        if digest != row["image_hash"] or digest in verified:
            raise ValueError(f"Image changed or duplicated in training row {index}.")
        verified.add(digest)
    return verified


def stage(source, output):
    output.mkdir(parents=True, exist_ok=True)
    with ZipFile(source) if source.is_file() else nullcontext() as bundle:
        read = bundle.read if bundle is not None else lambda name: (source / name).read_bytes()
        manifest = read(CONFIG_NAME)
        existing = output / CONFIG_NAME
        if existing.exists() and json.loads(existing.read_bytes()) != json.loads(manifest):
            raise ValueError("The attached Kaggle Dataset differs from the saved run dataset.")
        ready = output / READY_NAME
        ready.unlink(missing_ok=True)
        (output / CONFIG_NAME).write_bytes(manifest)
        for filename in (RECIPE_NAME, TRACES_NAME):
            (output / filename).write_bytes(read(filename))
        (output / "images").mkdir(exist_ok=True)
        for index, row in enumerate(training_rows(output)):
            relative = f"images/{index:06d}.png"
            if row["image"] != relative:
                raise ValueError(f"Unexpected image path in training row {index}.")
            (output / relative).write_bytes(read(relative))
        ready.touch()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="mode", required=True)
    build_cli = commands.add_parser("build")
    build_cli.add_argument("recipes", type=Path)
    build_cli.add_argument("archive", type=Path)
    build_cli.add_argument("--scenes", type=int, default=12)
    build_cli.add_argument("--seed", type=int, default=31)
    stage_cli = commands.add_parser("stage")
    stage_cli.add_argument("source", type=Path)
    stage_cli.add_argument("output", type=Path)
    generate_cli = commands.add_parser("generate")
    generate_cli.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.mode == "build":
        if args.scenes < 1:
            cli.error("--scenes must be positive")
        build(args.recipes, args.archive, args.scenes, args.seed)
    elif args.mode == "stage":
        stage(args.source, args.output)
    else:
        generate(args.output)


if __name__ == "__main__":
    main()
