"""Order-flow signals on 1-minute bars, plus an honest scoreboard.

Every signal at minute i uses only bars up to and including i.

divergence  price moved one way over 15 min while taker flow leaned the other way
whale       one minute of |delta| far above that coin's own last hour
imbalance   the top-10 book leaned the same way for 5 minutes in a row
"""
from __future__ import annotations

import math
import sqlite3
from collections import defaultdict

MIN = 60_000
MAX_GAP = 5 * MIN        # a longer hole in the data starts a new segment
WARMUP = 60
WINDOW = 15
COOLDOWN = 15
HORIZON = 15
DIV_FLOW = 0.08          # |delta| / volume over the window
WHALE_SD = 4.0
WHALE_USD = 50_000
IMB_LEVEL = 0.25
IMB_RUN = 5
ROUND_TRIP_FEE = 0.001   # 0.05% taker, in and out
KINDS = ("divergence", "whale", "imbalance")


def load(db: sqlite3.Connection, since: int = 0, symbol: str | None = None) -> dict[str, list[dict]]:
    q = "SELECT symbol, minute, close, buy_usd, sell_usd, delta_usd, imbalance FROM bars WHERE minute >= ?"
    args: list = [since]
    if symbol:
        q, args = q + " AND symbol = ?", args + [symbol]
    out = defaultdict(list)
    for s, m, c, b, a, d, i in db.execute(q + " ORDER BY symbol, minute", args):
        out[s].append({"t": m, "close": c, "vol": b + a, "delta": d, "imb": i})
    return dict(out)


def segments(bars: list[dict]) -> list[list[dict]]:
    out: list[list[dict]] = []
    for b in bars:
        if out and b["t"] - out[-1][-1]["t"] <= MAX_GAP:
            out[-1].append(b)
        else:
            out.append([b])
    return out


def _prefix(xs):
    out, s = [0.0], 0.0
    for x in xs:
        s += x
        out.append(s)
    return out


def raw_states(seg: list[dict]):
    """Yield (i, kind, side) for every minute where a condition holds. side: +1 bullish, -1 bearish."""
    close = [b["close"] for b in seg]
    ret = [0.0] + [close[i] / close[i - 1] - 1 for i in range(1, len(seg))]
    absd = [abs(b["delta"]) for b in seg]
    p_d, p_v = _prefix(b["delta"] for b in seg), _prefix(b["vol"] for b in seg)
    p_r, p_r2 = _prefix(ret), _prefix(r * r for r in ret)
    p_a, p_a2 = _prefix(absd), _prefix(a * a for a in absd)

    def mean_sd(p, p2, lo, hi):
        n = hi - lo
        m = (p[hi] - p[lo]) / n
        return m, math.sqrt(max((p2[hi] - p2[lo]) / n - m * m, 0.0))

    for i in range(WARMUP, len(seg)):
        lo = i + 1 - WINDOW
        vol = p_v[i + 1] - p_v[lo]
        _, sd = mean_sd(p_r, p_r2, i + 1 - WARMUP, i + 1)
        if vol > 0 and sd > 0:
            move = close[i] / close[i - WINDOW] - 1
            flow = (p_d[i + 1] - p_d[lo]) / vol
            if abs(move) > sd * math.sqrt(WINDOW) and abs(flow) > DIV_FLOW and move * flow < 0:
                yield i, "divergence", 1 if flow > 0 else -1
        m, sd = mean_sd(p_a, p_a2, i - WARMUP, i)          # the hour before this minute
        if absd[i] >= WHALE_USD and absd[i] > m + WHALE_SD * sd:
            yield i, "whale", 1 if seg[i]["delta"] > 0 else -1
        run = [b["imb"] for b in seg[i + 1 - IMB_RUN:i + 1]]
        if all(x is not None for x in run) and (min(run) > 0 or max(run) < 0) and abs(sum(run)) / IMB_RUN > IMB_LEVEL:
            yield i, "imbalance", 1 if run[-1] > 0 else -1


def find_signals(bars: list[dict]) -> list[dict]:
    """De-duplicated signals. fwd = return over the next 15 minutes (None if not known yet)."""
    out = []
    for seg in segments(bars):
        last: dict[tuple, int] = {}
        for i, kind, side in raw_states(seg):
            prev = last.get((kind, side))
            last[(kind, side)] = i
            if prev is not None and i - prev <= COOLDOWN:
                continue
            j = i + HORIZON
            out.append({"t": seg[i]["t"], "kind": kind, "side": side, "price": seg[i]["close"],
                        "delta": seg[i]["delta"],
                        "fwd": seg[j]["close"] / seg[i]["close"] - 1 if j < len(seg) else None})
    return out


def scoreboard(data: dict[str, list[dict]]) -> list[dict]:
    """Did following each signal for 15 minutes beat being on the same side of that coin at a random time?"""
    acc = {k: [] for k in KINDS}
    for bars in data.values():
        base = [s[i + HORIZON]["close"] / s[i]["close"] - 1
                for s in segments(bars) for i in range(WARMUP, len(s) - HORIZON)]
        if not base:
            continue
        drift = sum(base) / len(base)
        for s in find_signals(bars):
            if s["fwd"] is not None:
                acc[s["kind"]].append((s["side"] * s["fwd"], s["side"] * (s["fwd"] - drift)))
    out = []
    for k, v in acc.items():
        n = len(v)
        gross = sum(x for x, _ in v) / n if n else None
        out.append({"kind": k, "n": n, "win": sum(x > 0 for x, _ in v) / n if n else None, "gross": gross,
                    "edge": sum(e for _, e in v) / n if n else None,
                    "net": gross - ROUND_TRIP_FEE if n else None})
    return out


def overview(data: dict[str, list[dict]], minutes: int = 60) -> list[dict]:
    """Per coin: price change, CVD and pressure over the last `minutes`, ordered by volume."""
    end = max((b[-1]["t"] for b in data.values() if b), default=0)
    out = []
    for sym, bars in data.items():
        w = [b for b in bars if b["t"] > end - minutes * MIN]
        if not w:
            continue
        vol, cvd = sum(b["vol"] for b in w), sum(b["delta"] for b in w)
        cells: list = [None] * minutes
        for b in w:
            cells[minutes - 1 - (end - b["t"]) // MIN] = round(b["delta"] / b["vol"], 3) if b["vol"] else 0
        out.append({"symbol": sym, "price": w[-1]["close"], "change": w[-1]["close"] / w[0]["close"] - 1,
                    "vol": vol, "cvd": cvd, "pressure": cvd / vol if vol else 0, "cells": cells})
    return sorted(out, key=lambda r: -r["vol"])
