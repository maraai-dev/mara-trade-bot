import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from marabot.connectors import ALL  # noqa: E402
from marabot.connectors.base import Ticker  # noqa: E402
from marabot.paper import PaperAccount  # noqa: E402

T = Ticker("binance", "BTC/USDT", 99.0, 100.0)


def test_buy_then_sell_round_trip_loses_spread_and_fees():
    a = PaperAccount(cash=1000)
    a.order(T, "buy", 1000)
    a.order(T, "sell", 10**9)
    assert a.state["positions"] == {}
    assert a.state["cash"] == pytest.approx(1000 * 0.999 / 100 * 99 * 0.999)


def test_cannot_overspend_or_sell_nothing():
    a = PaperAccount(cash=50)
    with pytest.raises(ValueError):
        a.order(T, "buy", 100)
    with pytest.raises(ValueError):
        a.order(T, "sell", 10)


def test_state_persists(tmp_path):
    p = tmp_path / "s.json"
    PaperAccount(p, cash=500).order(T, "buy", 100)
    assert PaperAccount(p).state["cash"] == 400


def test_seven_exchanges_and_live_orders_are_disabled():
    assert set(ALL) == {"binance", "okx", "bitget", "gate", "kucoin", "bingx", "hyperliquid"}
    with pytest.raises(NotImplementedError):
        ALL["binance"].place_order("BTC/USDT", "buy", 1)
