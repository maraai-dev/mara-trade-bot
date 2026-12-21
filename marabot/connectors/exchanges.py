"""Seven exchanges, public best bid/ask (spot, except Hyperliquid perps)."""
from __future__ import annotations

from .base import Connector, Ticker


class Binance(Connector):
    name, key_env = "binance", ("BINANCE_API_KEY", "BINANCE_API_SECRET")

    def ticker(self, base, quote="USDT"):
        d = self._get("https://api.binance.com/api/v3/ticker/bookTicker", {"symbol": base + quote})
        return Ticker(self.name, f"{base}/{quote}", float(d["bidPrice"]), float(d["askPrice"]))


class OKX(Connector):
    name, key_env = "okx", ("OKX_API_KEY", "OKX_API_SECRET", "OKX_PASSPHRASE")

    def ticker(self, base, quote="USDT"):
        d = self._get("https://www.okx.com/api/v5/market/ticker", {"instId": f"{base}-{quote}"})["data"][0]
        return Ticker(self.name, f"{base}/{quote}", float(d["bidPx"]), float(d["askPx"]))


class Bitget(Connector):
    name, key_env = "bitget", ("BITGET_API_KEY", "BITGET_API_SECRET", "BITGET_PASSPHRASE")

    def ticker(self, base, quote="USDT"):
        d = self._get("https://api.bitget.com/api/v2/spot/market/tickers", {"symbol": base + quote})["data"][0]
        return Ticker(self.name, f"{base}/{quote}", float(d["bidPr"]), float(d["askPr"]))


class Gate(Connector):
    name, key_env = "gate", ("GATE_API_KEY", "GATE_API_SECRET")

    def ticker(self, base, quote="USDT"):
        d = self._get("https://api.gateio.ws/api/v4/spot/tickers", {"currency_pair": f"{base}_{quote}"})[0]
        return Ticker(self.name, f"{base}/{quote}", float(d["highest_bid"]), float(d["lowest_ask"]))


class KuCoin(Connector):
    name, key_env = "kucoin", ("KUCOIN_API_KEY", "KUCOIN_API_SECRET", "KUCOIN_PASSPHRASE")

    def ticker(self, base, quote="USDT"):
        d = self._get("https://api.kucoin.com/api/v1/market/orderbook/level1", {"symbol": f"{base}-{quote}"})["data"]
        return Ticker(self.name, f"{base}/{quote}", float(d["bestBid"]), float(d["bestAsk"]))


class BingX(Connector):
    name, key_env = "bingx", ("BINGX_API_KEY", "BINGX_API_SECRET")

    def ticker(self, base, quote="USDT"):
        d = self._get("https://open-api.bingx.com/openApi/spot/v1/ticker/bookTicker", {"symbol": f"{base}-{quote}"})["data"][0]
        return Ticker(self.name, f"{base}/{quote}", float(d["bidPrice"]), float(d["askPrice"]))


class Hyperliquid(Connector):
    """Perps, quoted in USD(C). One POST endpoint for all public info."""
    name, key_env = "hyperliquid", ("HYPERLIQUID_ACCOUNT_ADDRESS", "HYPERLIQUID_AGENT_PRIVATE_KEY")

    def ticker(self, base, quote="USDT"):
        import requests
        r = requests.post("https://api.hyperliquid.xyz/info", json={"type": "l2Book", "coin": base}, timeout=10)
        r.raise_for_status()
        bids, asks = r.json()["levels"]
        return Ticker(self.name, f"{base}/USD-perp", float(bids[0]["px"]), float(asks[0]["px"]))


ALL = {c.name: c for c in (Binance(), OKX(), Bitget(), Gate(), KuCoin(), BingX(), Hyperliquid())}
