"""Run every requested Structure Perception split with reusable helper replies."""
import argparse
import importlib.metadata
import json
import subprocess
import sys
import time
from pathlib import Path

from .answers import final_case, missing_arms
from .cache import checkpoint, load_helper_cache, matching_replies
from .data import baseline_root, load_images, prepare_split
from .generate import generate_pending, load_engines
from .report import publish_zip, summarize, write_report
from .settings import ARMS, BASELINE_REVISION, HELPER_RECIPE, HELPER_RECIPE_ID
from .settings import MAX_BATCH_SIZE, MODEL_SIZES, PRIOR_DIAGRAMS, SIZES


def install_dependencies(generation=False):
    pins = {
        "huggingface-hub": "0.36.2", "math-verify": "0.3.3",
        "latex2sympy2_extended": "0.9.3", "antlr4-python3-runtime": "4.13.2",
    }
    if generation:
        pins.update({"transformers": "4.57.3", "accelerate": "1.6.0"})
    missing = []
    for package, required in pins.items():
        try:
            installed = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            installed = None
        if installed != required:
            missing.append(f"{package}=={required}")
    if missing:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)


def get_responses(rows, helper_cache, journal):
    split = rows[0]["split"]
    resumed = checkpoint(journal, split, rows)
    replies = {}
    pending = []
    for row in rows:
        prior = resumed.get(row["id"]) or helper_cache.get((split, row["id"]))
        if prior:
            row["image_sha256"], answers = matching_replies(row, prior)
        else:
            answers = dict.fromkeys(ARMS)
        if missing_arms(row, answers):
            pending.append((row, answers))
        else:
            replies[row["id"]] = answers
    return replies, pending


def finish_pending(pending, replies, journal, engines):
    pending.sort(key=lambda item: (len(item[0]["images"]), len(item[0]["question"])), reverse=True)
    pictures, hashes = load_images([row for row, _ in pending])
    for row, _ in pending:
        actual = [hashes[name] for name in row["images"]]
        if row.get("image_sha256", actual) != actual:
            raise ValueError(f"Pinned images disagree with the cached hashes for {row['id']}.")
        row["image_sha256"] = actual
    total = len(replies) + len(pending)
    with journal.open("a", encoding="utf-8", newline="\n") as stream:
        for batch in generate_pending(pending, pictures, engines):
            records = [{**row, "responses": answers} for row, answers in batch]
            stream.write("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records))
            stream.flush()
            for row, answers in batch:
                replies[row["id"]] = answers
            print(f"{pending[0][0]['split']}: {len(replies)}/{total} helper responses ready", flush=True)


def bundle(output, name, cases, summary):
    target = output / name
    write_report(target, cases, summary)
    archive = output / f"{name}.zip"
    publish_zip(archive, [target / name for name in ("summary.json", "scores.csv", "cases.jsonl")])
    return archive


def evaluate(size, splits, mode, workers, output, work, inputs=(), baseline=None):
    """Run each requested split in one invocation and export one combined bundle."""
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    helper_cache = load_helper_cache([*inputs, output])
    install_dependencies()
    root = baseline if baseline is not None else baseline_root(work)
    prefix = f"direct_prm_{size.lower()}"
    config = {
        "reason_rft_size": size, "baseline_revision": BASELINE_REVISION,
        "helper_recipe": HELPER_RECIPE, "helper_recipe_id": HELPER_RECIPE_ID,
    }
    cases_by_split, results, hardware = {}, {}, {}
    engines = []
    for split in splits:
        rows, scorer = prepare_split(root, size, split)
        journal = output / f"{prefix}_{split}_checkpoint.jsonl"
        replies, pending = get_responses(rows, helper_cache, journal)
        print(f"{size} {split}: {len(replies)} cached questions, {len(pending)} need helper generation.", flush=True)
        gpu_names, seconds = [], 0
        if pending:
            if mode == "replay":
                raise ValueError(f"{split} has {len(pending)} questions without complete helper replies.")
            if not engines:
                install_dependencies(generation=True)
                engines = load_engines(workers)
            gpu_names = [engine["name"] for engine in engines]
            started = time.monotonic()
            finish_pending(pending, replies, journal, engines)
            seconds = time.monotonic() - started

        cases = []
        for row in rows:
            row["previous_pilot_diagram"] = any(digest in PRIOR_DIAGRAMS for digest in row["image_sha256"])
            cases.append(final_case(row, replies[row["id"]], scorer))
        cases_by_split[split] = cases
        results[f"{split}_all_{SIZES[split]}"] = summarize(cases)
        if split == "DS":
            fresh = [case for case in cases if not case["previous_pilot_diagram"]]
            seen = [case for case in cases if case["previous_pilot_diagram"]]
            results["DS_diagrams_outside_both_pilots"] = summarize(fresh)
            results["DS_diagrams_in_either_pilot"] = summarize(seen)
        hardware[split] = {"gpus": gpu_names, "generation_wall_seconds": seconds,
                           "max_batch_size_per_gpu": MAX_BATCH_SIZE if gpu_names else None}
        split_views = {key: value for key, value in results.items() if key.startswith(f"{split}_")}
        bundle(output, f"{prefix}_{split}", cases, {**config, "results": split_views, "hardware": hardware[split]})

    primary = [label for label in ("ID_all_820", "DS_diagrams_outside_both_pilots") if label in results]
    summary = {
        **config, "primary_views": primary, "results": results, "hardware_by_split": hardware,
        "reason_rft_compute": "Reused eight saved generations and frozen PRM scores per question. "
                             "Their original generation and ranking costs are additional in end-to-end use.",
    }
    all_cases = [case for split in splits for case in cases_by_split[split]]
    archive = bundle(output, prefix, all_cases, summary)
    for label, view in results.items():
        print(label, view["questions"], view["accuracy_pct"], "margin met:", view["meets_3pp_margin"])
    print(f"Download {archive}")
    return archive


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", choices=MODEL_SIZES, default="7B")
    parser.add_argument("--splits", nargs="+", choices=tuple(SIZES), default=("DS", "ID"))
    parser.add_argument("--mode", choices=("auto", "replay"), default="auto")
    parser.add_argument("--gpus", type=int, choices=(1, 2), default=2)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--input", type=Path, action="append", default=[])
    parser.add_argument("--baseline-root", type=Path)
    args = parser.parse_args(argv)
    if len(set(args.splits)) != len(args.splits):
        parser.error("Select each split once.")
    evaluate(
        args.size, args.splits, args.mode, args.gpus, args.output.resolve(), args.work.resolve(),
        args.input, args.baseline_root.resolve() if args.baseline_root else None,
    )


if __name__ == "__main__":
    main()
