import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from marabot.orderflow.bars import Aggregator, book_imbalance  # noqa: E402
from marabot.orderflow.collector import open_db, save  # noqa: E402

M = 1_800_000_000_000 - 1_800_000_000_000 % 60_000


def test_taker_side_and_delta():
    a = Aggregator()
    a.on_trade("X", M + 1, 100.0, 2.0, buyer_is_maker=False)   # taker buy
    a.on_trade("X", M + 2, 99.0, 1.0, buyer_is_maker=True)     # taker sell
    b = a.open["X"]
    assert (b.buy_vol, b.sell_vol) == (2.0, 1.0)
    assert b.delta_usd == pytest.approx(200 - 99)
    assert (b.open, b.high, b.low, b.close, b.trades) == (100, 100, 99, 99, 2)


def test_bar_closes_on_new_minute():
    a = Aggregator()
    a.on_trade("X", M + 5, 100, 1, False)
    closed = a.on_trade("X", M + 60_000, 101, 1, False)
    assert len(closed) == 1 and closed[0].minute == M
    assert a.open["X"].open == 101


def test_late_trade_is_dropped():
    a = Aggregator()
    a.on_trade("X", M + 60_001, 100, 1, False)
    a.on_trade("X", M + 59_999, 50, 9, False)
    assert a.open["X"].trades == 1 and a.open["X"].low == 100


def test_book_imbalance():
    assert book_imbalance([("1", "3")], [("2", "1")]) == pytest.approx(0.5)
    assert book_imbalance([], []) is None
    a = Aggregator()
    a.on_depth("X", M + 1, [("1", "3")], [("2", "1")])
    a.on_depth("X", M + 2, [("1", "1")], [("2", "3")])
    assert a.open["X"].imbalance == pytest.approx(0.0)


def test_flush_and_sqlite(tmp_path):
    a = Aggregator()
    a.on_trade("X", M + 1, 100, 1, False)
    a.on_depth("Y", M + 1, [("1", "1")], [("2", "1")])         # book only, no trades
    closed = a.flush_older_than(M + 120_000)
    db = open_db(tmp_path / "of.db")
    save(db, closed)
    rows = db.execute("SELECT symbol, delta_usd FROM bars").fetchall()
    assert rows == [("X", 100.0)]


def test_flushed_minute_is_never_reopened():
    a = Aggregator()
    a.on_trade("X", M + 1, 100, 5, False)
    assert len(a.flush_older_than(M + 60_000)) == 1
    a.on_trade("X", M + 59_000, 100, 1, False)               # late event for the flushed minute
    assert "X" not in a.open
