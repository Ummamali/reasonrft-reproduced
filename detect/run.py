"""Entry point, called by the notebook: python -m detect.run STEP --split SPLIT

  prepare  download the test data      detect  run the detectors      report  find the moves, score

detect --split pilot runs every detector of settings.DETECTORS; --split test runs the pilot's main detector (from
report_pilot_detectors.json) and settings.TEST_DETECTORS.
"""
import argparse
import json

from reason_rft.download import prepare

from .settings import DETECTORS, RESULTS, TEST_DETECTORS


def detectors_for(split):
    if split != "test":
        return list(DETECTORS)
    pilot = json.loads((RESULTS / "report_pilot_detectors.json").read_text(encoding="utf-8"))
    return list(dict.fromkeys([pilot["main detector"]] + TEST_DETECTORS))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["prepare", "detect", "report", "main"])
    p.add_argument("--split", default="pilot", choices=["smoke", "pilot", "test"])
    o = p.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if o.step == "prepare":
        prepare(["core"])
    elif o.step == "detect":
        from .detect import detect
        detect(o.split, detectors_for(o.split))
    elif o.step == "main":
        print("Detectors for", o.split, ":", detectors_for(o.split))
    else:
        from .report import report
        report(o.split)


if __name__ == "__main__":
    main()
