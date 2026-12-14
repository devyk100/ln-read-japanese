"""Serve the private reader on loopback. The source PDFs remain in place."""
import argparse
import hashlib
from html import escape
import json
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from validate import validate_packet, validate_result

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
PACKETS = BASE / "packets"
AUDIT = ROOT / "reader-source-audit.json"
WEB = BASE / "web"


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def inventory():
    return {f"{'bookworm' if row['file'].startswith('asc') else 'monogatari'}-"
            f"{Path(row['file']).name[:2]}": row for row in load(AUDIT)}


def books():
    pilot_by_source = {}
    for entry in load(PACKETS / "manifest.json")["packets"]:
        packet = load(PACKETS / entry["file"])
        pilot_by_source.setdefault(packet["source"], []).append(
            {"id": packet["id"], "title": packet["title"], "pages": packet["pages"]})
    return [dict(id=key, **volume, chapters=pilot_by_source.get(volume["file"], []))
            for key, volume in inventory().items()]


def original_library(*, static=False):
    series = {"bookworm": ("Ascendance of a Bookworm", []), "monogatari": ("Monogatari", [])}
    for key, row in inventory().items():
        name, entries = series[key.rsplit("-", 1)[0]]
        title = Path(row["file"]).stem.split(". ", 1)[-1]
        if title.startswith(name + " - "):
            title = title[len(name) + 3:]
        pdf = f"../../pdf/{key}.pdf" if static else f"/pdf/{key}"
        entries.append(
            f'<li><a href="pdfjs/web/viewer.html?file={quote(pdf, safe="")}">'
            f'<span class="volume">{key[-2:]}</span><span>{escape(title)}</span>'
            f'<small>{row["pages"]} pp.</small></a></li>')
    sections = "".join(f"<section><h2>{name}</h2><ul>{''.join(entries)}</ul></section>"
                       for name, entries in series.values())
    return ('<!doctype html><html lang="en"><meta charset=utf-8>'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Library · Immersion Reader</title>'
            '<link rel="stylesheet" href="pdfjs/web/library.css">'
            '<script src="pdfjs/web/reading-theme.js" defer></script>'
            '<main><header><h1>Library</h1><label>Appearance '
            '<select id="reading-theme"><option value="system">System</option>'
            '<option value="light">Day</option><option value="dark">Night</option>'
            '</select></label></header><div class="shelves">' + sections + '</div></main></html>')


def volume_pdf(key, volume):
    derivative = BASE / "pdf-recovery" / f"{key}.pdf"
    return derivative if derivative.is_file() else ROOT / volume["file"]


def bundle(packet_id):
    manifest = load(PACKETS / "manifest.json")
    entry = next((e for e in manifest["packets"] if e["id"] == packet_id), None)
    if entry is None:
        raise FileNotFoundError(packet_id)
    packet = load(PACKETS / entry["file"])
    validate_packet(packet)
    path = ROOT / "annotations" / entry["file"]
    if not path.exists():
        return {"packet": packet, "notes": None, "notesStatus": "pending"}
    try:
        content = path.read_bytes()
        result = json.loads(content.decode("utf-8-sig"))
        validate_result(packet, result)
    except (OSError, ValueError, KeyError, TypeError):
        return {"packet": packet, "notes": None, "notesStatus": "invalid"}
    reviews = BASE / "reviewed.json"
    if not reviews.exists() or load(reviews).get(entry["file"]) != hashlib.sha256(content).hexdigest():
        return {"packet": packet, "notes": None, "notesStatus": "review"}
    return {"packet": packet, "notes": result["sentences"], "notesStatus": "ready"}


class ReaderHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def do_GET(self):
        url = urlsplit(self.path)
        try:
            if url.path in {"/", "/books", "/study"}:
                self.send_bytes(original_library().encode("utf8"), "text/html; charset=utf-8")
            elif url.path.startswith("/pdfjs/"):
                super().do_GET()
            elif url.path == "/library.json":
                self.send_json(books())
            elif url.path.startswith("/chapter/"):
                self.send_json(bundle(url.path.removeprefix("/chapter/")))
            elif url.path.startswith("/pdf/"):
                volume_id = url.path.removeprefix("/pdf/")
                volume = inventory()[volume_id]
                self.send_pdf(volume_pdf(volume_id, volume))
            elif url.path == "/page":
                query = parse_qs(url.query)
                volume = inventory()[query["volume"][0]]
                page = int(query["number"][0])
                if not 1 <= page <= volume["pages"]:
                    raise ValueError("Page out of range")
                import pymupdf
                with pymupdf.open(ROOT / volume["file"]) as doc:
                    data = doc[page - 1].get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3)).tobytes("png")
                self.send_bytes(data, "image/png")
            elif url.path in {"/", "/reader.js", "/reader.css", "/dictionary.json"}:
                super().do_GET()
            else:
                self.send_error(404)
        except (KeyError, IndexError, FileNotFoundError):
            self.send_error(404)
        except (ValueError, TypeError):
            self.send_error(422, "Chapter or page could not be loaded")

    def send_pdf(self, path):
        size = path.stat().st_size
        header = self.headers.get("Range")
        start, end = 0, size - 1
        if header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
            if not match or not any(match.groups()):
                self.send_error(416)
                return
            first, last = match.groups()
            if first:
                start = int(first)
                end = min(end, int(last)) if last else end
            else:
                start = max(0, size - int(last))
            if start > end:
                self.send_error(416)
                return
        self.send_response(206 if header else 200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", end - start + 1)
        if header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with path.open("rb") as source:
            source.seek(start)
            remaining = end - start + 1
            try:
                while remaining:
                    chunk = source.read(min(remaining, 256 * 1024))
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                return

    def send_json(self, data):
        self.send_bytes(json.dumps(data, ensure_ascii=False).encode("utf8"), "application/json; charset=utf-8")

    def send_bytes(self, content, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", len(content))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--bind", default="127.0.0.1", help="Address to listen on")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.bind, args.port), ReaderHandler)
    print(f"Reader at http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
