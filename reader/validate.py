"""Validate coverage, span identity, and earlier-only citation references."""
import argparse
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_packet(packet):
    require(packet["schema"] == 1, "Unknown schema")
    seen = set()
    require(packet["sentences"], "Empty source packet")
    for sentence in packet["sentences"]:
        sid = sentence["id"]
        require(sid not in seen, f"Duplicate ID {sid}")
        seen.add(sid)
        text = sentence["text"]
        position = 0
        for token in sentence["tokens"]:
            start, end = token["start"], token["end"]
            require(start == position and start < end <= len(text)
                    and text[start:end] == token["surface"], f"Bad token span in {sid}")
            position = end
            if "id" in token:
                require(token["id"] not in seen and token["candidates"], f"Bad lookup in {sid}")
                seen.add(token["id"])
        require(position == len(text), f"Incomplete token coverage in {sid}")
        end = 0
        for ruby in sentence["ruby"]:
            require(end <= ruby["start"] < ruby["end"] <= len(text) and ruby["reading"],
                    f"Unusable printed ruby in {sid}: {ruby}")
            end = ruby["end"]
            require(any(t["start"] <= ruby["start"] < end <= t["end"] for t in sentence["tokens"]),
                    f"Ruby crosses a token in {sid}")
        require(sentence["pages"] and set(sentence["pages"]) <= set(packet["pages"]),
                f"Missing page anchor in {sid}")
    facsimiles = packet.get("facsimiles", [])
    expected = {}
    text_pages = {p for s in packet["sentences"] for p in s["pages"]}
    for plate in facsimiles:
        page = plate["page"]
        require(page in packet["pages"] and page not in expected and page not in text_pages,
                f"Invalid facsimile page {page}")
        after = next((s["id"] for s in reversed(packet["sentences"]) if max(s["pages"]) < page), None)
        require(plate["after"] == after, f"Wrong anchor for facsimile page {page}")
        expected[page] = after
    require(list(expected) == sorted(expected), "Facsimile pages out of order")


def check_text(obj, field, identity, optional=False):
    value = obj.get(field)
    require((optional and value is None) or (isinstance(value, str) and value.strip()),
            f"{identity} needs a nonempty {field}")


def validate_result(packet, result):
    require(all(result.get(field) == packet[field] for field in ("id", "version", "sha256", "schema")),
            "Result metadata does not match the packet")
    notes = result["sentences"]
    require(len(notes) == len(packet["sentences"]), "Sentence coverage mismatch")
    earlier = set()
    for source, note in zip(packet["sentences"], notes):
        sid = source["id"]
        require(note["id"] == sid, f"Expected sentence {sid}")
        check_text(note, "translation", sid)
        check_text(note, "explanation", sid)
        references = note.get("citations", [])
        require(isinstance(references, list) and len(references) == len(set(references))
                and set(references) <= earlier, f"Invalid or later citation in {sid}")
        earlier.add(sid)
        ids = [t["id"] for t in source["tokens"] if "id" in t]
        words = note["words"]
        require([w["id"] for w in words] == ids, f"Word coverage mismatch for {sid}")
        for word in words:
            for field in ("gloss", "reading", "inflection", "kanji"):
                check_text(word, field, word["id"], optional=field != "gloss")
        for phrase in note.get("expressions", []):
            ids_in_phrase = phrase["words"]
            require(isinstance(ids_in_phrase, list) and ids_in_phrase and
                    [word_id for word_id in ids if word_id in ids_in_phrase] == ids_in_phrase,
                    f"Invalid expression span in {sid}")
            check_text(phrase, "explanation", sid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("result", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        packet = json.loads(args.packet.read_text(encoding="utf-8-sig"))
        validate_packet(packet)
        if args.result:
            validate_result(packet, json.loads(args.result.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"{exc}\n")
    print("Valid")
