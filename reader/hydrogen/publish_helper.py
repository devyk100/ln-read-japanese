"""Reusable helper for mapping expressions, resolving words, auditing, and publishing notes."""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from hydrogen.checkpoint import publish_packet_notes, save_sentence_batch
from hydrogen.lexicon import resolve_word
from review_notes import review


def map_expressions(pkt_sent, exprs):
    if not exprs:
        return []
    toks = [t for t in pkt_sent["tokens"] if "id" in t]
    out = []
    for ex in exprs:
        if "words" in ex and "explanation" in ex:
            out.append(ex)
            continue
        target = ex["surface"]
        matched_ids = None
        for i in range(len(toks)):
            acc = ""
            ids = []
            for j in range(i, len(toks)):
                acc += toks[j]["surface"]
                ids.append(toks[j]["id"])
                if acc == target or (len(target) >= 3 and target in acc and len(ids) >= 2):
                    matched_ids = ids
                    break
                if len(acc) > len(target) + 2:
                    break
            if matched_ids:
                break
        if not matched_ids:
            raise ValueError(f"Cannot map expression {ex!r} in {pkt_sent['id']}")
        out.append({
            "words": matched_ids,
            "explanation": f"{ex['dictionary']} ({ex['reading']}): {ex['gloss']}",
        })
    return out


def annotate_and_publish(packet_file, sentences_map, overrides=None, known_readings=None, approve=True):
    overrides = overrides or {}
    pkt_path = BASE / "packets" / packet_file
    pkt = json.loads(pkt_path.read_text(encoding="utf-8-sig"))
    records = []
    for s in pkt["sentences"]:
        sid = s["id"]
        meta = sentences_map[sid]
        words = [resolve_word(t, overrides) for t in s["tokens"] if "id" in t]
        records.append({
            "id": sid,
            "translation": meta["translation"],
            "explanation": meta["explanation"],
            "citations": meta.get("citations", []),
            "words": words,
            "expressions": map_expressions(s, meta.get("expressions", [])),
        })
    for i in range(0, len(records), 40):
        n = save_sentence_batch(pkt["id"], pkt["version"], records[i : i + 40])
        print(f"Checkpointed {n}/{len(records)} sentences")

    pub_path, digest = publish_packet_notes(packet_file, known_readings=known_readings, approve=False)
    pub_data = json.loads(pub_path.read_text(encoding="utf-8"))
    bad = []
    for s_src, s_ann in zip(pkt["sentences"], pub_data["sentences"]):
        toks = {t["id"]: t["surface"] for t in s_src["tokens"] if "id" in t}
        for w in s_ann["words"]:
            if w["gloss"] == toks[w["id"]]:
                bad.append((w["id"], toks[w["id"]], w["gloss"]))
    print("Published (pre-approval):", pub_path, digest)
    print("Residual surface==gloss count:", len(bad), bad)
    if bad:
        raise ValueError(f"Residual surface==gloss entries: {bad[:10]}")
    if approve:
        review(pkt["id"], digest)
        print("APPROVED:", pkt["id"], digest)
    return pub_path, digest

