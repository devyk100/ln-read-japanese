"""Add reviewed invisible OCR to pages with no existing PDF text."""
import argparse
from pathlib import Path
import re

import pymupdf

from repair_pdf_library import compare


def merge(source, target, pages):
    if source.resolve() == target.resolve():
        raise ValueError("Use a separate output PDF.")
    candidate = target.with_suffix(".candidate.pdf")
    with pymupdf.open(source) as book:
        for number, path in pages:
            page = book[number - 1]
            if page.get_texttrace():
                raise ValueError(f"Page {number} already has a text layer.")
            with pymupdf.open(path) as layer:
                if len(layer) != 1:
                    raise ValueError(f"Expected a single OCR page in {path}.")
                ocr = layer[0]
                # YomiToku exports invisible text using zero opacity. Use
                # PDF's explicit invisible text mode for the merged copy.
                for xref in ocr.get_contents():
                    content = layer.xref_stream(xref)
                    layer.update_stream(xref, re.sub(rb"(?m)^BT\s", b"BT 3 Tr ", content))
                ocr = layer.reload_page(ocr)
                glyphs = ocr.get_texttrace()
                if not glyphs or any(span["type"] != 3 for span in glyphs):
                    raise ValueError(f"{path} needs an invisible, non-empty text layer.")
                if abs(ocr.rect.width / ocr.rect.height - page.rect.width / page.rect.height) > .003:
                    raise ValueError(f"Page {number} and OCR aspect ratios differ.")
                for xref in {image[0] for image in ocr.get_images()}:
                    ocr.delete_image(xref)
                page.show_pdf_page(page.rect, layer, 0, keep_proportion=False)
                if not page.get_text().strip():
                    raise ValueError(f"Page {number} still has no extractable text.")
        book.save(candidate)
    compare(source, candidate)
    candidate.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--page", nargs=2, action="append", required=True, metavar=("NUMBER", "OCR_PDF"))
    args = parser.parse_args()
    merge(args.source, args.target, [(int(number), Path(path)) for number, path in args.page])
