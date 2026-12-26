# 🤖 Mara AI · Trade Bot

Early skeleton of a multi-exchange trading bot: one interface over **Hyperliquid, Binance, OKX, Bitget, Gate, KuCoin and BingX**, a local dashboard, and a paper account. **No live orders yet** — by design.

![Dashboard on order flow recorded on 21 Dec 2026](docs/dashboard.jpg)

_The dashboard replaying order flow recorded on 21 Dec 2026._

On Windows, double-click **`start.bat`**: it installs the dependencies, starts the order-flow collector and opens the dashboard. Or by hand:

```bash
pip install -r requirements.txt
python -m marabot          # open http://127.0.0.1:8777
python -m pytest -q
```

## What works today (v0.1.0)

- **Mara's mood**: a face that reacts to net taker flow across all 30 coins over the last hour
- **Price + CVD chart** per coin with signal markers and a crosshair, 1h to 24h
- **Flow heatmap**: who was pushing, buyers or sellers, minute by minute for every coin
- **Signal feed** with what happened 15 minutes later, and an optional whale sound

- Live best bid/ask from all 7 exchanges (public endpoints, no keys), fetched in parallel
- Dashboard: quotes table, best bid/ask highlighted, cross-exchange gap, auto-refresh every 15 s
- Paper orders: fill at the live bid/ask with a 0.1% fee, saved to `state/paper.json`
- `API keys` column shows which exchanges have keys in `.env` (they are read, never used yet)

## Order flow collector (Binance Futures)

Step 1 of the strategy work: record order flow so signals can be backtested on real data.

```bash
python -m marabot.orderflow --top 30            # run until Ctrl+C
python -m marabot.orderflow --top 30 --minutes 60
```

- Picks the top-N USDT perpetuals by 24h volume.
- Streams every aggregated trade (`/market` endpoint) and the top-10 book every 500 ms (`/public` endpoint), reconnecting on drops.
- Writes closed **1-minute bars** to `state/orderflow.db` (SQLite): OHLC, taker buy/sell volume, **delta in USD**, trade count, and **book imbalance** (bid vs ask size over 10 levels, averaged over the minute, −1…+1).
- 30 symbols ≈ 350–450 messages/s in a calm market; one Python process uses a few % CPU.

## Signals

| signal | fires when |
|---|---|
| Divergence | price moved more than one sigma over 15 minutes while taker flow leaned at least 8% the other way |
| Whale minute | one minute of net flow is 4 standard deviations above that coin's previous hour, and at least $50K |
| Book imbalance | the top 10 book levels leaned the same way for 5 minutes, by 0.25 or more on average |

Signals only use data up to the minute they fire, and a gap in the recording restarts the one-hour warm-up.

The dashboard scores them on everything recorded so far. **First 10.5 hours (30 coins, 21 Dec 2026), 15 minutes after each signal:**

| signal | count | right | avg move | after 0.10% fees |
|---|---:|---:|---:|---:|
| Divergence | 40 | 65% | +0.123% | +0.023% |
| Whale minute | 232 | 38% | -0.111% | -0.211% |
| Book imbalance | 101 | 50% | -0.041% | -0.141% |

Half a day of one market is far too little to trust. The interesting hint is that following whales lost money: price tended to snap back. Slippage is not included.

## Roadmap

- [ ] Signed private API per exchange: balances first (read-only keys)
- [ ] Unified order model: limit / market, client order ids, status polling
- [ ] Hyperliquid via API (agent) wallet, never the main wallet key
- [ ] Risk layer: max position, daily loss limit, kill switch
- [x] Order-flow recorder for Binance Futures (trades + book imbalance)
- [x] Signals: CVD, delta divergence, persistent imbalance, whale minutes
- [ ] Paper-trade the signals automatically once there are weeks of data
- [ ] Strategies plugged in from [mara-ai-backtester](https://github.com/maraai-dev/mara-ai-backtester)
- [ ] Live mode behind an explicit flag + confirmation

## Safety

- Keys live only in `.env` (gitignored). See `.env.example`.
- Use read-only or trade-only keys. **Never enable withdrawals on a bot key.**
- The server binds to 127.0.0.1 only.

Note: Hyperliquid quotes are perpetuals in USD, the rest are spot USDT, so small gaps between them are expected.

---

Not financial advice. Built by **Mara AI** with Claude.
