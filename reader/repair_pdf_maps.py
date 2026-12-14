"""Restore missing Meiryo CMap entries when the embedded glyph is verified."""
import argparse
from io import BytesIO
import os
from pathlib import Path
import re
import unicodedata

from fontTools.ttLib import TTCollection, TTFont, TTLibError
import pymupdf

from recover import reverse_cmap


def suspect(value):
    return (value in (0, 0xfffd) or 0x0800 <= value <= 0x0dff or
            0x2400 <= value <= 0x243f or 0xe000 <= value <= 0xf8ff)


def outline(font, name):
    glyphs = font["glyf"]
    coordinates, endpoints, flags = glyphs[name].getCoordinates(glyphs)
    return list(coordinates), endpoints, [flag & 1 for flag in flags]


def repair(source, target, reviewed=None):
    font_folder = Path(os.environ["WINDIR"]) / "Fonts"
    font_files = {
        "Meiryo": ("meiryo.ttc", 0),
        "Meiryo-Bold": ("meiryob.ttc", 0),
        "MS-Mincho": ("msmincho.ttc", 0),
        "MS-PMincho": ("msmincho.ttc", 1),
        "MS-Gothic": ("msgothic.ttc", 0),
        "MS-PGothic": ("msgothic.ttc", 2),
        "Tahoma": ("tahoma.ttf", None),
    }
    references = {}
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".partial.pdf")
    changed = 0
    with pymupdf.open(source) as doc:
        fonts = {}
        missing = {family: set() for family in font_files}
        used = {family: {} for family in font_files}
        for page in doc:
            for entry in page.get_fonts():
                family = entry[3].split("+")[-1].removesuffix("-Identity-H")
                if family in font_files and entry[5] == "Identity-H":
                    fonts[entry[0]] = family
            for span in page.get_texttrace():
                family = span["font"]
                if family in missing:
                    for cp, gid, *_ in span["chars"]:
                        if suspect(cp) or cp == gid:
                            missing[family].add(gid)
                        elif gid >= 0:
                            used[family].setdefault(gid, cp)
        for xref, family in sorted(fonts.items()):
            checked = set((reviewed or {}).get(xref, set()))
            descendants = doc.xref_get_key(xref, "DescendantFonts")[1]
            descendant = re.fullmatch(r"\[\s*(\d+) 0 R\s*\]", descendants)
            identity = (doc.xref_get_key(int(descendant[1]), "CIDToGIDMap")[1] == "/Identity"
                        if descendant else bool(re.search(r"/CIDToGIDMap\s*/Identity\b", descendants)))
            if not identity:
                continue
            if family not in references:
                fname, fidx = font_files[family]
                fpath = font_folder / fname
                reference = TTFont(fpath) if fidx is None else TTCollection(fpath).fonts[fidx]
                references[family] = reference, reverse_cmap(reference)
            font, cmap = references[family]
            kind, ref = doc.xref_get_key(xref, "ToUnicode")
            if kind != "xref":
                continue
            stream = int(ref.split()[0])
            mapping = doc.xref_stream(stream)
            try:
                subset = TTFont(BytesIO(doc.extract_font(xref)[-1]))
                subset["glyf"]
            except (TTLibError, KeyError):
                continue

            def expected_cp(gid):
                if gid < 0 or gid >= min(font["maxp"].numGlyphs, subset["maxp"].numGlyphs):
                    return None
                name = font.getGlyphName(gid)
                choices = cmap[name]
                if len(choices) != 1:
                    if "〜" in choices and choices <= {"〜", "～", "~"}:
                        choices = {"〜"}
                    else:
                        return None
                return ord(next(iter(choices)))

            def verified_cp(gid):
                cp = expected_cp(gid)
                if cp is None:
                    return None
                name = font.getGlyphName(gid)
                try:
                    shape = outline(font, name)
                    if not shape[0] or shape != outline(subset, subset.getGlyphName(gid)):
                        return None
                except (TTLibError, KeyError, IndexError):
                    return None
                return cp

            def resolve(gid, value):
                cp = verified_cp(gid)
                if cp is None or cp == value:
                    return value
                print(f"font {xref}, glyph {gid}: {chr(cp)}")
                return cp

            # Flag any used GID whose current ToUnicode value disagrees with the verified outline.
            for gid, cur_cp in used[family].items():
                if gid in checked or cur_cp > 0xffff:
                    continue
                exp_cp = expected_cp(gid)
                if exp_cp and unicodedata.normalize("NFKC", chr(cur_cp)) != unicodedata.normalize("NFKC", chr(exp_cp)):
                    if verified_cp(gid) == exp_cp:
                        checked.add(gid)

            def recover_block(match):
                def entry(item):
                    gid = int(item[1], 16)
                    value = int(item[2], 16)
                    fixed = resolve(gid, value) if suspect(value) or gid in checked else value
                    return f"<{gid:04X}> <{fixed:04X}>".encode() if fixed != value else item[0]

                return re.sub(rb"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", entry, match[0])

            def recover_ranges(match):
                # Keep existing range mappings for unsupported forms.
                lines = match[1].strip().splitlines()
                rewritten = []
                for line in lines:
                    item = re.fullmatch(rb"\s*<([\da-fA-F]{4})>\s*<([\da-fA-F]{4})>\s*<([\da-fA-F]{4})>\s*", line)
                    if not item:
                        rewritten.append(line)
                        continue
                    first, last, start = (int(part, 16) for part in item.groups())
                    values = range(start, start + last - first + 1)
                    if not checked.intersection(range(first, last + 1)) and not any(map(suspect, values)):
                        rewritten.append(line)
                        continue
                    replacements = [resolve(gid, value) if suspect(value) or gid in checked else value
                                    for gid, value in zip(range(first, last + 1), values)]
                    if replacements == list(values):
                        rewritten.append(line)
                        continue
                    rewritten.extend(f"<{gid:04X}><{gid:04X}><{value:04X}>".encode()
                                     for gid, value in zip(range(first, last + 1), replacements))
                if rewritten == lines:
                    return match[0]
                return b"\n".join(str(len(chunk)).encode() + b" beginbfrange\n" +
                                  b"\n".join(chunk) + b"\nendbfrange"
                                  for offset in range(0, len(rewritten), 100)
                                  if (chunk := rewritten[offset:offset + 100]))

            fixed = re.sub(rb"beginbfchar\b.*?endbfchar", recover_block, mapping, flags=re.S)
            fixed = re.sub(rb"\d+\s+beginbfrange\b(.*?)endbfrange", recover_ranges, fixed, flags=re.S)
            unknown = missing[family] | checked
            if unknown:
                covered = set()
                for block in re.findall(rb"beginbfchar\b(.*?)endbfchar", fixed, re.S):
                    covered.update(int(gid, 16) for gid in re.findall(rb"(?m)^\s*<([\da-fA-F]{4})>", block))
                for block in re.findall(rb"beginbfrange\b(.*?)endbfrange", fixed, re.S):
                    for first, last in re.findall(rb"(?m)^\s*<([\da-fA-F]{4})>\s*<([\da-fA-F]{4})>", block):
                        covered.update(range(int(first, 16), int(last, 16) + 1))
                additions = []
                for gid in sorted(unknown - covered):
                    if gid < 0:
                        continue
                    value = resolve(gid, 0)
                    if value:
                        additions.append(f"<{gid:04X}> <{value:04X}>".encode())
                for offset in range(0, len(additions), 100):
                    chunk = additions[offset:offset + 100]
                    block = str(len(chunk)).encode() + b" beginbfchar\n" + b"\n".join(chunk) + b"\nendbfchar\n"
                    fixed = fixed.replace(b"endcmap", block + b"endcmap", 1)
            if fixed != mapping:
                changed += 1
                doc.update_stream(stream, fixed)
        if changed:
            doc.save(temporary)
    if changed:
        temporary.replace(target)
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--glyph", nargs=2, action="append", default=[], metavar=("FONT_XREF", "GLYPH_ID"))
    args = parser.parse_args()
    if args.source.resolve() == args.target.resolve():
        parser.error("Use a separate output PDF.")
    reviewed = {}
    for xref, gid in args.glyph:
        reviewed.setdefault(int(xref, 0), set()).add(int(gid, 0))
    repair(args.source, args.target, reviewed)
