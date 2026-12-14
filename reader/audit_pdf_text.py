"""Count Japanese and suspect glyphs in each original PDF page."""
from pathlib import Path
import json
import re

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
JAPANESE = re.compile(r"[ぁ-ヿ㐀-鿿]")
SUSPECT = re.compile(r"[\x00\ufffd\ue000-\uf8ff]")


def audit():
    inventory = json.loads((ROOT / "reader-source-audit.json").read_bytes())
    reports = []
    for volume in inventory:
        report = {"file": volume["file"], "pages": []}
        with pymupdf.open(ROOT / volume["file"]) as doc:
            for page in doc:
                glyphs = "".join(chr(char[0]) for span in page.get_texttrace() for char in span["chars"])
                report["pages"].append({
                    "page": page.number + 1,
                    "japanese": len(JAPANESE.findall(glyphs)),
                    "suspect": len(SUSPECT.findall(glyphs)),
                    "image_without_japanese": not JAPANESE.search(glyphs) and bool(page.get_image_info()),
                })
        reports.append(report)
        print(volume["file"], len(report["pages"]), flush=True)
    target = ROOT / "reader" / "pdf-recovery" / "original-text-audit.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(reports, ensure_ascii=False), encoding="utf8")
    temporary.replace(target)


if __name__ == "__main__":
    audit()
