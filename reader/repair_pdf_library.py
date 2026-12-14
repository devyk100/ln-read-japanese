"""Run the repair across the source library and publish checked copies."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path

import pymupdf

from repair_pdf_maps import repair

BASE = Path(__file__).resolve().parent
OUTPUT = BASE / "pdf-recovery"


def compare(source, candidate):
    matrix = pymupdf.Matrix(.5, .5)
    with pymupdf.open(source) as original, pymupdf.open(candidate) as repaired:
        if len(original) != len(repaired):
            raise ValueError("Page count changed")
        for before, after in zip(original, repaired):
            if (before.rect != after.rect or before.rotation != after.rotation or
                    before.get_pixmap(matrix=matrix).samples != after.get_pixmap(matrix=matrix).samples):
                raise ValueError(f"Rendering changed on page {before.number + 1}")


def run(retry, only):
    OUTPUT.mkdir(exist_ok=True)
    report = OUTPUT / "font-repair-results.jsonl"
    completed = {}
    if report.exists():
        for line in report.read_text(encoding="utf8").splitlines():
            record = json.loads(line)
            completed[record["id"]] = record
    inventory = json.loads((BASE.parent / "reader-source-audit.json").read_bytes())
    with report.open("a", encoding="utf8") as journal:
        for volume in inventory:
            source = BASE.parent / volume["file"]
            series = "bookworm" if volume["file"].startswith("asc") else "monogatari"
            key = f"{series}-{source.name[:2]}"
            if only and key not in only:
                continue
            target = OUTPUT / f"{key}.pdf"
            prior = completed.get(key, {}).get("status")
            if not retry and (prior == "no verified changes" or (prior == "published" and target.exists())):
                continue
            base = target if target.exists() else source
            candidate = OUTPUT / f"{key}.candidate.pdf"
            details = StringIO()
            entry = {"id": key, "pages": volume["pages"]}
            try:
                with redirect_stdout(details):
                    changes = repair(base, candidate)
                if changes:
                    compare(source, candidate)
                    candidate.replace(target)
                entry.update(status="published" if changes else "no verified changes",
                             font_maps=changes, glyph_mappings=len(details.getvalue().splitlines()))
            except (OSError, RuntimeError, ValueError) as error:
                entry.update(status="failed", error=str(error))
            journal.write(json.dumps(entry) + "\n")
            journal.flush()
            print(entry, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry-all", action="store_true")
    parser.add_argument("--only", nargs="+", metavar="VOLUME")
    args = parser.parse_args()
    run(args.retry_all, args.only)
