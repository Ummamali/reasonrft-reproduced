"""Verify and reuse helper replies across notebook runs and Reason-RFT sizes."""
import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile

from .settings import ARMS, HELPER_RECIPE, HELPER_RECIPE_ID, PILOT_MANIFEST_SHA
from .settings import PILOT_RESPONSES_NAME, PILOT_RESPONSES_SHA


def artifact_paths(inputs):
    """Find both intact archives and archives extracted by a Kaggle dataset upload."""
    found = []
    for path in inputs:
        path = Path(path)
        if path.is_file():
            found.append(path)
        elif path.is_dir():
            found.extend(sorted(p for p in path.rglob("direct_prm*.zip*") if p.is_file()))
            found.extend(sorted(p.parent for p in path.rglob("cases.jsonl") if (p.parent / "summary.json").is_file()))
        else:
            raise FileNotFoundError(path)
    return list(dict.fromkeys(p.resolve() for p in found))


@contextmanager
def artifact_reader(path):
    if path.is_dir():
        yield (lambda name: (path / name).read_bytes())
    else:
        with ZipFile(path) as archive:
            yield archive.read


def load_artifact(path):
    """Return cached rows, or no rows for an unrelated result bundle."""
    with artifact_reader(path) as read:
        try:
            summary = json.loads(read("summary.json"))
        except (FileNotFoundError, KeyError):
            return []
        recipe = summary.get("helper_recipe", summary.get("recipe", {}))
        if all(recipe.get(key) == value for key, value in HELPER_RECIPE.items()):
            return [json.loads(line) for line in read("cases.jsonl").splitlines()]

        config = summary.get("config", {})
        pilot = (config.get("manifest_sha256") == PILOT_MANIFEST_SHA
                 and all(config.get(key) == HELPER_RECIPE[key]
                         for key in ("model", "model_revision", "dataset", "dataset_revision", "dtype", "image_size"))
                 and config.get("max_new_tokens") == HELPER_RECIPE["token_limits"]["direct"]
                 and config.get("prompts") == {arm: HELPER_RECIPE["prompts"][arm] for arm in ("direct", "retry")})
        if not pilot:
            return []
        manifest = read("manifest.json")
        responses = read(PILOT_RESPONSES_NAME)
        if (hashlib.sha256(manifest).hexdigest() != PILOT_MANIFEST_SHA
                or hashlib.sha256(responses).hexdigest() != PILOT_RESPONSES_SHA):
            raise ValueError(f"Pilot checkpoint or manifest hashes disagree in {path}.")
        by_id = json.loads(responses)
        questions = {row["id"]: row["question"] for row in map(json.loads, read("cases.jsonl").splitlines())}
        return [{
            "split": "DS", "i": row["i"], "id": row["id"], "question": questions[row["id"]],
            "group": row["group"],
            "images": [row["image"]], "image_sha256": [row["diagram_sha256"]], "responses": by_id[row["id"]],
        } for row in json.loads(manifest)["rows"]]


def load_helper_cache(inputs):
    # Prefer complete evaluations over individual shards and pilot-only replies.
    artifacts = [(path, load_artifact(path)) for path in artifact_paths(inputs)]
    artifacts.sort(key=lambda item: (-len(item[1]), sum("compact" not in r["responses"] for r in item[1])))
    found = {}
    for path, rows in artifacts:
        if rows:
            print(f"Helper cache {path.name}: {len(rows)} questions", flush=True)
        for row in rows:
            key = row["split"], row["id"]
            if key not in found:
                found[key] = (row, path.name)
    return found


def matching_replies(row, cached):
    prior, source = cached
    for field in ("i", "group", "question", "images"):
        if prior[field] != row[field]:
            raise ValueError(f"Cached helper {field} disagrees at {row['split']}/{row['i']} ({source}).")
    hashes = prior["image_sha256"]
    if len(hashes) != len(row["images"]) or any(
        not isinstance(digest, str) or len(digest) != 64 for digest in hashes
    ):
        raise ValueError(f"Missing cached image hashes at {row['split']}/{row['i']} ({source}).")
    replies = {
        arm: {**prior["responses"][arm], "reused_from": source} if prior["responses"].get(arm) else None
        for arm in ARMS
    }
    return hashes, replies


def checkpoint(path, split, rows):
    """Read a local journal and discard a final line torn by an interruption."""
    header = {"helper_recipe_id": HELPER_RECIPE_ID, "split": split}
    if not path.exists():
        path.write_text(json.dumps(header) + "\n", encoding="utf-8")
    with path.open("rb+") as stream:
        lines = []
        while line := stream.readline():
            if not line.endswith(b"\n"):
                if not lines:
                    raise ValueError(f"Incomplete checkpoint header in {path}.")
                stream.seek(-len(line), 1)
                stream.truncate()
                break
            lines.append(json.loads(line))
    if not lines or lines[0] != header:
        raise ValueError(f"Checkpoint settings or split disagree in {path}.")
    by_id = {row["id"]: row for row in rows}
    saved = {}
    for case in lines[1:]:
        row = by_id.get(case["id"])
        if row is None or case["id"] in saved:
            raise ValueError(f"Unknown or duplicate checkpoint question in {path}.")
        saved[case["id"]] = (case, path.name)
    return saved
