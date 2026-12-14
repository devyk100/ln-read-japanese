"""Prepare a compact offline dictionary index for the published pilot packets."""
import json
import tarfile
from pathlib import Path

from extract import BASE, PACKETS, atomic_json


def read_archive(path):
    with tarfile.open(path, "r:gz") as archive:
        member = next(m for m in archive.getmembers() if m.name.endswith(".json"))
        return json.load(archive.extractfile(member))


def build(archives):
    manifest = json.loads((PACKETS / "manifest.json").read_text(encoding="utf-8"))
    packets = [json.loads((PACKETS / entry["file"]).read_text(encoding="utf-8"))
               for entry in manifest["packets"]]
    surfaces, chars = set(), set()
    for packet in packets:
        for sentence in packet["sentences"]:
            chars.update(sentence["text"])
            for token in sentence["tokens"]:
                if "id" in token:
                    surfaces.add(token["surface"])
                    surfaces.update(c["lemma"] for c in token["candidates"])
    words = {}
    for entry in read_archive(archives / "jmdict-eng.tgz")["words"]:
        spellings = {k["text"] for k in entry["kanji"] + entry["kana"]} & surfaces
        if not spellings:
            continue
        for spelling in spellings:
            for kana in entry["kana"]:
                if not {"*", spelling} & set(kana["appliesToKanji"]) and spelling != kana["text"]:
                    continue
                senses = ["; ".join(g["text"] for g in sense["gloss"])
                          for sense in entry["sense"]
                          if {"*", spelling} & set(sense["appliesToKanji"])
                          and {"*", kana["text"]} & set(sense["appliesToKana"])]
                if senses:
                    words.setdefault(spelling, []).append(
                        {"reading": kana["text"], "senses": senses[:5], "common": kana["common"]})
    for entries in words.values():
        entries.sort(key=lambda x: not x["common"])
    kanji = {}
    for item in read_archive(archives / "kanjidic2-en.tgz")["characters"]:
        if item["literal"] not in chars or not item["readingMeaning"]:
            continue
        meanings, readings = [], []
        for group in item["readingMeaning"]["groups"]:
            meanings.extend(m["value"] for m in group["meanings"] if m["lang"] == "en")
            readings.extend(r["value"] for r in group["readings"] if r["type"] in ("ja_on", "ja_kun"))
        kanji[item["literal"]] = {"meanings": meanings[:4], "readings": readings,
                                   "strokes": item["misc"]["strokeCounts"][0]}
    atomic_json(BASE / "web" / "dictionary.json", {"words": words, "kanji": kanji})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    build(parser.parse_args().archives)
