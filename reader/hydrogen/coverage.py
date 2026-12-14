"""Durable coverage ledger and status generator across all 67 volumes."""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from extract import atomic_json
from serve import AUDIT, PACKETS, inventory, load
from validate import validate_packet, validate_result

COVERAGE_JSON = ROOT / "annotations" / "COVERAGE.json"
STATUS_MD = ROOT / "annotations" / "STATUS.md"

KNOWN_BLOCKED = {
    "bookworm-32": {
        "pages": "1-351 (checked pp.15-16)",
        "reason": "Corrupted PDF ToUnicode/CMap (Meiryo + 4 Tahoma glyphs outside Meiryo contour recovery); needs visual/OCR verification.",
    },
    "bookworm-33": {
        "pages": "1-363 (checked midpoint p.182)",
        "reason": "Corrupted PDF ToUnicode/CMap (Meiryo + CambriaMath/Tahoma); needs recovery and visual verification.",
    },
    "monogatari-09": {
        "pages": "1-448 (checked pp.50, 225, 424)",
        "reason": "Corrupted PDF ToUnicode/CMap in MS Mincho; needs MS Mincho recovery/OCR and visual verification.",
    },
    "monogatari-21": {
        "pages": "1-372 (checked pp.50, 187, 348)",
        "reason": "Corrupted PDF ToUnicode/CMap (Meiryo/MS-PGothic/Tahoma); needs recovery/OCR and visual verification.",
    },
    "monogatari-31": {
        "pages": "1-307 (checked pp.50, 154, 283)",
        "reason": "Corrupted PDF ToUnicode/CMap (Meiryo/MS-PGothic/Tahoma); needs recovery/OCR and visual verification.",
    },
    "monogatari-32": {
        "pages": "1-336 (checked pp.50, 169, 312)",
        "reason": "Corrupted PDF ToUnicode/CMap (Meiryo/Tahoma); needs recovery/OCR and visual verification.",
    },
    "monogatari-33": {
        "pages": "1-655 (checked pp.82, 328, 574)",
        "reason": "Corrupted PDF ToUnicode/CMap (Meiryo/Tahoma); needs recovery/OCR and visual verification.",
    },
}


def load_coverage():
    if COVERAGE_JSON.exists():
        return json.loads(COVERAGE_JSON.read_text(encoding="utf-8"))
    return {"volumes": {}, "blocked_chapters": []}


