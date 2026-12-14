"""Extract the visually reviewed pilot regions and publish immutable packets."""
import hashlib
import json
import re
from pathlib import Path

import pymupdf
from janome.tokenizer import Tokenizer

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
PACKETS = BASE / "packets"
PILOTS = {
    "bookworm-01-prologue": ("asc*", "01", "プロローグ", range(11, 15), "horizontal-tb"),
    "bookworm-01-new-life": ("asc*", "01", "新しい生活", range(15, 27), "horizontal-tb"),
    "monogatari-01-opening": ("mono*", "01", "001", range(8, 9), "vertical-rl"),
}
WORD = re.compile(r"[\w々〆ヶ]", re.UNICODE)


def source(folder, number):
    return next(ROOT.glob(f"{folder}/{number}.*.pdf"))


def atomic_json(path, obj, immutable=False):
    content = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    if immutable and path.exists() and path.read_text(encoding="utf-8") != content:
        raise ValueError(f"{path.name} already published. Increment its version before changing it.")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    tmp.replace(path)


def spans(page):
    flags = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    for block_no, block in enumerate(page.get_text("rawdict", flags=flags)["blocks"]):
        for line in block.get("lines", []):
            for span in line["spans"]:
                yield block_no, line["dir"], span


def horizontal(page):
    rows = {}
    ruby = []
    for _, _, span in spans(page):
        x, y = span["origin"]
        if span["size"] < 10:
            ruby.append(span)
        elif span["size"] < 18:
            rows.setdefault(round(y * 2) / 2, []).extend(span["chars"])
    lines = []
    for y, chars in sorted(rows.items()):
        chars.sort(key=lambda c: c["origin"][0])
        readings = [s for s in ruby if 14 < y - s["origin"][1] < 16]
        x = chars[0]["origin"][0]
        lines.append((chars, readings, x > 80))
    return lines


def vertical(page, *, reviewed_pilot=True):
    # On this PDF upright text is painted one glyph at a time with a
    # horizontal direction vector. Block geometry identifies its columns.
    groups = {}
    small = []
    for _, _, span in spans(page):
        if not reviewed_pilot and span["size"] < 10:
            small.extend(span["chars"])
        if 10 < span["size"] < 18:
            for char in span["chars"]:
                x = char["bbox"][0]
                col = round(x / 2) * 2 if reviewed_pilot else next(
                    (key for key in groups if abs(key - x) < 5), x)
                groups.setdefault(col, []).append(char)
    columns = [sorted(chars, key=lambda c: c["bbox"][1])
               for _, chars in sorted(groups.items(), reverse=True)]
    # The reviewed opening page uses an ideographic space in the middle
    # paragraph's indent. Preserve the indent through its paragraph break.
    if not reviewed_pilot:
        for char in small:
            x = char["bbox"][0]
            if not any(abs(c[0]["bbox"][0] + 16 - x) < 3 for c in columns):
                raise ValueError(f"Unmatched vertical ruby column on PDF page {page.number + 1}")
    return [(chars, [] if reviewed_pilot else vertical_readings(chars, small), len(chars) > 1 and
             (chars[0]["bbox"][1] > 82 or chars[0]["c"] == "　"))
            for chars in columns]


def vertical_readings(chars, small):
    ruby_x = chars[0]["bbox"][0] + 16
    runs = []
    for glyph in sorted((c for c in small if abs(c["bbox"][0] - ruby_x) < 3),
                        key=lambda c: c["origin"][1]):
        if not runs or glyph["origin"][1] - runs[-1][-1]["origin"][1] > 11:
            runs.append([])
        runs[-1].append(glyph)
    readings = []
    for run in runs:
        first, last = run[0]["origin"][1], run[-1]["origin"][1]
        midpoint = (first + last) / 2
        options = []
        for start in range(len(chars)):
            if readings and start < readings[-1]["end"]:
                continue
            for end in range(start + 1, min(start + 4, len(chars)) + 1):
                base = "".join(c["c"] for c in chars[start:end])
                if not re.fullmatch(r"[\u3400-\u9fff々]+", base):
                    break
                top, bottom = chars[start]["bbox"][1], chars[end - 1]["bbox"][1]
                center_error = abs((top + bottom) / 2 + 13 - midpoint)
                if center_error < 6:
                    options.append((center_error + .15 * abs(bottom - top + 15 - (last - first + 7.5)),
                                    start, end))
        if not options:
            raise ValueError(f"Select a facsimile or review unmatched vertical ruby at y={midpoint:.1f}")
        _, start, end = min(options)
        readings.append(dict(start=start, end=end, reading="".join(g["c"] for g in run)))
    return readings


