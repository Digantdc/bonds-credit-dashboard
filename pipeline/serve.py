"""Threaded static server for web/ (same shape as sg-nation-tracker/pipeline/serve.py)."""
import functools
import gzip
import io
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

GZ_TYPES = (".json", ".js", ".css", ".html", ".svg")

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8802
WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


class H(SimpleHTTPRequestHandler):
    """Static + gzip: bonds.json is ~10MB raw, ~2MB gzipped."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_head(self):
        path = self.translate_path(self.path)
        if (os.path.isfile(path) and path.endswith(GZ_TYPES)
                and "gzip" in self.headers.get("Accept-Encoding", "") and os.path.getsize(path) >= 1024):
            with open(path, "rb") as f:
                raw = f.read()
            data = gzip.compress(raw, compresslevel=5)
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Vary", "Accept-Encoding")
            self.end_headers()
            return io.BytesIO(data)
        return super().send_head()

    def log_message(self, fmt, *a):
        if "200" not in (a[1] if len(a) > 1 else ""):
            super().log_message(fmt, *a)


srv = ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(H, directory=WEB))
print(f"Serving {WEB} on http://localhost:{PORT}", flush=True)
srv.serve_forever()
