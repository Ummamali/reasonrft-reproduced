"""Build a local snapshot of the notebook and its source package."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    root = Path(__file__).resolve().parent.parent
    output = root / "counting_tool_sft" / "counting_tool_sft_source.zip"
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.write(root / "counting_tool_sft.ipynb", "counting_tool_sft.ipynb")
        for dirname in ("counting_tool_sft", "counting", "reason_rft"):
            for path in sorted((root / dirname).iterdir()):
                if path.is_file() and path.suffix in (".py", ".txt", ".md"):
                    archive.write(path, path.relative_to(root).as_posix())
    print(output)


if __name__ == "__main__":
    main()
