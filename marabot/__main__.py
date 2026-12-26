"""python -m marabot  ->  local dashboard at http://127.0.0.1:8777 (paper mode)."""
from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import flow_api
from .connectors import ALL
from .paper import PaperAccount

ROOT = Path(__file__).resolve().parent
ACCOUNT = PaperAccount(ROOT.parent / "state" / "paper.json")


def quotes(base: str):
    def one(c):
        try:
            t = c.ticker(base)
            return {"exchange": c.name, "symbol": t.symbol, "bid": t.bid, "ask": t.ask, "keys": c.has_keys()}
        except Exception as e:  # noqa: BLE001
            return {"exchange": c.name, "error": e.__class__.__name__, "keys": c.has_keys()}
    with ThreadPoolExecutor(len(ALL)) as p:
        return list(p.map(one, ALL.values()))


class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            b = (ROOT / "web" / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b)
        elif u.path == "/api/quotes":
            self._json(quotes(q.get("base", ["BTC"])[0].upper()))
        elif u.path == "/api/flow":
            self._json(flow_api.flow())
        elif u.path == "/api/symbol":
            minutes = min(max(int(q.get("minutes", ["240"])[0]), 30), 1440)
            self._json(flow_api.symbol(q.get("s", ["BTCUSDT"])[0].upper(), minutes))
        elif u.path == "/api/account":
            self._json({"mode": os.getenv("MODE", "paper"), **ACCOUNT.state})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path != "/api/paper-order":
            return self._json({"error": "not found"}, 404)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        try:
            t = ALL[body["exchange"]].ticker(body["base"].upper())
            self._json(ACCOUNT.order(t, body["side"], float(body["usd"])))
        except (KeyError, ValueError) as e:
            self._json({"error": str(e)}, 400)

    def log_message(self, *a):
        pass


def main():
    port = int(os.getenv("PORT", "8777"))
    print(f"Mara bot (paper mode) on http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    main()