def ruby_ranges(chars, spans, mode):
    readings = []
    for span in spans:
        axis = int(mode == "vertical-rl")
        if axis:
            # Meiryo's upright glyph box includes excess ascender/descender.
            # PDF glyph origins put the upright base and its ruby on one grid.
            first = span["chars"][0]["bbox"][1] - 1.4
            last = span["chars"][-1]["bbox"][1] + 7.5
            points = [c["bbox"][1] + 3.75 for c in chars]
        else:
            first = span["bbox"][0] - 1.8
            last = span["bbox"][2] + 1.8
            points = [(c["bbox"][0] + c["bbox"][2]) / 2 for c in chars]
            if last - first < 17:
                nearest = min(range(len(chars)), key=lambda i: abs(points[i] - (first + last) / 2))
                first, last = points[nearest] - 1, points[nearest] + 1
        indices = [i for i, pos in enumerate(points) if first <= pos <= last]
        if indices:
            readings.append({"start": indices[0], "end": indices[-1] + 1,
                             "reading": "".join(c["c"] for c in span["chars"])})
    return readings


def sentence_ranges(text):
    start = 0
    for match in re.finditer(r"[。！？!?]+[」』）]*|」(?=$)", text):
        end = match.end()
        if match.group().endswith("」") and end < len(text) and text[end] in "とっ":
            continue
        yield start, end
        start = end
    if start < len(text):
        yield start, len(text)


def lookup_tokens(tokenizer, text, readings, sentence_id, names=None):
    candidates = []
    offset = 0

    def tokenize_run(run, cursor):
        stop = cursor + len(run)
        for token in tokenizer.tokenize(run):
            start = text.index(token.surface, cursor, stop)
            end = start + len(token.surface)
            if start > cursor:
                candidates.append((cursor, start, None))
            candidates.append((start, end, dict(lemma=token.base_form, reading=token.reading,
                                                pos=token.part_of_speech, form=token.infl_form)))
            cursor = end
        if cursor < stop:
            candidates.append((cursor, stop, None))

    if names:
        for match in re.finditer("|".join(map(re.escape, names)), text):
            segment = match.group()
            tokenize_run(text[offset:match.start()], offset)
            candidates.append((match.start(), match.end(),
                               dict(lemma=segment, reading=names[segment], pos="名詞,固有名詞", form="*")))
            offset = match.end()
    tokenize_run(text[offset:], offset)
    # A tokenizer can split names or compounds across authored ruby. Join
    # those pieces so the HTML ruby can keep one base run.
    parts = []
    for start, end, token in candidates:
        if parts and any(r["start"] < start < r["end"] for r in readings):
            parts[-1][1] = end
            parts[-1][2].append(token)
        else:
            parts.append([start, end, [token]])
    tokens = []
    for start, end, parts in parts:
        visible = text[start:end]
        token = {"surface": visible, "start": start, "end": end}
        if WORD.search(visible):
            token.update(id=f"{sentence_id}.w{len(tokens)+1:02}",
                         candidates=[t for t in parts if t is not None])
        tokens.append(token)
    return tokens


