"""Reusable chapter extraction, illustration tracking, and manifest management for Hydrogen High."""
import hashlib
import json
import re
import sys
from pathlib import Path

import pymupdf
from janome.tokenizer import Tokenizer

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
PACKETS = BASE / "packets"
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from extract import atomic_json, horizontal, lookup_tokens, ruby_ranges, sentence_ranges, spans
from validate import validate_packet

_TOKENIZER = None


def get_tokenizer():
    global _TOKENIZER
    if _TOKENIZER is None:
        _TOKENIZER = Tokenizer()
    return _TOKENIZER


def is_normal_char(cp):
    return (
        cp < 0x80
        or 0x2000 <= cp <= 0x26FF
        or 0x3000 <= cp <= 0x30FF
        or 0x4E00 <= cp <= 0x9FFF
        or 0xFF00 <= cp <= 0xFFEF
    )


def vertical_ruby_ranges(chars, ruby_spans):
    """Align vertical ruby spans to base glyphs using visual centers."""
    readings = []
    centers = [(c["bbox"][1] + c["bbox"][3]) / 2 for c in chars]
    for span in sorted(ruby_spans, key=lambda s: s["bbox"][1]):
        r_top, r_bot = span["bbox"][1], span["bbox"][3]
        indices = [i for i, ctr in enumerate(centers) if r_top + 4.0 <= ctr <= r_bot - 4.0]
        if not indices and centers:
            mid = (r_top + r_bot) / 2
            nearest = min(range(len(chars)), key=lambda i: abs(centers[i] - mid))
            if abs(centers[nearest] - mid) < 16.0:
                indices = [nearest]
        if indices:
            if readings and indices[0] < readings[-1]["end"]:
                continue
            readings.append({
                "start": indices[0],
                "end": indices[-1] + 1,
                "reading": "".join(c["c"] for c in span["chars"]),
            })
    return readings


def check_pages_clean(doc, page_numbers):
    """Verify sampled/target pages have clean Japanese text without CMap/ToUnicode corruption."""
    bad = 0
    total = 0
    for pno in page_numbers:
        txt = doc[pno - 1].get_text()
        for ch in txt:
            if ch.isspace():
                continue
            total += 1
            if not is_normal_char(ord(ch)):
                bad += 1
    return bad <= max(2, total * 0.005), bad, total


def vertical_with_ruby(page):
    """Extract vertical-rl columns and pair vertical ruby spans (placed to the right of each column)."""
    groups = {}
    ruby_chars = []
    for _, _, span in spans(page):
        if span["size"] < 10:
            for ch in span["chars"]:
                if ch["c"].strip():
                    ruby_chars.append(ch)
        elif 10 < span["size"] < 18:
            for char in span["chars"]:
                col = round(char["bbox"][0] / 2.5) * 2.5
                groups.setdefault(col, []).append(char)

    # Group contiguous ruby chars into spans along each ruby x-column
    ruby_cols = {}
    for ch in ruby_chars:
        rcol = round(ch["bbox"][0] / 2.5) * 2.5
        ruby_cols.setdefault(rcol, []).append(ch)
    ruby_spans = []
    for rcol, rchars in ruby_cols.items():
        rchars.sort(key=lambda c: c["bbox"][1])
        run = []
        for ch in rchars:
            if run and ch["bbox"][1] - run[-1]["bbox"][3] > 5.0:
                ruby_spans.append({
                    "chars": run,
                    "x": sum(c["bbox"][0] for c in run) / len(run),
                    "bbox": [min(c["bbox"][0] for c in run), min(c["bbox"][1] for c in run),
                             max(c["bbox"][2] for c in run), max(c["bbox"][3] for c in run)],
                })
                run = []
            run.append(ch)
        if run:
            ruby_spans.append({
                "chars": run,
                "x": sum(c["bbox"][0] for c in run) / len(run),
                "bbox": [min(c["bbox"][0] for c in run), min(c["bbox"][1] for c in run),
                         max(c["bbox"][2] for c in run), max(c["bbox"][3] for c in run)],
            })

    sorted_cols = sorted(groups.items(), reverse=True)
    col_xs = [sum(c["bbox"][0] for c in chars) / len(chars) for _, chars in sorted_cols]
    col_rubies = [[] for _ in sorted_cols]
    for rspan in ruby_spans:
        # Ruby sits to the right of its base column (+10 to +24pt)
        candidates = [(i, rspan["x"] - cx) for i, cx in enumerate(col_xs) if 8 <= rspan["x"] - cx <= 25]
        if candidates:
            best_i = min(candidates, key=lambda item: item[1])[0]
            col_rubies[best_i].append(rspan)

    result = []
    for (_, chars), rlist in zip(sorted_cols, col_rubies):
        chars = sorted(chars, key=lambda c: c["bbox"][1])
        starts = len(chars) > 1 and (chars[0]["bbox"][1] > 82 or chars[0]["c"] == "\u3000")
        result.append((chars, rlist, starts))
    return result


