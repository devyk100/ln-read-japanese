"""Source and validation regressions for the pilot."""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import os

import pymupdf
from fontTools.ttLib import TTCollection

from extract import horizontal, source
from recover import recover_meiryo, reverse_cmap
from serve import PACKETS, load
from validate import validate_packet, validate_result


def source_checks():
    with pymupdf.open(source("asc*", "01")) as doc:
        last_page_line = horizontal(doc[18])[-1]
        next_page_line = horizontal(doc[19])[0]
        assert not next_page_line[2]
        text = "".join(c["c"] for c in last_page_line[0] + next_page_line[0])
        assert "目に映る全てのものが" in text
        assert not doc[9].get_text().strip()

    with pymupdf.open(source("asc*", "32")) as doc:
        font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/meiryo.ttc"
        font = TTCollection(font_path).fonts[0]
        cmap = reverse_cmap(font)
        for page_number, expected in {
            15: "エーレンフェスト寮の会議室の扉が開くと、",
            16: "ラザファムは早朝からユストクスに呼びつけられ、",
        }.items():
            page = doc[page_number - 1]
            raw = page.get_text()
            assert expected not in raw.replace("\n", "")
            recovered, omissions = recover_meiryo(page, font, cmap)
            cols = defaultdict(list)
            for char, (x, y), _, size in recovered:
                if 12 < size < 18:
                    cols[round(x / 2) * 2].append((y, char))
            assert "".join(c for _, c in sorted(cols[max(cols)])).startswith(expected)
            assert not any(k.startswith("gid") for k in omissions)


def packet_checks():
    entries = load(PACKETS / "manifest.json")["packets"]
    for entry in entries:
        validate_packet(load(PACKETS / entry["file"]))
    packet = load(PACKETS / entries[0]["file"])
    data = {k: packet[k] for k in ("id", "version", "schema", "sha256")}
    # Shape-only fixtures. No prose is written into the published annotations.
    data["sentences"] = [
        {"id": s["id"], "translation": "Validation fixture", "explanation": "Validation fixture",
         "words": [{"id": t["id"], "gloss": "Fixture"} for t in s["tokens"] if "id" in t]}
        for s in packet["sentences"]
    ]
    validate_result(packet, data)
    for field, invalid in (
        ("version", 0),
        ("sentences", data["sentences"][:-1]),
        ("sentences", [{**data["sentences"][0], "citations": [data["sentences"][1]["id"]]},
                       *data["sentences"][1:]]),
        ("sentences", [{**data["sentences"][0], "words": []}, *data["sentences"][1:]]),
    ):
        bad = deepcopy(data)
        bad[field] = invalid
        try:
            validate_result(packet, bad)
        except ValueError:
            continue
        raise AssertionError(f"Accepted invalid {field}")


if __name__ == "__main__":
    source_checks()
    packet_checks()
    print("Source and packet checks passed")
