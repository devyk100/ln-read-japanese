"""Identify pages where a display-only night filter can safely be used."""
import json
from pathlib import Path

import pymupdf

BASE = Path(__file__).resolve().parent
audit = json.loads((BASE / "pdf-recovery" / "original-text-audit.json").read_bytes())
index = {}

def text_page(page):
    operations = {kind for kind, _ in page.get_bboxlog()}
    if operations.intersection({"fill-shade", "fill-path", "stroke-path"}):
        return False
    if "fill-image" not in operations:
        return True
    # Confirmed printed glyph used inline on Monogatari 01 p.283.
    images = page.get_image_info(hashes=True)
    return bool(images) and all(
        image["digest"].hex() == "fb97da9192e6ce17c5e45ecfeb674627"
        and max(pymupdf.Rect(image["bbox"]).width, pymupdf.Rect(image["bbox"]).height) <= 30
        for image in images
    )

for volume in audit:
    source = volume["file"]
    series = "bookworm" if source.startswith("asc") else "monogatari"
    key = f"{series}-{Path(source).name[:2]}"
    with pymupdf.open(BASE.parent / source) as doc:
        index[key] = [
            page["page"] for page in volume["pages"]
            if page["japanese"] > 0 and text_page(doc[page["page"] - 1])
        ]
# Visually reviewed monochrome story pages with printed ornamental borders.
index["monogatari-21"] = sorted(set(index["monogatari-21"]).union(range(7, 15)))
target = BASE / "web" / "pdfjs" / "web" / "text-pages.json"
temporary = target.with_suffix(".tmp")
temporary.write_text(json.dumps(index, separators=(",", ":")), encoding="utf8")
temporary.replace(target)
print(sum(map(len, index.values())), "text-only pages")
