"""Download the test questions and images, and the models."""
import sys
import zipfile

from .config import CORE, CORE_DATASET, DATA, GENERAL, WORK
from .environment import fetch_author_files
from .general import general_rows
from .questions import core_rows, image_names


def prepare(stages):
    fetch_author_files()
    download_core()  # always needed: the smoke test uses it
    if "general" in stages:
        download_general()


def download_core():
    from huggingface_hub import hf_hub_download
    for info in CORE.values():
        hf_hub_download(CORE_DATASET, f"test_jsons/{info['file']}", repo_type="dataset", local_dir=DATA)

    ready = DATA / "test_images" / ".ready"  # marks that the images are unpacked
    if not ready.exists():
        archive = hf_hub_download(CORE_DATASET, "images/test_images.zip", repo_type="dataset", local_dir=DATA)
        with zipfile.ZipFile(archive) as z:
            z.extractall(DATA)
        ready.touch()

    total, missing = 0, []
    for benchmark in CORE:
        for row in core_rows(benchmark):
            total += 1
            missing += [name for name in image_names(row) if not (DATA / "test_images" / name).exists()]
    if missing:
        sys.exit(f"{len(missing)} test images are missing, e.g. {missing[0]}")
    print("Core test data ready:", total, "questions.")


def download_general():
    from huggingface_hub import snapshot_download
    for benchmark, info in GENERAL.items():
        files = "*/validation-*.parquet" if benchmark == "MMMU" else "data/test-*.parquet"
        snapshot_download(info["dataset"], repo_type="dataset", revision=info["version"], allow_patterns=[files],
                          local_dir=DATA / "general" / benchmark)
        found, expected = len(general_rows(benchmark, light=True)), info["questions"]
        print(f"{benchmark}: {found} questions" + ("" if found == expected else f"  WARNING: expected {expected}"))


def model_folder(name):
    return WORK / "models" / name.split("/")[1]


def download_model(name):
    """Returns (folder, version) so we can record exactly which model version was used."""
    from huggingface_hub import HfApi, snapshot_download
    version = HfApi().model_info(name).sha
    folder = snapshot_download(name, revision=version, local_dir=model_folder(name),
                               allow_patterns=["*.json", "*.safetensors", "*.jinja", "merges.txt", "vocab.json"])
    return str(folder), version
