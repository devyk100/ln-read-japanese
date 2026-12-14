"""Incremental sentence-ID checkpointing, separate review audit, and atomic publishing."""
import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from extract import atomic_json
from review_notes import review
from validate import validate_packet, validate_result

CHECKPOINTS = ROOT / "annotations" / ".checkpoints"


def hira(kana):
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in kana)


def checkpoint_path(packet_id, version):
    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    return CHECKPOINTS / f"{packet_id}.v{version}.jsonl"


def load_checkpoint(packet_id, version):
    path = checkpoint_path(packet_id, version)
    done = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            done[row["id"]] = row
    return done


def save_sentence_batch(packet_id, version, sentence_records):
    """Persist completed sentence records incrementally by sentence ID."""
    done = load_checkpoint(packet_id, version)
    for rec in sentence_records:
        done[rec["id"]] = rec
    path = checkpoint_path(packet_id, version)
    tmp = path.with_suffix(".tmp")
    lines = [json.dumps(done[sid], ensure_ascii=False) for sid in sorted(done)]
    tmp.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")
    tmp.replace(path)
    return len(done)


def audit_linguistics(packet, result, known_readings=None):
    """Separate pass checking readings, proper names, token alignment, and citations."""
    known_readings = known_readings or {}
    issues = []
    seen_texts = {}
    for src, ann in zip(packet["sentences"], result["sentences"]):
        sid = src["id"]
        wmap = {w["id"]: w for w in ann["words"]}
        for t in src["tokens"]:
            if "id" not in t:
                continue
            w = wmap[t["id"]]
            c0 = t["candidates"][0]
            eff = w.get("reading") or hira(c0["reading"])
            if not eff or eff == "*":
                issues.append(f"{t['id']}: unresolved reading '*' for {t['surface']}")
            if t["surface"] in known_readings and eff != known_readings[t["surface"]]:
                issues.append(f"{t['id']}: {t['surface']} reading {eff!r} != {known_readings[t['surface']]!r}")
        for cid in ann.get("citations", []):
            if cid not in seen_texts:
                issues.append(f"{sid}: citation {cid} is not earlier")
        seen_texts[sid] = src["text"]
    return issues


def publish_packet_notes(packet_file, known_readings=None, approve=True):
    """Assemble from checkpoint, validate, run linguistic audit, publish, and optionally approve."""
    packet_path = BASE / "packets" / packet_file
    packet = json.loads(packet_path.read_text(encoding="utf-8-sig"))
    validate_packet(packet)
    done = load_checkpoint(packet["id"], packet["version"])
    missing = [s["id"] for s in packet["sentences"] if s["id"] not in done]
    if missing:
        raise ValueError(f"Incomplete checkpoint for {packet_file}: {len(missing)} missing, first={missing[0]}")
    result = {
        "id": packet["id"],
        "version": packet["version"],
        "schema": packet["schema"],
        "sha256": packet["sha256"],
        "sentences": [done[s["id"]] for s in packet["sentences"]],
    }
    tmp_path = ROOT / "annotations" / f"{packet['id']}.v{packet['version']}.tmp.json"
    atomic_json(tmp_path, result)
    validate_result(packet, result)
    issues = audit_linguistics(packet, result, known_readings=known_readings)
    if issues:
        raise ValueError("Linguistic audit issues:\n" + "\n".join(issues[:20]))
    pub_path = ROOT / "annotations" / f"{packet['id']}.v{packet['version']}.json"
    tmp_path.replace(pub_path)
    digest = hashlib.sha256(pub_path.read_bytes()).hexdigest()
    if approve:
        review(packet["id"], digest)
    return pub_path, digest
