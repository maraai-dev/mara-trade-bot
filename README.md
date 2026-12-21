# 🤖 Mara AI · Trade Bot

Early skeleton of a multi-exchange trading bot: one interface over **Hyperliquid, Binance, OKX, Bitget, Gate, KuCoin and BingX**, a local dashboard, and a paper account. **No live orders yet** — by design.

```bash
pip install -r requirements.txt
python -m marabot          # open http://127.0.0.1:8777
python -m pytest -q
```

## What works today (v0.0.1)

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

Next: CVD and price/delta divergence on top of these bars, then backtests.

## Roadmap

- [ ] Signed private API per exchange: balances first (read-only keys)
- [ ] Unified order model: limit / market, client order ids, status polling
- [ ] Hyperliquid via API (agent) wallet, never the main wallet key
- [ ] Risk layer: max position, daily loss limit, kill switch
- [x] Order-flow recorder for Binance Futures (trades + book imbalance)
- [ ] Signals: CVD, delta divergence, persistent imbalance
- [ ] Strategies plugged in from [mara-ai-backtester](https://github.com/maraai-dev/mara-ai-backtester)
- [ ] Live mode behind an explicit flag + confirmation

## Safety

- Keys live only in `.env` (gitignored). See `.env.example`.
- Use read-only or trade-only keys. **Never enable withdrawals on a bot key.**
- The server binds to 127.0.0.1 only.

Note: Hyperliquid quotes are perpetuals in USD, the rest are spot USDT, so small gaps between them are expected.

---

Not financial advice. Built by **Mara AI** with Claude.
