"""Tiny local sink: BrowserOS neo run-scripts can't write files, so they
page.goto("http://127.0.0.1:8765/save?f=<name>&d=<urlencoded json>") and this appends to <name>.jsonl.
Run: python3 sink.py  (from this folder)."""
import json, re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

DIR = Path(__file__).parent / "data"
DIR.mkdir(exist_ok=True)


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/next":  # pop n items from data/<q>.queue.json
            qf = DIR / (re.sub(r"[^a-z0-9_-]", "", q["q"][0]) + ".queue.json")
            items = json.loads(qf.read_text()) if qf.exists() else []
            n = int(q.get("n", ["4"])[0])
            qf.write_text(json.dumps(items[n:], ensure_ascii=False))
            body = json.dumps(items[:n], ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return
        name = re.sub(r"[^a-z0-9_-]", "", q.get("f", ["x"])[0])
        rows = json.loads(q.get("d", ["[]"])[0])
        with open(DIR / f"{name}.jsonl", "a") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(f"ok {len(rows)}".encode())

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", 8765), H).serve_forever()
