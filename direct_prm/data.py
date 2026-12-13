"""Load pinned test inputs and reconstruct the existing Reason-RFT baselines."""
import hashlib
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from .settings import BASELINE_FIELDS, BASELINE_REVISION, BASELINE_URL, DATASET, DATASET_REVISION
from .settings import PRM_METHOD, SIZES, TEST_FILES


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def baseline_root(work):
    """Fetch the baseline revision known to contain all four sets of saved samples."""
    root = work / "baseline_repo"
    root.mkdir(parents=True, exist_ok=True)
    if not (root / ".git").is_dir():
        subprocess.run(["git", "init", "-q", str(root)], check=True)
    revision = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    if revision != BASELINE_REVISION:
        subprocess.run(
            ["git", "-C", str(root), "fetch", "-q", "--depth=1", BASELINE_URL, BASELINE_REVISION], check=True
        )
        subprocess.run(["git", "-C", str(root), "checkout", "-q", "--detach", "FETCH_HEAD"], check=True)
    return root


def download(name):
    from huggingface_hub import hf_hub_download

    return Path(hf_hub_download(DATASET, name, repo_type="dataset", revision=DATASET_REVISION))


def saved_reports(assist, size, split):
    if (size, split) == ("2B", "DS"):
        files = ("report_pilot_questions.jsonl", "report_test_questions.jsonl")
    else:
        files = (f"report_SP-{size}-RFT-{split}_all_questions.jsonl",)
    records = [row for name in files for row in read_jsonl(assist / name)]
    by_index = {row["i"]: row for row in records}
    if len(records) != SIZES[split] or sorted(by_index) != list(range(SIZES[split])):
        raise ValueError(f"Incomplete or duplicate saved baseline grades for {size} {split}.")
    return by_index


def prepare_split(root, size, split):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from assist.report import AGGREGATE, prm_pick
    from reason_rft.environment import fetch_author_files
    from reason_rft.scoring import author_scorer
    from transcribe.report import options, raw_answer, vote

    metadata = json.loads(download(TEST_FILES[split]).read_text(encoding="utf-8"))
    if len(metadata) != SIZES[split] or len({row["id"] for row in metadata}) != SIZES[split]:
        raise ValueError(f"Incomplete or duplicate public test metadata for {split}.")
    assist = root / "assist" / "assist_out"
    saved = saved_reports(assist, size, split)
    sample_dir = assist / f"SP-{size}-RFT-{split}"
    samples = [
        {r["i"]: r for path in sorted(sample_dir.glob(f"s{k}.part*.jsonl")) for r in read_jsonl(path)}
        for k in range(8)
    ]
    if any(set(sample) != set(saved) for sample in samples):
        raise ValueError(f"Missing saved Reason-RFT samples for {size} {split}.")
    prm_scores = {
        (r["i"], r["pass"]): r["plus"]
        for path in sorted(sample_dir.glob("prm.part*.jsonl")) for r in read_jsonl(path)
    }
    if not prm_scores:
        raise ValueError(f"Missing frozen PRM scores for {size} {split}.")
    fetch_author_files()
    scorer = lru_cache(maxsize=None)(author_scorer(f"SP-{split}"))

    rows = []
    for i, raw in enumerate(metadata):
        prior = saved[i]
        group = "choice" if raw["answer"] in ("A", "B", "C", "D") else "non-choice"
        if (raw["id"], raw["answer"], group) != (prior["id"], prior["answer"], prior["group"]):
            raise ValueError(f"Metadata and saved baselines disagree at {size} {split}/{i}.")
        images = raw["image"] if isinstance(raw["image"], list) else [raw["image"]]
        if not images or not all(isinstance(name, str) and name for name in images):
            raise ValueError(f"Missing public test image at {split}/{i}.")
        candidates = [sample[i] for sample in samples]
        if any(candidate["id"] != raw["id"] for candidate in candidates):
            raise ValueError(f"Sample identity mismatch at {size} {split}/{i}.")
        ratings = [prm_scores.get((i, f"s{k}")) for k in range(8)]
        picks = {
            "vote": vote(candidates, options(raw["problem"])),
            "prm": prm_pick(candidates, ratings, AGGREGATE[PRM_METHOD]),
        }
        grades = {key: bool(prior[column]) for key, column in BASELINE_FIELDS.items()}
        for key, pick in picks.items():
            if bool(scorer(pick["pred"], prior["answer"])) != grades[key]:
                raise ValueError(f"Saved {key} grade disagrees at {size} {split}/{i}.")
        rows.append({
            "i": i, "id": raw["id"], "split": split, "group": group, "images": images,
            "question": raw["problem"].split("Question:", 1)[-1].replace("<image>", "").strip(),
            "gold": prior["answer"], "correct": grades,
            **{key: raw_answer(pick) for key, pick in picks.items()},
        })
    return rows, scorer


def load_images(rows):
    """Fetch images only for questions requiring new Qwen3-VL calls."""
    names = {name for row in rows for name in row["images"]}
    with ZipFile(download("images/test_images.zip")) as archive:
        members = {}
        for member in archive.infolist():
            if not member.is_dir():
                item = PurePosixPath(member.filename.replace("\\", "/"))
                members.setdefault(item.name, []).append((item.as_posix(), member.filename))
        pictures = {}
        for name in names:
            relative = PurePosixPath(name.replace("\\", "/"))
            suffix = relative.as_posix()
            matches = [file for path, file in members.get(relative.name, [])
                       if path == suffix or path.endswith("/" + suffix)]
            if len(matches) != 1:
                raise ValueError(f"Expected one public image for {name}, found {len(matches)}.")
            pictures[name] = archive.read(matches[0])
    return pictures, {name: hashlib.sha256(image).hexdigest() for name, image in pictures.items()}
