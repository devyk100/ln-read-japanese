"""Inspect a validated Flash result and approve its exact reviewed bytes."""
import argparse
import hashlib
import json

from extract import atomic_json
from serve import BASE, PACKETS, ROOT, load
from validate import validate_result


def review(packet_id, approval):
    manifest = load(PACKETS / "manifest.json")
    entry = next((row for row in manifest["packets"] if row["id"] == packet_id), None)
    if entry is None:
        raise ValueError("Unknown packet")
    packet = load(PACKETS / entry["file"])
    content = (ROOT / "annotations" / entry["file"]).read_bytes()
    notes = json.loads(content.decode("utf-8-sig"))
    validate_result(packet, notes)
    digest = hashlib.sha256(content).hexdigest()
    if approval is None:
        for sentence, note in zip(packet["sentences"], notes["sentences"]):
            print(sentence["id"], sentence["text"])
            print(json.dumps(note, ensure_ascii=False, indent=2))
        print("Review digest", digest)
        return
    if digest != approval:
        raise ValueError("The result changed after the review")
    path = BASE / "reviewed.json"
    reviews = load(path) if path.exists() else {}
    reviews[entry["file"]] = digest
    atomic_json(path, reviews)
    print("Approved", entry["file"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet")
    parser.add_argument("--approve")
    args = parser.parse_args()
    review(args.packet, args.approve)
