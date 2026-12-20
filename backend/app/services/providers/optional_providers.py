"""Optional commercial & regional broker data provider adapters.

Each adapter activates automatically when its API key(s) are set via .env or the Settings page.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
import pandas as pd

from app.config import settings
from app.services.providers.base import MarketDataProvider


class AlphaVantageProvider(MarketDataProvider):
    name = "alpha_vantage"
    requires_api_key = True

    def is_configured(self) -> bool:
        return bool(settings.get_key("ALPHA_VANTAGE_API_KEY"))

    def fetch_history(
        self, symbol: str, start: Optional[str] = None, end: Optional[str] = None,
        interval: str = "1d", period: Optional[str] = None,
    ) -> pd.DataFrame:
        key = settings.get_key("ALPHA_VANTAGE_API_KEY")
        if not key:
            return pd.DataFrame()
        url = "https://www.alphavantage.co/query"
        params = {
            "function": "TIME_SERIES_DAILY_ADJUSTED",
            "symbol": symbol,
            "outputsize": "full",
            "apikey": key,
        }
        with httpx.Client(timeout=15) as client:
            r = client.get(url, params=params)
            data = r.json().get("Time Series (Daily)", {})
        if not data:
            return pd.DataFrame()
        rows = []
        for dt_str, vals in data.items():
            rows.append({
                "Date": pd.to_datetime(dt_str),
                "Open": float(vals["1. open"]),
                "High": float(vals["2. high"]),
                "Low": float(vals["3. low"]),
                "Close": float(vals["5. adjusted close"]),
                "Volume": float(vals["6. volume"]),
            })
        df = pd.DataFrame(rows).set_index("Date").sort_index()
        if start:
            df = df.loc[df.index >= pd.to_datetime(start)]
        if end:
            df = df.loc[df.index <= pd.to_datetime(end)]
        return df

    def fetch_quote(self, symbol: str) -> Dict[str, Any]:
        key = settings.get_key("ALPHA_VANTAGE_API_KEY")
        if not key:
            return {}
        with httpx.Client(timeout=10) as client:
            r = client.get(
                "https://www.alphavantage.co/query",
                params={"function": "GLOBAL_QUOTE", "symbol": symbol, "apikey": key},
            )
            q = r.json().get("Global Quote", {})
        if not q:
            return {}
        return {
            "symbol": symbol.upper(),
            "price": float(q.get("05. price", 0)),
            "open": float(q.get("02. open", 0)),
            "day_high": float(q.get("03. high", 0)),
            "day_low": float(q.get("04. low", 0)),
            "previous_close": float(q.get("08. previous close", 0)),
            "volume": int(float(q.get("06. volume", 0))),
            "change": float(q.get("09. change", 0)),
            "change_pct": float(str(q.get("10. change percent", "0")).replace("%", "")),
            "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "source": "alpha_vantage",
        }


class TwelveDataProvider(MarketDataProvider):
    name = "twelve_data"
    requires_api_key = True

    def is_configured(self) -> bool:
        return bool(settings.get_key("TWELVE_DATA_API_KEY"))

    def fetch_history(
        self, symbol: str, start: Optional[str] = None, end: Optional[str] = None,
        interval: str = "1d", period: Optional[str] = None,
    ) -> pd.DataFrame:
        key = settings.get_key("TWELVE_DATA_API_KEY")
        if not key:
            return pd.DataFrame()
        td_interval = {"1d": "1day", "1h": "1h", "15m": "15min", "5m": "5min"}.get(interval, "1day")
        params: Dict[str, Any] = {
            "symbol": symbol,
            "interval": td_interval,
            "outputsize": 5000,
            "apikey": key,
        }
        if start:
            params["start_date"] = start
        if end:
            params["end_date"] = end
        with httpx.Client(timeout=15) as client:
            r = client.get("https://api.twelvedata.com/time_series", params=params)
            vals = r.json().get("values", [])
        if not vals:
            return pd.DataFrame()
        rows = [
            {
                "Date": pd.to_datetime(v["datetime"]),
                "Open": float(v["open"]),
                "High": float(v["high"]),
                "Low": float(v["low"]),
                "Close": float(v["close"]),
                "Volume": float(v.get("volume", 0)),
            }
            for v in vals
        ]
        return pd.DataFrame(rows).set_index("Date").sort_index()

    def fetch_quote(self, symbol: str) -> Dict[str, Any]:
        key = settings.get_key("TWELVE_DATA_API_KEY")
        if not key:
            return {}
        with httpx.Client(timeout=10) as client:
            r = client.get(
                "https://api.twelvedata.com/quote",
                params={"symbol": symbol, "apikey": key},
            )
            q = r.json()
        if "close" not in q:
            return {}
        return {
            "symbol": symbol.upper(),
            "price": float(q["close"]),
            "open": float(q.get("open", 0)),
            "day_high": float(q.get("high", 0)),
            "day_low": float(q.get("low", 0)),
            "previous_close": float(q.get("previous_close", 0)),
            "volume": int(float(q.get("volume", 0) or 0)),
            "change": float(q.get("change", 0)),
            "change_pct": float(q.get("percent_change", 0)),
            "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "source": "twelve_data",
        }


class FinnhubProvider(MarketDataProvider):
    name = "finnhub"
    requires_api_key = True

    def is_configured(self) -> bool:
        return bool(settings.get_key("FINNHUB_API_KEY"))

    def fetch_history(
        self, symbol: str, start: Optional[str] = None, end: Optional[str] = None,
        interval: str = "1d", period: Optional[str] = None,
    ) -> pd.DataFrame:
        return pd.DataFrame()  # Finnhub free tier prioritizes real-time quotes

    def fetch_quote(self, symbol: str) -> Dict[str, Any]:
        key = settings.get_key("FINNHUB_API_KEY")
        if not key:
            return {}
        with httpx.Client(timeout=10) as client:
            r = client.get(
                "https://finnhub.io/api/v1/quote",
                params={"symbol": symbol, "token": key},
            )
            q = r.json()
        if not q.get("c"):
            return {}
        return {
            "symbol": symbol.upper(),
            "price": float(q["c"]),
            "open": float(q.get("o", 0)),
            "day_high": float(q.get("h", 0)),
            "day_low": float(q.get("l", 0)),
            "previous_close": float(q.get("pc", 0)),
            "change": float(q.get("d", 0) or 0),
            "change_pct": float(q.get("dp", 0) or 0),
            "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "source": "finnhub",
        }


class PolygonProvider(MarketDataProvider):
    name = "polygon"
    requires_api_key = True

    def is_configured(self) -> bool:
        return bool(settings.get_key("POLYGON_API_KEY"))

    def fetch_history(
        self, symbol: str, start: Optional[str] = None, end: Optional[str] = None,
        interval: str = "1d", period: Optional[str] = None,
    ) -> pd.DataFrame:
        key = settings.get_key("POLYGON_API_KEY")
        if not key or "." in symbol:
            return pd.DataFrame()
        s = start or "2020-01-01"
        e = end or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        url = f"https://api.polygon.io/v2/aggs/ticker/{symbol.upper()}/range/1/day/{s}/{e}"
        with httpx.Client(timeout=15) as client:
            r = client.get(url, params={"adjusted": "true", "sort": "asc", "apiKey": key})
            results = r.json().get("results", [])
        if not results:
            return pd.DataFrame()
        rows = [
            {
                "Date": pd.to_datetime(v["t"], unit="ms"),
                "Open": float(v["o"]),
                "High": float(v["h"]),
                "Low": float(v["l"]),
                "Close": float(v["c"]),
                "Volume": float(v.get("v", 0)),
            }
            for v in results
        ]
        return pd.DataFrame(rows).set_index("Date").sort_index()

    def fetch_quote(self, symbol: str) -> Dict[str, Any]:
        return {}


class IndiaBrokerAdapter(MarketDataProvider):
    """Adapter hook for Angel One SmartAPI & Zerodha Kite Connect (India NSE/BSE)."""

    name = "india_broker"
    requires_api_key = True

    def is_configured(self) -> bool:
        angel = settings.get_key("ANGEL_ONE_API_KEY") and settings.get_key("ANGEL_ONE_CLIENT_CODE")
        kite = settings.get_key("ZERODHA_API_KEY") and settings.get_key("ZERODHA_ACCESS_TOKEN")
        return bool(angel or kite)

    def fetch_history(
        self, symbol: str, start: Optional[str] = None, end: Optional[str] = None,
        interval: str = "1d", period: Optional[str] = None,
    ) -> pd.DataFrame:
        # Requires active exchange token mapping & broker SDK session
        return pd.DataFrame()

    def fetch_quote(self, symbol: str) -> Dict[str, Any]:
        kite_key = settings.get_key("ZERODHA_API_KEY")
        kite_tok = settings.get_key("ZERODHA_ACCESS_TOKEN")
        if kite_key and kite_tok and (symbol.endswith(".NS") or symbol.endswith(".BO")):
            exch = "NSE" if symbol.endswith(".NS") else "BSE"
            tradingsym = symbol.rsplit(".", 1)[0]
            instrument = f"{exch}:{tradingsym}"
            try:
                with httpx.Client(timeout=8) as client:
                    r = client.get(
                        "https://api.kite.trade/quote",
                        params={"i": instrument},
                        headers={"X-Kite-Version": "3", "Authorization": f"token {kite_key}:{kite_tok}"},
                    )
                    d = (r.json().get("data") or {}).get(instrument)
                if d:
                    ohlc = d.get("ohlc", {})
                    prev = float(ohlc.get("close", 0) or 0)
                    px = float(d.get("last_price", 0))
                    chg = px - prev if prev else 0.0
                    pct = (chg / prev * 100.0) if prev else 0.0
                    return {
                        "symbol": symbol.upper(),
                        "price": px,
                        "open": ohlc.get("open"),
                        "day_high": ohlc.get("high"),
                        "day_low": ohlc.get("low"),
                        "previous_close": prev,
                        "volume": d.get("volume"),
                        "change": round(chg, 4),
                        "change_pct": round(pct, 4),
                        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                        "source": "zerodha_kite",
                    }
            except Exception:
                return {}
        return {}
