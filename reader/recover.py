"""Recover Japanese glyph values from damaged Meiryo PDF text maps."""
from collections import Counter, defaultdict
from io import BytesIO
import argparse
from pathlib import Path
import os
import unicodedata

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTCollection, TTFont
import pymupdf

from extract import source


def reverse_cmap(font):
    values = defaultdict(set)
    for cp, name in font.getBestCmap().items():
        char = unicodedata.normalize("NFKC", chr(cp))
        if len(char) == 1 and not unicodedata.category(char).startswith("C"):
            values[name].add(char)
        elif not unicodedata.category(chr(cp)).startswith("C"):
            values[name].add(chr(cp))
    gsub = font["GSUB"].table
    lookups = {i for feature in gsub.FeatureList.FeatureRecord
               if feature.FeatureTag in {"vert", "vrt2"}
               for i in feature.Feature.LookupListIndex}
    vertical = defaultdict(set)
    for i in lookups:
        for sub in gsub.LookupList.Lookup[i].SubTable:
            for base, alternate in getattr(sub, "mapping", {}).items():
                vertical[alternate].update(values[base])
    values.update({name: choices for name, choices in vertical.items() if choices})
    return values


def contour(glyphset, name):
    pen = DecomposingRecordingPen(glyphset)
    glyphset[name].draw(pen)
    return pen.value


def recover_meiryo(page, font, cmap):
    embedded = [entry for entry in page.get_fonts() if "+Meiryo-Identity" in entry[3]]
    if len(embedded) != 1:
        raise ValueError("Expected exactly one supported embedded Meiryo font")
    subset = TTFont(BytesIO(page.parent.extract_font(embedded[0][0])[-1]))
    full_glyphs, subset_glyphs = font.getGlyphSet(), subset.getGlyphSet()
    resolved, chars, omissions = {}, [], Counter()
    for span in page.get_texttrace():
        if span["font"] != "Meiryo":
            omissions["other font"] += len(span["chars"])
            continue
        for _, gid, origin, bbox in span["chars"]:
            if gid not in resolved:
                name = font.getGlyphName(gid)
                options = cmap[name]
                # Keep uncertain or mismatched glyphs visible in the report.
                embedded_name = subset.getGlyphName(gid)
                matches = contour(full_glyphs, name) == contour(subset_glyphs, embedded_name)
                resolved[gid] = next(iter(options)) if matches and len(options) == 1 else None
            char = resolved[gid]
            if char is None:
                omissions[f"gid {gid}"] += 1
            chars.append((char or "�", origin, bbox, span["size"]))
    return chars, omissions


def diagnostic(volume, pages):
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/meiryo.ttc"
    font = TTCollection(font_path).fonts[0]
    cmap = reverse_cmap(font)
    with pymupdf.open(source("asc*", volume)) as doc:
        for number in pages:
            glyphs, omissions = recover_meiryo(doc[number - 1], font, cmap)
            columns = defaultdict(list)
            for char, (x, y), _, size in glyphs:
                if 12 < size < 18:
                    columns[round(x / 2) * 2].append((y, char))
            print("PDF page", number, "unresolved", dict(omissions))
            for _, col in sorted(columns.items(), reverse=True):
                print("".join(char for _, char in sorted(col)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volume")
    parser.add_argument("pages", type=int, nargs="+")
    args = parser.parse_args()
    diagnostic(args.volume, args.pages)
