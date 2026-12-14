"""Validate and stage a chapter from an explicitly reviewed PDF page range."""
import argparse
from pathlib import Path
import re

from janome.tokenizer import Tokenizer

from extract import PACKETS, ROOT, atomic_json, make_packet
from validate import validate_packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--id", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--pages", type=int, nargs=2, metavar=("FIRST", "LAST"), required=True)
    parser.add_argument("--layout", choices=("horizontal-tb", "vertical-rl"), default="horizontal-tb")
    parser.add_argument("--facsimile", type=int, action="append", default=[],
                        help="Use a reviewed original page in place of its extracted text")
    parser.add_argument("--version", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    first, last = args.pages
    pages = range(first, last + 1)
    output = args.output.resolve()
    try:
        pdf = args.pdf.resolve(strict=True)
        if not pdf.is_relative_to(ROOT) or pdf.suffix.lower() != ".pdf":
            raise ValueError("Choose a source PDF in the workspace")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.id) or args.version < 1:
            raise ValueError("Use a lowercase packet ID and a positive version")
        if set(args.facsimile) - set(pages):
            raise ValueError("Facsimile pages must fall within the chapter range")
        if output.is_relative_to(PACKETS) or output.name != f"{args.id}.v{args.version}.json":
            raise ValueError("Use a staging directory and name the output ID.vVERSION.json")
        packet = make_packet(args.id, Tokenizer(), file=pdf, title=args.title, page_numbers=pages,
                             mode=args.layout, version=args.version, facsimiles=args.facsimile)
        validate_packet(packet)
        output.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(output, packet, immutable=True)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"{output}: {len(packet['sentences'])} sentences, "
          f"{len(packet.get('facsimiles', []))} original pages")


if __name__ == "__main__":
    main()
