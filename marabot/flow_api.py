"""Read-only view of state/orderflow.db for the dashboard."""
from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import closing

from .orderflow import signals as S
from .orderflow.collector import DB

_cache: dict = {"at": 0.0, "board": []}
_lock = threading.Lock()


def _db():
    return sqlite3.connect(f"{DB.as_uri()}?mode=ro", uri=True, timeout=5)


def _board(db, end):
    with _lock:
        if not _cache["board"] or time.time() - _cache["at"] > 300:
            _cache.update(board=S.scoreboard(S.load(db, end - 7 * 1440 * S.MIN)), at=time.time())
        return _cache["board"]


def flow() -> dict:
    if not DB.exists():
        return {"empty": True}
    with closing(_db()) as db:
        end, total, first = db.execute("SELECT MAX(minute), COUNT(DISTINCT minute), MIN(minute) FROM bars").fetchone()
        if end is None:
            return {"empty": True}
        data = S.load(db, end - 240 * S.MIN)
        feed = [{"symbol": s, **x} for s, bars in data.items() for x in S.find_signals(bars)]
        feed.sort(key=lambda x: (-x["t"], x["symbol"]))
        rows = S.overview(data)
        vol = sum(r["vol"] for r in rows)
        return {"end": end, "first": first, "minutes": total, "live": time.time() * 1000 - end < 4 * S.MIN,
                "mood": sum(r["cvd"] for r in rows) / vol if vol else 0, "vol": vol,
                "coins": rows, "feed": feed[:40], "board": _board(db, end)}


def symbol(sym: str, minutes: int) -> dict:
    if not DB.exists():
        return {"bars": [], "signals": []}
    with closing(_db()) as db:
        end = db.execute("SELECT MAX(minute) FROM bars WHERE symbol = ?", (sym,)).fetchone()[0]
        if end is None:
            return {"bars": [], "signals": []}
        start = end - minutes * S.MIN
        bars = S.load(db, start - 120 * S.MIN, sym)[sym]       # extra history so early signals have warm-up
        return {"bars": [b for b in bars if b["t"] > start],
                "signals": [s for s in S.find_signals(bars) if s["t"] > start]}
