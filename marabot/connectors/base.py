"""Common connector interface. Public market data works without keys.
Private methods (balances, orders) are stubs until each exchange is wired and tested."""
from __future__ import annotations

import os
from dataclasses import dataclass

import requests


@dataclass
class Ticker:
    exchange: str
    symbol: str      # unified, e.g. BTC/USDT
    bid: float
    ask: float

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2


class Connector:
    name = "base"
    key_env: tuple[str, ...] = ()

    def has_keys(self) -> bool:
        return bool(self.key_env) and all(os.getenv(k) for k in self.key_env)

    def _get(self, url, params=None):
        r = requests.get(url, params=params, timeout=10, headers={"User-Agent": "mara-trade-bot"})
        r.raise_for_status()
        return r.json()

    def ticker(self, base: str, quote: str = "USDT") -> Ticker:
        raise NotImplementedError

    # ---- private API: not wired yet on purpose
    def balances(self) -> dict[str, float]:
        raise NotImplementedError(f"{self.name}: balances not implemented yet")

    def place_order(self, symbol: str, side: str, qty: float, price: float | None = None):
        raise NotImplementedError(f"{self.name}: live orders not implemented yet (use paper mode)")
