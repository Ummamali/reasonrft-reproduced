"""Save and read model answers. One .jsonl file per run, one line per question."""
import json
import os
import shutil
from pathlib import Path

from .config import JOBS, META, PREDS
from .questions import count_questions


def read_predictions(path):
    """Answers by question position. Skips a line cut off when a session was killed."""
    found = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
                found[record["i"]] = record
            except (ValueError, KeyError):
                pass
    return found


def write_predictions(path, predictions):
    """Write the whole file. A temporary file keeps the old one safe until the new one is complete."""
    lines = [json.dumps(predictions[i], ensure_ascii=False) + "\n" for i in sorted(predictions)]
    temp = path.with_suffix(".tmp")
    temp.write_text("".join(lines), encoding="utf-8")
    temp.replace(path)


def append_predictions(path, questions, results):
    with path.open("a", encoding="utf-8") as f:
        for q, (text, reason) in zip(questions, results):
            record = {"i": q["i"], "id": q["id"], "pred": text, "finish": reason}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def job_complete(job):
    """True if every question of every run has an answer."""
    for run_id, benchmark in job["runs"].items():
        if len(read_predictions(PREDS / f"{run_id}.jsonl")) < count_questions(job, benchmark):
            return False
    return True


def restore_previous_session():
    """Copy answers from an earlier notebook version attached as a Kaggle input."""
    if not os.path.isdir("/kaggle/input"):
        return
    for source in Path("/kaggle/input").rglob("preds/*.jsonl"):
        target = PREDS / source.name
        ours, theirs = read_predictions(target), read_predictions(source)
        if len(theirs) > len(ours):
            target.parent.mkdir(parents=True, exist_ok=True)
            write_predictions(target, {**theirs, **ours})
            print(f"Restored {source.name}: {len(theirs)} answers")
    # Also copy which model version and settings produced those answers.
    for source in Path("/kaggle/input").rglob("meta/*.json"):
        target = META / source.name
        if source.stem in JOBS and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, target)
