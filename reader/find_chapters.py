"""List candidate chapter ranges from supported PDF heading styles."""
import argparse
import json
from pathlib import Path
import re
import unicodedata

import pymupdf

from extract import spans


def heading(page, series):
    fonts = ("Meiryo",) if series == "bookworm" else ("Meiryo", "Tahoma-Bold")
    candidates = [span for _, _, span in spans(page)
                  if 19.2 <= span["size"] <= 19.7 and span["font"].startswith(fonts)]
    if not candidates:
        return None
    xs, ys = zip(*(s["origin"] for s in candidates))
    if max(ys) - min(ys) < 2:
        mode = "horizontal-tb"
        candidates.sort(key=lambda s: s["origin"][0])
    elif max(xs) - min(xs) < 3 and all(len(s["chars"]) == 1 for s in candidates):
        mode = "vertical-rl"
        candidates.sort(key=lambda s: s["origin"][1])
    else:
        return None
    title = "".join(c["c"] for span in candidates for c in span["chars"]).strip()
    if series == "monogatari":
        title = unicodedata.normalize("NFKC", title)
        if not re.fullmatch(r"[0-9]{3}", title):
            return None
    return title, mode, candidates[0]["font"], min(xs), min(ys)


def chapter_candidates(path, series="bookworm"):
    with pymupdf.open(path) as doc:
        starts = []
        profile = None
        for page in doc:
            match = heading(page, series)
            if match is None:
                continue
            title, mode, font, x, y = match
            first_title = "プロローグ" if series == "bookworm" else "001"
            if profile is None and title == first_title:
                profile = mode, font, x, y
            if profile is None:
                continue
            known_mode, known_font, left, top = profile
            if mode == known_mode and font == known_font and abs(x - left) < 5 and abs(y - top) < 5:
                if starts and (series == "bookworm" or int(title) == int(starts[-1]["title"]) + 1):
                    starts[-1]["last"] = page.number
                starts.append(dict(title=title, first=page.number + 1, last=None, layout=mode))
    return starts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series", choices=("bookworm", "monogatari"), default="bookworm")
    parser.add_argument("pdf", type=Path, nargs="+")
    args = parser.parse_args()
    for path in args.pdf:
        try:
            print(json.dumps(dict(pdf=str(path), candidates=chapter_candidates(path, args.series)),
                             ensure_ascii=False), flush=True)
        except (OSError, ValueError, RuntimeError) as exc:
            print(json.dumps(dict(pdf=str(path), error=str(exc)), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
