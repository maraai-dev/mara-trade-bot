"""Paper trading: fills at the current bid/ask, keeps a local JSON ledger. No real orders."""
from __future__ import annotations

import json
import time
from pathlib import Path

FEE = 0.001


class PaperAccount:
    def __init__(self, path: Path | None = None, cash: float = 10_000.0):
        self.path = path
        self.state = {"cash": cash, "positions": {}, "trades": []}
        if path and path.exists():
            self.state = json.loads(path.read_text(encoding="utf-8"))

    def _save(self):
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.state, indent=1), encoding="utf-8")

    def order(self, ticker, side: str, usd: float) -> dict:
        pos = self.state["positions"]
        key = f"{ticker.exchange}:{ticker.symbol}"
        if side == "buy":
            if usd <= 0 or usd > self.state["cash"]:
                raise ValueError("not enough paper cash")
            qty = usd * (1 - FEE) / ticker.ask
            self.state["cash"] -= usd
            pos[key] = pos.get(key, 0.0) + qty
            price = ticker.ask
        elif side == "sell":
            held = pos.get(key, 0.0)
            qty = min(held, usd / ticker.bid)
            if qty <= 0:
                raise ValueError("no position to sell")
            self.state["cash"] += qty * ticker.bid * (1 - FEE)
            pos[key] = held - qty
            if pos[key] < 1e-12:
                del pos[key]
            price = ticker.bid
        else:
            raise ValueError("side must be buy or sell")
        t = {"time": int(time.time()), "key": key, "side": side, "qty": qty, "price": price}
        self.state["trades"].append(t)
        self._save()
        return t
