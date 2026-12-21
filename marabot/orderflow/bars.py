"""Pure aggregation logic (no network), so it can be unit-tested.

Per symbol and minute:
  open/high/low/close, buy_vol / sell_vol (taker-initiated, base units),
  buy_usd / sell_usd, delta_usd = buy_usd - sell_usd, trades,
  imbalance = mean over depth snapshots of (bid_qty - ask_qty) / (bid_qty + ask_qty), top 10 levels, in [-1, 1]
"""
from __future__ import annotations

from dataclasses import dataclass, field

FIELDS = ("symbol", "minute", "open", "high", "low", "close", "buy_vol", "sell_vol",
          "buy_usd", "sell_usd", "delta_usd", "trades", "imbalance", "book_snaps")


@dataclass
class Bar:
    symbol: str
    minute: int                      # unix ms at the start of the minute
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    buy_vol: float = 0.0
    sell_vol: float = 0.0
    buy_usd: float = 0.0
    sell_usd: float = 0.0
    trades: int = 0
    _imb_sum: float = field(default=0.0, repr=False)
    book_snaps: int = 0

    @property
    def delta_usd(self) -> float:
        return self.buy_usd - self.sell_usd

    @property
    def imbalance(self) -> float | None:
        return self._imb_sum / self.book_snaps if self.book_snaps else None

    def row(self) -> tuple:
        return tuple(getattr(self, f) for f in FIELDS)


def minute_of(ts_ms: int) -> int:
    return ts_ms - ts_ms % 60_000


def book_imbalance(bids, asks) -> float | None:
    b = sum(float(q) for _, q in bids)
    a = sum(float(q) for _, q in asks)
    return (b - a) / (b + a) if b + a > 0 else None


class Aggregator:
    """Feed trades and depth; get closed bars back from on_* calls."""

    def __init__(self):
        self.open: dict[str, Bar] = {}
        self.closed_upto: dict[str, int] = {}   # last minute already emitted per symbol

    def _stale(self, symbol: str, ts: int) -> bool:
        return minute_of(ts) <= self.closed_upto.get(symbol, -1)

    def _bar(self, symbol: str, ts: int) -> list[Bar]:
        m, closed = minute_of(ts), []
        cur = self.open.get(symbol)
        if cur is None or m > cur.minute:
            if cur is not None:
                closed.append(cur)
                self.closed_upto[symbol] = cur.minute
            self.open[symbol] = Bar(symbol, m)
        return closed

    def on_trade(self, symbol: str, ts: int, price: float, qty: float, buyer_is_maker: bool) -> list[Bar]:
        if self._stale(symbol, ts):            # minute already written: never reopen it
            return []
        closed = self._bar(symbol, ts)
        b = self.open[symbol]
        if b.minute > minute_of(ts):          # late trade from a previous minute: drop
            return closed
        if b.trades == 0 and b.open == 0:
            b.open = b.high = b.low = price
        b.high, b.low, b.close = max(b.high, price), min(b.low, price), price
        if buyer_is_maker:                     # seller hit the bid -> taker sell
            b.sell_vol += qty
            b.sell_usd += qty * price
        else:
            b.buy_vol += qty
            b.buy_usd += qty * price
        b.trades += 1
        return closed

    def on_depth(self, symbol: str, ts: int, bids, asks) -> list[Bar]:
        if self._stale(symbol, ts):
            return []
        closed = self._bar(symbol, ts)
        b = self.open[symbol]
        imb = book_imbalance(bids, asks)
        if imb is not None and b.minute == minute_of(ts):
            b._imb_sum += imb
            b.book_snaps += 1
        return closed

    def flush_older_than(self, ts: int) -> list[Bar]:
        """Close bars whose minute has passed even if the symbol went quiet."""
        m, out = minute_of(ts), []
        for s, b in list(self.open.items()):
            if b.minute < m:
                out.append(self.open.pop(s))
                self.closed_upto[s] = b.minute
        return out
