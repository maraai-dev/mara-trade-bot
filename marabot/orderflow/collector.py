"""python -m marabot.orderflow [--top 30] [--minutes 0]

Streams aggTrade (market endpoint) and depth10@500ms (public endpoint) for the
top-N USDT perpetuals by 24h volume and writes closed 1-minute bars to SQLite."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import sqlite3
import time
from pathlib import Path

import requests
import websockets

from .bars import FIELDS, Aggregator, Bar

REST = "https://fapi.binance.com"
WS_MARKET = "wss://fstream.binance.com/market/stream?streams="
WS_PUBLIC = "wss://fstream.binance.com/public/stream?streams="
DB = Path(os.getenv("MARABOT_DB") or Path(__file__).resolve().parents[2] / "state" / "orderflow.db").resolve()


def top_symbols(n: int) -> list[str]:
    info = requests.get(f"{REST}/fapi/v1/exchangeInfo", timeout=15).json()
    perps = {s["symbol"] for s in info["symbols"]
             if s["contractType"] == "PERPETUAL" and s["quoteAsset"] == "USDT" and s["status"] == "TRADING"}
    t = requests.get(f"{REST}/fapi/v1/ticker/24hr", timeout=15).json()
    t = [x for x in t if x["symbol"] in perps]
    t.sort(key=lambda x: -float(x["quoteVolume"]))
    return [x["symbol"] for x in t[:n]]


def open_db(path: Path = DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS bars (
        symbol TEXT, minute INTEGER, open REAL, high REAL, low REAL, close REAL,
        buy_vol REAL, sell_vol REAL, buy_usd REAL, sell_usd REAL, delta_usd REAL,
        trades INTEGER, imbalance REAL, book_snaps INTEGER, PRIMARY KEY (symbol, minute))""")
    return db


def save(db: sqlite3.Connection, bars: list[Bar]):
    bars = [b for b in bars if b.trades]           # skip minutes with book data only
    if bars:
        db.executemany(f"INSERT OR REPLACE INTO bars VALUES ({','.join('?' * len(FIELDS))})", [b.row() for b in bars])
        db.commit()


class Collector:
    def __init__(self, symbols: list[str], db: sqlite3.Connection):
        self.symbols, self.db, self.agg = symbols, db, Aggregator()
        self.msgs, self.saved, self.reconnects = 0, 0, 0
        self.last_bars: dict[str, Bar] = {}

    def _store(self, closed: list[Bar]):
        if closed:
            save(self.db, closed)
            for b in closed:
                if b.trades:
                    self.last_bars[b.symbol] = b
                    self.saved += 1

    async def stream(self, base: str, kind: str):
        streams = "/".join(f"{s.lower()}@{kind}" for s in self.symbols)
        while True:
            try:
                async with websockets.connect(base + streams, ping_interval=20, max_size=2**22) as ws:
                    async for raw in ws:
                        d = json.loads(raw)["data"]
                        self.msgs += 1
                        if kind == "aggTrade":
                            self._store(self.agg.on_trade(d["s"], d["T"], float(d["p"]), float(d["q"]), d["m"]))
                        else:
                            self._store(self.agg.on_depth(d["s"], d["E"], d["b"], d["a"]))
            except (OSError, websockets.ConnectionClosed) as e:
                self.reconnects += 1
                print(f"[{kind}] reconnecting after {e.__class__.__name__}")
                await asyncio.sleep(2)

    async def housekeeping(self):
        while True:
            await asyncio.sleep(5)
            self._store(self.agg.flush_older_than(int(time.time() * 1000)))

    async def report(self, every: int = 60):
        t0, m0 = time.time(), 0
        while True:
            await asyncio.sleep(every)
            rate = (self.msgs - m0) / (time.time() - t0)
            t0, m0 = time.time(), self.msgs
            top = sorted(self.last_bars.values(), key=lambda b: -abs(b.delta_usd))[:5]
            print(f"{time.strftime('%H:%M:%S')}  {rate:,.0f} msg/s  bars saved {self.saved}  reconnects {self.reconnects}")
            for b in top:
                imb = f"{b.imbalance:+.2f}" if b.imbalance is not None else "  n/a"
                print(f"   {b.symbol:<14} delta {b.delta_usd/1e3:+9,.0f}K$  book imb {imb}  trades {b.trades}")

    async def run(self, minutes: float = 0):
        tasks = [self.stream(WS_MARKET, "aggTrade"), self.stream(WS_PUBLIC, "depth10@500ms"),
                 self.housekeeping(), self.report()]
        if minutes:
            await asyncio.wait_for(asyncio.gather(*tasks), minutes * 60)
        else:
            await asyncio.gather(*tasks)


def main():
    ap = argparse.ArgumentParser(prog="marabot.orderflow")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--minutes", type=float, default=0, help="stop after N minutes (0 = run forever)")
    a = ap.parse_args()
    guard = socket.socket()                        # one collector at a time: two would write the same bars
    try:
        guard.bind(("127.0.0.1", 8778))
    except OSError:
        print("collector is already running")
        return
    syms = top_symbols(a.top)
    print(f"collecting {len(syms)} symbols -> {DB}\n{', '.join(syms)}")
    c = Collector(syms, open_db())
    try:
        asyncio.run(c.run(a.minutes))
    except (KeyboardInterrupt, TimeoutError):
        c._store(c.agg.flush_older_than(10**15))
        print(f"stopped. bars saved: {c.saved}")


if __name__ == "__main__":
    main()
