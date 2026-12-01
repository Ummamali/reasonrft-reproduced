"""Rebuild improvement_code.zip. Run after editing code here or in rrft: python improvement/build_zip.py"""
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
with zipfile.ZipFile(here / "improvement_code.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for folder in (here.parent / "rrft", here):
        for file in sorted(folder.glob("*.py")):
            if file.name != "build_zip.py":
                z.write(file, f"{folder.name}/{file.name}")
