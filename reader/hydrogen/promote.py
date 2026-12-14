"""Promote validated chapter packets to production manifest and rebuild offline dictionary."""
import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
PACKETS = BASE / "packets"
MANIFEST = PACKETS / "manifest.json"
DICT_ARCHIVES = Path(r"C:\Users\devyk\immersion-dictionary")

if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from extract import atomic_json
from validate import validate_packet


def promote_packet(packet: dict, rebuild_dict: bool = True) -> Path:
    validate_packet(packet)
    pid = packet["id"]
    ver = packet["version"]
    filename = f"{pid}.v{ver}.json"
    dest = PACKETS / filename
    if not dest.exists():
        atomic_json(dest, packet, immutable=True)
    else:
        existing = json.loads(dest.read_text(encoding="utf-8"))
        if existing != packet:
            raise ValueError(f"Immutable packet {filename} already exists with different content; bump version.")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"schema": 1, "packets": []}
    entries = manifest["packets"]
    new_entry = {
        "id": pid,
        "version": ver,
        "file": filename,
        "sha256": packet["sha256"],
        "sentences": len(packet["sentences"]),
    }
    for i, prev in enumerate(entries):
        if prev["id"] == pid:
            entries[i] = new_entry
            break
    else:
        entries.append(new_entry)
    atomic_json(MANIFEST, {"schema": 1, "packets": entries})

    if rebuild_dict and DICT_ARCHIVES.exists():
        from build_dictionary import build
        build(DICT_ARCHIVES)
    return dest


def promote_file(path: Path, rebuild_dict: bool = True) -> Path:
    packet = json.loads(Path(path).read_text(encoding="utf-8"))
    return promote_packet(packet, rebuild_dict=rebuild_dict)
