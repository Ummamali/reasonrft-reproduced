"""Download the counting benchmark and verify separation from staged SFT data."""

import argparse
import json
import zipfile
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download
from PIL import Image

from reason_rft.config import CORE, CORE_DATASET, DATA
from reason_rft.environment import fetch_author_files
from reason_rft.questions import author_prompts, core_rows, image_names
from reason_rft.scoring import author_scorer
from .dataset import CONFIG_NAME, validated_image_hashes
from .synthetic import image_hash

BENCHMARK = "VC-DS"


def prepare(output):
    train_hashes = validated_image_hashes(output)
    training_manifest = json.loads((output / CONFIG_NAME).read_text())
    manifest_file = output / "data_config.json"
    prior = json.loads(manifest_file.read_text()) if manifest_file.exists() else {}
    revision = prior.get("benchmark_revision") or HfApi().dataset_info(CORE_DATASET).sha
    manifest = {"benchmark_revision": revision, "training_data": training_manifest}
    if prior and prior != manifest:
        raise ValueError("Data configuration changed. Use a new output directory.")
    fetch_author_files()
    author_prompts()[CORE[BENCHMARK]["prompt"]].format(Question="How many objects exist?")
    author_scorer(BENCHMARK)
    question_file = f"test_jsons/{CORE[BENCHMARK]['file']}"
    hf_hub_download(CORE_DATASET, question_file, repo_type="dataset", revision=revision, local_dir=DATA)
    rows = core_rows(BENCHMARK)
    if len(rows) != 1000 or any(len(image_names(row)) != 1 for row in rows):
        raise ValueError("Unexpected Visual Counting benchmark size or image count.")
    marker = DATA / "test_images" / f".counting-{revision}.ready"
    if not marker.exists():
        archive = hf_hub_download(CORE_DATASET, "images/test_images.zip", repo_type="dataset",
                                  revision=revision, local_dir=DATA)
        with zipfile.ZipFile(archive) as zipped:
            for name in sorted({image_names(row)[0] for row in rows}):
                member = (Path("test_images") / name).as_posix()
                zipped.extract(member, DATA)
        marker.touch()
    for name in {image_names(row)[0] for row in rows}:
        with Image.open(DATA / "test_images" / name) as image:
            if image_hash(image) in train_hashes:
                raise ValueError(f"Training and benchmark pixels overlap: {name}")
    manifest_file.write_text(json.dumps(manifest, indent=2))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    prepare(args.output)


if __name__ == "__main__":
    main()
