"""Render image-page candidates for staged, local YomiToku review."""
import json
from pathlib import Path

import pymupdf

from repair_pdf_library import BASE, OUTPUT

queue = OUTPUT / "ocr-queue"
inputs = queue / "input"
inputs.mkdir(parents=True, exist_ok=True)
sources = json.loads((OUTPUT / "original-text-audit.json").read_bytes())
for volume in sources:
    source = volume["file"]
    series = "bookworm" if source.startswith("asc") else "monogatari"
    key = f"{series}-{Path(source).name[:2]}"
    with pymupdf.open(BASE.parent / source) as doc:
        for entry in volume["pages"]:
            if not entry["image_without_japanese"]:
                continue
            number = entry["page"]
            image = inputs / f"{key}-{number:04}.png"
            if not image.exists():
                doc[number - 1].get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(image)
    print(key, flush=True)
