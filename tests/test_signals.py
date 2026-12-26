import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from marabot.orderflow import signals as S  # noqa: E402


def bars(n=120, **over):
    """Quiet market: tiny alternating price and flow, neutral book."""
    out = [{"t": i * S.MIN, "close": 100 + (i % 2) * 0.01, "vol": 10_000.0,
            "delta": 100.0 * (-1) ** i, "imb": 0.05 * (-1) ** i} for i in range(n)]
    for i, patch in over.get("patch", {}).items():
        out[i].update(patch)
    return out


def kinds(b):
    return [(s["kind"], s["side"], s["t"] // S.MIN) for s in S.find_signals(b)]


def test_quiet_market_has_no_signals():
    assert kinds(bars()) == []


def test_whale_minute():
    assert kinds(bars(patch={80: {"delta": -900_000.0, "vol": 10**9}})) == [("whale", -1, 80)]


def test_imbalance_needs_five_minutes_and_fires_once():
    assert kinds(bars(patch={i: {"imb": 0.6} for i in range(80, 83)})) == []
    got = kinds(bars(patch={i: {"imb": 0.6} for i in range(80, 90)}))
    assert len(got) == 1 and got[0][:2] == ("imbalance", 1)


def test_divergence_price_down_flow_up():
    b = bars(patch={i: {"close": 100 - (i - 79) * 0.05, "delta": 3000.0} for i in range(80, 95)})
    got = kinds(b)
    assert got and got[0][:2] == ("divergence", 1)


def test_signals_do_not_use_the_future():
    b = bars(200, patch={**{i: {"imb": 0.6} for i in range(80, 90)}, 120: {"delta": 900_000.0}})
    full = kinds(b)
    for cut in (86, 121, 150):
        assert kinds(b[:cut]) == [k for k in full if k[2] < cut]


def test_gap_restarts_warmup_and_blocks_forward_returns():
    b = bars(patch={75: {"delta": 900_000.0}})
    for x in b[80:]:
        x["t"] += 600 * S.MIN
    s = S.find_signals(b)
    assert len(s) == 1 and s[0]["fwd"] is None


def test_scoreboard_sign_and_fee():
    b = bars(patch={80: {"delta": -900_000.0}, 95: {"close": 99.0}})
    row = next(r for r in S.scoreboard({"X": b}) if r["kind"] == "whale")
    assert row["n"] == 1 and row["win"] == 1
    assert row["gross"] == pytest.approx(0.01)
    assert row["net"] == pytest.approx(0.009)


def test_overview_window():
    o = S.overview({"X": bars()})[0]
    assert len(o["cells"]) == 60 and o["cvd"] == pytest.approx(0)
