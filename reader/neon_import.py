"""Validate Neon replies and checkpoint the valid lines in the local inbox workflow."""
import argparse
import json
import re
from pathlib import Path

from extract import atomic_json
from hydrogen.lexicon import resolve_word
from serve import ROOT, PACKETS, load


def read_rows(text):
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("{"):
            try:
                yield json.loads(stripped)
            except ValueError:
                print("Skipped malformed JSON line")


def ingest(batch_path, reply_path):
    batch = load(batch_path)
    packet = load(PACKETS / batch["packet"])
    sentences = {s["id"]: s for s in packet["sentences"]}
    expected = batch["ids"]
    destination = batch_path.with_suffix(".accepted.json")
    saved = load(destination) if destination.exists() else {}
    allowed = set(batch["context"])
    rows = {}
    duplicates = set()
    for row in read_rows(reply_path.read_text(encoding="utf-8-sig")):
        ident = row.get("id")
        if isinstance(ident, str) and ident in expected:
            if ident in rows and rows[ident] != row:
                duplicates.add(ident)
            rows[ident] = row
    issues = []
    for ident in expected:
        row = rows.get(ident)
        if row and ident not in saved:
            refs = row.get("citations")
            if (ident in duplicates
                or not all(isinstance(row.get(field), str) and row[field].strip()
                           for field in ("translation", "explanation"))
                or not isinstance(refs, list)
                or any(not isinstance(ref, str) or ref not in allowed for ref in refs)):
                issues.append(ident)
            else:
                saved[ident] = dict(id=ident, translation=row["translation"], explanation=row["explanation"],
                                    citations=list(dict.fromkeys(refs)),
                                    words=[resolve_word(token, {}) for token in sentences[ident]["tokens"]
                                           if "id" in token], expressions=[])
        allowed.add(ident)
    if saved:
        atomic_json(destination, saved)
    missing = [ident for ident in expected if ident not in saved]
    print(f"Saved {len(saved)}/{len(expected)} in {destination}")
    if missing:
        print("Still needed:", ", ".join(missing))
    if issues:
        print("Invalid or conflicting:", ", ".join(issues))
    return not missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("reply", type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if ingest(args.batch, args.reply) else 1)