def make_packet(packet_id, tokenizer, *, file=None, title=None, page_numbers=None,
                mode=None, version=None, facsimiles=()):
    pilot = file is None
    if pilot:
        folder, number, title, page_numbers, mode = PILOTS[packet_id]
        file = source(folder, number)
        version = 3 if mode == "vertical-rl" else 1
    with file.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    paragraphs = []
    plates = []
    with pymupdf.open(file) as doc:
        if not page_numbers or min(page_numbers) < 1 or max(page_numbers) > len(doc):
            raise ValueError("Page range is outside the PDF")
        for number in page_numbers:
            page = doc[number - 1]
            if not pilot:
                has_art = bool(page.get_image_info())
                raw = page.get_text().strip()
                if number in facsimiles or (has_art and not raw):
                    plates.append(number)
                    continue
                if has_art or not raw or re.search(r"[\u0900-\u0dff\u2400-\u243f\ue000-\uf8ff\ufffd]", raw):
                    raise ValueError(f"Page {number} needs layout or text recovery. Inspect the source page.")
                body = [s for _, _, s in spans(page) if 10 < s["size"] < 18]
                wide = sum(len(s["chars"]) for s in body
                           if len(s["chars"]) >= 5 and s["bbox"][2] - s["bbox"][0] >
                           2 * (s["bbox"][3] - s["bbox"][1]))
                total = sum(len(s["chars"]) for s in body)
                if total >= 40 and ((mode == "horizontal-tb" and wide < total / 2)
                                    or (mode == "vertical-rl" and wide > 0)):
                    raise ValueError(f"Page {number} does not match {mode}. Inspect the source layout.")
            lines = horizontal(page) if mode == "horizontal-tb" else vertical(page, reviewed_pilot=pilot)
            if not pilot and not lines:
                raise ValueError(f"No body text recovered on page {number}")
            for chars, ruby, starts in lines:
                if starts or not paragraphs:
                    paragraphs.append([])
                found = ruby if mode == "vertical-rl" else ruby_ranges(chars, ruby, mode)
                readings = {r["start"]: r for r in found}
                for i, char in enumerate(chars):
                    paragraphs[-1].append((char["c"], number, readings.get(i)))
    sentences = []
    for block, chars in enumerate(paragraphs, 1):
        text = "".join(c[0] for c in chars)
        for start, end in sentence_ranges(text):
            segment = text[start:end]
            if not segment.strip():
                continue
            ident = f"{packet_id}.s{len(sentences)+1:03}"
            ruby = [{"start": i, "end": i + r["end"] - r["start"], "reading": r["reading"]}
                    for i, (_, _, r) in enumerate(chars[start:end]) if r]
            if not pilot and mode == "vertical-rl":
                merged = []
                for reading in ruby:
                    if merged and merged[-1]["end"] == reading["start"]:
                        merged[-1]["end"] = reading["end"]
                        merged[-1]["reading"] += reading["reading"]
                    else:
                        merged.append(reading)
                ruby = merged
            if packet_id == "monogatari-01-opening":
                # The ruby glyphs on this page are split across PDF text
                # blocks, including base glyphs in neighboring blocks.
                for spelling, reading in {
                    "原ひたぎ": "はら", "囁かれる": "ささや", "儚げ": "はかな",
                    "所為": "せい", "相応しい": "ふさわ", "濫読": "らんどく",
                }.items():
                    pos = segment.find(spelling)
                    if pos >= 0:
                        length = 2 if spelling in ("所為", "相応しい", "濫読") else 1
                        ruby.append(dict(start=pos, end=pos + length, reading=reading))
                ruby.sort(key=lambda r: r["start"])
            names = {"戦場ヶ原": "センジョウガハラ", "ひたぎ": "ヒタギ"} if mode == "vertical-rl" else None
            tokens = lookup_tokens(tokenizer, segment, ruby, ident, names)
            sentences.append(dict(id=ident, block=block, writingMode=mode, text=segment,
                                  pages=list(dict.fromkeys(c[1] for c in chars[start:end])),
                                  ruby=ruby, tokens=tokens))
    packet = dict(id=packet_id, version=version, schema=1, title=title,
                  source=file.relative_to(ROOT).as_posix(), sha256=digest,
                  pages=list(page_numbers), sentences=sentences)
    if plates:
        packet["facsimiles"] = []
        for page in plates:
            if any(min(s["pages"]) < page < max(s["pages"]) for s in sentences):
                raise ValueError(f"A sentence spans facsimile page {page}. Review its placement manually.")
            after = next((s["id"] for s in reversed(sentences) if max(s["pages"]) < page), None)
            packet["facsimiles"].append(dict(page=page, after=after))
    return packet


if __name__ == "__main__":
    import argparse
    from validate import validate_packet

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", choices=PILOTS, nargs="+")
    args = parser.parse_args()
    tokenizer = Tokenizer()
    index = PACKETS / "manifest.json"
    entries = json.loads(index.read_text(encoding="utf8"))["packets"] if index.exists() else []
    for packet_id in args.packet:
        packet = make_packet(packet_id, tokenizer)
        validate_packet(packet)
        filename = f"{packet_id}.v{packet['version']}.json"
        atomic_json(PACKETS / filename, packet, immutable=True)
        entry = dict(id=packet_id, version=packet["version"], file=filename,
                     sha256=packet["sha256"], sentences=len(packet["sentences"]))
        for i, previous in enumerate(entries):
            if previous["id"] == packet_id:
                entries[i] = entry
                break
        else:
            entries.append(entry)
        atomic_json(index, dict(schema=1, packets=entries))
        print(f"{filename}: {len(packet['sentences'])} sentences")
