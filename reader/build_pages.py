"""Build a static copy of the PDF reader for GitHub Pages."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copy2, copytree

from serve import WEB, inventory, original_library, volume_pdf


def build(target):
    volumes = {key: volume_pdf(key, row) for key, row in inventory().items()}
    for pdf in volumes.values():
        if not pdf.is_file():
            raise FileNotFoundError(pdf)

    viewer = WEB / "pdfjs"
    total = sum(pdf.stat().st_size for pdf in volumes.values())
    total += sum(path.stat().st_size for path in viewer.rglob("*") if path.is_file())
    if total >= 1_000_000_000:
        raise ValueError("The reader and PDFs exceed the GitHub Pages site size limit.")

    target.mkdir(parents=True)
    copytree(viewer, target / "pdfjs")
    (target / "pdf").mkdir()
    for key, file in volumes.items():
        copy2(file, target / "pdf" / f"{key}.pdf")
    (target / "index.html").write_text(original_library(static=True), encoding="utf8")
    (target / ".nojekyll").touch()
    print(f"Built {len(volumes)} volumes in {target} ({total / 1_000_000:.1f} MB).")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("_site"))
    build(parser.parse_args().output)
