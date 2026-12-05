"""Local web dashboard and bounded data API."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.parse import parse_qs, unquote, urlsplit

from .benchmark import packet, summaries
from .core import MAX_BYTES
from .datasets import artifact, catalog, compare, source, worker
from .evaluate import evaluate
from .reports import report
from .store import knowledge, runs, save_note, save_run

WEB = Path(__file__).with_name("web")
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript"), "/inter.woff2": ("inter.woff2", "font/woff2"), "/mark.svg": ("mark.svg", "image/svg+xml")}
WORKERS = threading.BoundedSemaphore(2)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def send(self, data, kind="application/json", status=200, filename=None):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=True).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'")
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def host_allowed(self):
        if self.server.server_address[0] != "127.0.0.1":
            return True
        port = self.server.server_port
        if self.headers.get("Host", "").lower() in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        if port == 80 and self.headers.get("Host", "").lower() in ("127.0.0.1", "localhost"):
            return True
        self.send({"error": "Use the local workspace address"}, status=403)
        return False

    def do_GET(self):
        if not self.host_allowed():
            return
        url = urlsplit(self.path)
        args = parse_qs(url.query)
        try:
            if url.path in ASSETS:
                file, kind = ASSETS[url.path]
                self.send((WEB / file).read_bytes(), kind)
            elif url.path == "/api/workspace":
                self.send({"artifacts": catalog(), "evidence": knowledge(), "suites": summaries(), "runs": runs()})
            elif url.path == "/api/source":
                ident = args.get("id", [""])[0]
                self.send({"id": ident, "source": source(ident)})
            elif url.path == "/api/compare":
                self.send(compare(args.get("before", [""])[0], args.get("after", [""])[0]))
            elif url.path == "/api/packet":
                self.send(packet(args.get("suite", [""])[0]))
            elif url.path == "/api/report":
                self.send(report().encode(), "text/markdown", filename="reax-lab-report.md")
            else:
                self.send({"error": "Route not found"}, status=404)
        except (ValueError, RecursionError) as exc:
            self.send({"error": str(exc)}, status=400)

    def do_POST(self):
        if not self.host_allowed():
            return
        try:
            if self.headers.get("X-Reax-Request") != "1" or self.headers.get("Sec-Fetch-Site") == "cross-site":
                self.send({"error": "Expected a workspace request"}, status=403)
                return
            if self.path not in ("/api/inspect", "/api/runs", "/api/notes"):
                self.send({"error": "Route not found"}, status=404)
                return
            length = int(self.headers.get("Content-Length", "0"))
            limit = MAX_BYTES if self.path == "/api/inspect" else 128 * 1024
            if self.headers.get("Transfer-Encoding") or not 0 < length <= limit:
                raise ValueError("Request body exceeds the allowed size or is empty")
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete request")
            if self.path == "/api/inspect":
                if self.headers.get("X-Reax-Authorized") != "yes":
                    raise ValueError("Authorize static inspection before submitting an artifact")
                name = unquote(self.headers.get("X-Reax-Filename", ""))[:255]
                if not WORKERS.acquire(blocking=False):
                    self.send({"error": "Analysis capacity reached. Try again shortly."}, status=429)
                    return
                try:
                    recover = self.headers.get("X-Reax-Mode") == "recover"
                    self.send({"file": name, **worker(name, body, decompile=recover, inventory=True)})
                finally:
                    WORKERS.release()
            else:
                payload = json.loads(body)
                if self.path == "/api/runs":
                    self.send(save_run(evaluate(payload)), status=201)
                elif isinstance(payload, dict):
                    self.send(save_note(payload.get("id"), payload.get("note")))
                else:
                    raise ValueError("Expected an evidence note object")
        except (ValueError, RecursionError) as exc:
            self.send({"error": str(exc)}, status=400)
        except RuntimeError as exc:
            self.send({"error": str(exc)}, status=503)


def serve(host, port):
    catalog()
    with ThreadingHTTPServer((host, port), Handler) as server:
        print(f"REAX Lab at http://{host}:{server.server_port}", flush=True)
        server.serve_forever()