def refresh_coverage(discovered_chapters=None, blocked_chapters=None):
    """Recompute coverage directly from disk truth (manifest, annotations, reviewed.json, checkpoints)."""
    prev = load_coverage()
    inv = inventory()
    manifest = load(PACKETS / "manifest.json") if (PACKETS / "manifest.json").exists() else {"packets": []}
    reviews = load(BASE / "reviewed.json") if (BASE / "reviewed.json").exists() else {}
    checkpoints_dir = ROOT / "annotations" / ".checkpoints"

    partial_counts = {}
    if checkpoints_dir.exists():
        for cp in checkpoints_dir.glob("*.jsonl"):
            stem = cp.stem  # <id>.v<ver>
            lines = [ln for ln in cp.read_text(encoding="utf-8").splitlines() if ln.strip()]
            partial_counts[stem] = len(lines)

    by_source = {}
    for entry in manifest["packets"]:
        p_path = PACKETS / entry["file"]
        if not p_path.exists():
            continue
        pkt = load(p_path)
        src_file = pkt["source"]
        a_path = ROOT / "annotations" / entry["file"]
        annotated = False
        reviewed = False
        live = False
        if a_path.exists():
            try:
                raw = a_path.read_bytes()
                res = json.loads(raw.decode("utf-8-sig"))
                validate_packet(pkt)
                validate_result(pkt, res)
                annotated = True
                digest = hashlib.sha256(raw).hexdigest()
                if reviews.get(entry["file"]) == digest:
                    reviewed = True
                    live = True
            except (OSError, ValueError, KeyError, TypeError):
                annotated = False
        stem = f"{entry['id']}.v{entry['version']}"
        by_source.setdefault(src_file, []).append({
            "id": entry["id"],
            "version": entry["version"],
            "title": pkt["title"],
            "pages": pkt["pages"],
            "sentences": len(pkt["sentences"]),
            "extracted": True,
            "annotated": annotated,
            "reviewed": reviewed,
            "live": live,
            "partial_sentences": partial_counts.get(stem, 0),
        })

    volumes = {}
    for vol_id, row in inv.items():
        prev_vol = prev.get("volumes", {}).get(vol_id, {})
        ch_list = by_source.get(row["file"], [])
        total_ch = (discovered_chapters or {}).get(vol_id) or prev_vol.get("total_chapters")
        blocked = KNOWN_BLOCKED.get(vol_id)
        if blocked:
            status = "blocked"
        elif ch_list and all(c["live"] for c in ch_list) and total_ch and len(ch_list) >= total_ch:
            status = "complete"
        elif ch_list or any(k.startswith(vol_id + "-") for k in partial_counts):
            status = "partial"
        else:
            status = "pending"
        volumes[vol_id] = {
            "file": row["file"],
            "pdf_pages": row["pages"],
            "total_chapters": total_ch,
            "status": status,
            "blocked": blocked,
            "chapters": ch_list,
            "extracted_chapters": len(ch_list),
            "annotated_chapters": sum(1 for c in ch_list if c["annotated"]),
            "reviewed_chapters": sum(1 for c in ch_list if c["reviewed"]),
            "live_chapters": sum(1 for c in ch_list if c["live"]),
            "live_sentences": sum(c["sentences"] for c in ch_list if c["live"]),
        }

    blocked_list = blocked_chapters if blocked_chapters is not None else prev.get("blocked_chapters", [])
    totals = {
        "volumes_total": len(volumes),
        "volumes_complete": sum(1 for v in volumes.values() if v["status"] == "complete"),
        "volumes_partial": sum(1 for v in volumes.values() if v["status"] == "partial"),
        "volumes_blocked": sum(1 for v in volumes.values() if v["status"] == "blocked"),
        "volumes_pending": sum(1 for v in volumes.values() if v["status"] == "pending"),
        "chapters_extracted": sum(v["extracted_chapters"] for v in volumes.values()),
        "chapters_annotated": sum(v["annotated_chapters"] for v in volumes.values()),
        "chapters_reviewed": sum(v["reviewed_chapters"] for v in volumes.values()),
        "chapters_live": sum(v["live_chapters"] for v in volumes.values()),
        "sentences_live": sum(v["live_sentences"] for v in volumes.values()),
    }
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "reviewer": "Hydrogen High",
        "totals": totals,
        "volumes": volumes,
        "blocked_chapters": blocked_list,
    }
    atomic_json(COVERAGE_JSON, payload)
    write_status_md(payload)
    return payload


def write_status_md(cov):
    t = cov["totals"]
    lines = [
        "# Hydrogen High — Coverage & Rollout Status",
        "",
        f"**Updated:** {cov['updated_at']}  ",
        f"**Reviewer:** {cov['reviewer']}  ",
        "",
        "## Corpus Summary (67 Volumes)",
        f"- **Volumes complete:** {t['volumes_complete']} / {t['volumes_total']}",
        f"- **Volumes partially live:** {t['volumes_partial']}",
        f"- **Volumes blocked (damaged CMap/ToUnicode):** {t['volumes_blocked']}",
        f"- **Volumes pending:** {t['volumes_pending']}",
        f"- **Chapters extracted:** {t['chapters_extracted']}",
        f"- **Chapters annotated (schema-validated):** {t['chapters_annotated']}",
        f"- **Chapters reviewed & approved:** {t['chapters_reviewed']}",
        f"- **Chapters live in reader:** {t['chapters_live']} ({t['sentences_live']} sentences)",
        "",
        "## Live & Partial Volumes",
        "| Volume | Status | Extracted | Annotated | Reviewed | Live | Live Sentences | Details |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for vid, v in cov["volumes"].items():
        if v["status"] in ("complete", "partial"):
            ch_names = ", ".join(f"{c['id']} ({c['sentences']}s)" for c in v["chapters"])
            tot = v["total_chapters"] or "?"
            lines.append(
                f"| `{vid}` | {v['status']} | {v['extracted_chapters']}/{tot} | {v['annotated_chapters']} | {v['reviewed_chapters']} | {v['live_chapters']} | {v['live_sentences']} | {ch_names} |"
            )
    lines.extend([
        "",
        "## Blocked Volumes (Damaged Text Maps)",
        "| Volume | Pages | Reason |",
        "|---|---|---|",
    ])
    for vid, v in cov["volumes"].items():
        if v["status"] == "blocked":
            b = v["blocked"]
            lines.append(f"| `{vid}` | {b['pages']} | {b['reason']} |")
    if cov.get("blocked_chapters"):
        lines.extend(["", "## Blocked Chapters", ""])
        for item in cov["blocked_chapters"]:
            lines.append(f"- `{item['volume']}` pp.{item['pages']}: {item['reason']}")
    STATUS_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cov = refresh_coverage()
    print(json.dumps(cov["totals"], indent=2))
