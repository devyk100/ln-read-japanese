"""Hydrogen extension for Monogatari vertical ruby extraction without touching Sol's extract.py."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT / "reader") not in sys.path:
    sys.path.insert(0, str(ROOT / "reader"))

import extract
from janome.tokenizer import Tokenizer


def vertical_readings_relaxed(chars, small):
    ruby_x = chars[0]["bbox"][0] + 16
    runs = []
    for glyph in sorted((c for c in small if abs(c["bbox"][0] - ruby_x) < 3 and c["c"] not in ("呿", "﹅", "﹆", "•")), key=lambda c: c["origin"][1]):
        if not runs or glyph["origin"][1] - runs[-1][-1]["origin"][1] > 13.5:
            runs.append([])
        runs[-1].append(glyph)
    readings = []

    def find_options(allow_kana):
        pat = r"[A-Za-z0-9\u0370-\u03ff\u3400-\u9fff々〆〇ぁ-んァ-ヶー]+" if allow_kana else r"[\u3400-\u9fff々]+"
        opts = []
        for start in range(len(chars)):
            if readings and start < readings[-1]["end"]:
                continue
            for end in range(start + 1, min(start + (8 if allow_kana else 5), len(chars)) + 1):
                base = "".join(c["c"] for c in chars[start:end])
                if not re.fullmatch(pat, base):
                    break
                orig_mid = (chars[start]["origin"][1] + chars[end - 1]["origin"][1]) / 2
                bbox_mid = (chars[start]["bbox"][1] + chars[end - 1]["bbox"][1]) / 2 + 13
                center_error = min(abs(orig_mid - midpoint), abs(bbox_mid - midpoint))
                span_h = chars[end - 1]["origin"][1] - chars[start]["origin"][1] + 15
                if center_error < 7.5:
                    opts.append((center_error + 0.15 * abs(span_h - (last - first + 7.5)), start, end))
        return opts

    for run in runs:
        first, last = run[0]["origin"][1], run[-1]["origin"][1]
        midpoint = (first + last) / 2
        options = find_options(False) or find_options(True)
        if not options:
            raise ValueError(f"Select a facsimile or review unmatched vertical ruby at y={midpoint:.1f}")
        _, start, end = min(options)
        readings.append(dict(start=start, end=end, reading="".join(g["c"] for g in run)))
    return readings


def make_vertical_packet(packet_id: str, pdf_path: Path, title: str, pages: range, version: int = 1, facsimiles=(), extra_names=None):
    orig_vr = extract.vertical_readings
    orig_lt = extract.lookup_tokens
    extract.vertical_readings = vertical_readings_relaxed

    mono_names = {
        "戦場ヶ原": "センジョウガハラ",
        "ひたぎ": "ヒタギ",
        "阿良々木": "アララギ",
        "羽川": "ハネカワ",
        "忍野": "オシノ",
        "八九寺": "ハチクジ",
        "真宵": "マヨイ",
        "神原": "カンバル",
        "駿河": "スルガ",
        "千石": "センゴク",
        "撫子": "ナデコ",
        "メメ": "メメ",
        "忍": "シノブ",
    }
    if extra_names:
        mono_names.update(extra_names)

    def lookup_with_names(tokenizer, text, readings, sentence_id, names=None):
        merged = dict(mono_names)
        if names:
            merged.update(names)
        return orig_lt(tokenizer, text, readings, sentence_id, merged)

    extract.lookup_tokens = lookup_with_names
    try:
        pkt = extract.make_packet(
            packet_id,
            Tokenizer(),
            file=pdf_path,
            title=title,
            page_numbers=pages,
            mode="vertical-rl",
            version=version,
            facsimiles=facsimiles,
        )
    finally:
        extract.vertical_readings = orig_vr
        extract.lookup_tokens = orig_lt
    return pkt