def discover_bookworm_chapters(doc):
    """Discover Bookworm horizontal chapters using size>=18 heading spans."""
    chapters = []
    front_done = False
    for pno in range(1, len(doc) + 1):
        page = doc[pno - 1]
        d = page.get_text("dict")
        heading_spans = []
        body_chars = 0
        for b in d["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    t = s["text"].strip()
                    if not t:
                        continue
                    if s["size"] >= 18:
                        heading_spans.append((round(s["origin"][1], 1), s["origin"][0], t))
                    elif 10 < s["size"] < 18:
                        body_chars += len(t)
        if heading_spans:
            # Group top heading lines
            first_y = heading_spans[0][0]
            title = "".join(t for y, _, t in sorted(heading_spans) if abs(y - first_y) < 30)
            if "第一部" in title or "第二部" in title or "第三部" in title or "第四部" in title or "第五部" in title:
                continue
            if title == "目次":
                continue
            if not front_done and body_chars < 50 and title != "あとがき":
                continue
            front_done = True
            chapters.append({"title": title, "start": pno})
    for i, ch in enumerate(chapters):
        ch["end"] = chapters[i + 1]["start"] - 1 if i + 1 < len(chapters) else len(doc)
    return chapters


def discover_monogatari_sections(doc):
    """Discover Monogatari vertical sections (001, 002, ...) or chapter headings."""
    sections = []
    for pno in range(1, len(doc) + 1):
        page = doc[pno - 1]
        d = page.get_text("dict")
        large = []
        body_chars = 0
        for b in d["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    t = s["text"].strip()
                    if not t:
                        continue
                    if s["size"] >= 17.5:
                        large.append((round(s["origin"][0], 1), round(s["origin"][1], 1), t))
                    elif 10 < s["size"] < 18:
                        body_chars += len(t)
        if large and body_chars > 50:
            title = "".join(t for _, _, t in large)
            # Normalize full-width digits if any
            if re.fullmatch(r"[0-9０-９]{2,3}", title) or title in ("プロローグ", "エピローグ", "あとがき"):
                sections.append({"title": title, "start": pno})
    for i, sec in enumerate(sections):
        sec["end"] = sections[i + 1]["start"] - 1 if i + 1 < len(sections) else len(doc)
    return sections


def extract_chapter_packet(
    pdf_path,
    packet_id,
    title,
    page_numbers,
    mode,
    version=1,
    names=None,
):
    """Extract a chapter packet with ruby, tokens, and illustration page anchors."""
    file = Path(pdf_path).resolve()
    digest = hashlib.file_digest(file.open("rb"), "sha256").hexdigest()
    tokenizer = get_tokenizer()
    paragraphs = []
    illustrations = []
    with pymupdf.open(file) as doc:
        ok, bad, total = check_pages_clean(doc, page_numbers)
        if not ok:
            raise ValueError(f"Corrupted text on {file.name} pp.{page_numbers[0]}-{page_numbers[-1]} (bad={bad}/{total})")
        for pno in page_numbers:
            page = doc[pno - 1]
            has_img = len(page.get_images()) > 0
            lines = horizontal(page) if mode == "horizontal-tb" else vertical_with_ruby(page)
            if has_img:
                illustrations.append({
                    "page": pno,
                    "afterBlock": len(paragraphs),
                    "inline": bool(lines),
                })
            for chars, ruby, starts in lines:
                if starts or not paragraphs:
                    paragraphs.append([])
                r_list = ruby_ranges(chars, ruby, mode) if mode == "horizontal-tb" else vertical_ruby_ranges(chars, ruby)
                readings = {r["start"]: r for r in r_list}
                for i, char in enumerate(chars):
                    paragraphs[-1].append((char["c"], pno, readings.get(i)))
    sentences = []
    for block, chars in enumerate(paragraphs, 1):
        text = "".join(c[0] for c in chars)
        for start, end in sentence_ranges(text):
            segment = text[start:end]
            if not segment.strip():
                continue
            ident = f"{packet_id}.s{len(sentences)+1:03}"
            ruby = [
                {"start": i, "end": min(len(segment), i + r["end"] - r["start"]), "reading": r["reading"]}
                for i, (_, _, r) in enumerate(chars[start:end])
                if r and i < len(segment)
            ]
            # Strip any ruby that crosses a token or is empty? First tokenize, then verify.
            tokens = lookup_tokens(tokenizer, segment, ruby, ident, names)
            sentences.append(dict(
                id=ident,
                block=block,
                writingMode=mode,
                text=segment,
                pages=list(dict.fromkeys(c[1] for c in chars[start:end])),
                ruby=ruby,
                tokens=tokens,
            ))
    pkt = dict(
        id=packet_id,
        version=version,
        schema=1,
        title=title,
        source=file.relative_to(ROOT).as_posix(),
        sha256=digest,
        pages=list(page_numbers),
        sentences=sentences,
    )
    if illustrations:
        pkt["illustrations"] = illustrations
    validate_packet(pkt)
    return pkt


def publish_packet(packet):
    """Atomically publish packet JSON and update reader/packets/manifest.json."""
    validate_packet(packet)
    filename = f"{packet['id']}.v{packet['version']}.json"
    atomic_json(PACKETS / filename, packet, immutable=True)
    index = PACKETS / "manifest.json"
    entries = json.loads(index.read_text(encoding="utf-8"))["packets"] if index.exists() else []
    entry = dict(
        id=packet["id"],
        version=packet["version"],
        file=filename,
        sha256=packet["sha256"],
        sentences=len(packet["sentences"]),
    )
    for i, previous in enumerate(entries):
        if previous["id"] == packet["id"]:
            entries[i] = entry
            break
    else:
        entries.append(entry)
    atomic_json(index, dict(schema=1, packets=entries))
    return PACKETS / filename
