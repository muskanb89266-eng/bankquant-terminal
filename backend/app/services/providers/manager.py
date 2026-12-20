"""Unified data provider manager with caching, TTL, stale fallback, and universal search."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from app.config import settings
from app.services.cache import cache, utc_now_iso
from app.services.providers.base import MarketDataProvider
from app.services.providers.optional_providers import (
    AlphaVantageProvider,
    FinnhubProvider,
    IndiaBrokerAdapter,
    PolygonProvider,
    TwelveDataProvider,
)
from app.services.providers.yfinance_provider import YFinanceProvider
from app.services.region_registry import (
    build_ticker_index,
    get_exchange_status,
    get_region,
    resolve_ticker_region,
)


HORIZON_TO_DAYS: Dict[str, int] = {
    "1M": 32,
    "1Q": 95,
    "6M": 186,
    "1Y": 370,
    "2Y": 735,
    "3Y": 1100,
    "4Y": 1465,
    "5Y": 1835,
    "6Y": 2200,
    "7Y": 2565,
    "8Y": 2930,
    "9Y": 3295,
    "10Y": 3665,
}


def horizon_to_start_date(horizon: str) -> str:
    days = HORIZON_TO_DAYS.get(horizon.upper(), 370)
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")


class ProviderManager:
    def __init__(self) -> None:
        self.yfinance = YFinanceProvider()
        self.providers: List[MarketDataProvider] = [
            IndiaBrokerAdapter(),
            PolygonProvider(),
            FinnhubProvider(),
            TwelveDataProvider(),
            AlphaVantageProvider(),
            self.yfinance,
        ]

    def list_provider_status(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": p.name,
                "requires_api_key": p.requires_api_key,
                "configured": p.is_configured(),
                "role": "primary" if p.name == "yfinance" else "adapter",
            }
            for p in self.providers
        ]

    def get_history(
        self,
        symbol: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        interval: str = "1d",
        period: Optional[str] = None,
        force_refresh: bool = False,
        category: str = "history",
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        sym = symbol.strip().upper()
        cache_key = f"{category}:{sym}:{start or ''}:{end or ''}:{interval}:{period or ''}"
        ttl = settings.cache_ttl_fx if sym.endswith("=X") else settings.cache_ttl_history

        if not force_refresh:
            cached = cache.get_dataframe(cache_key, allow_stale=False)
            if cached is not None:
                df, meta = cached
                return df, meta

        # Fetch from configured providers (yfinance primary for broad global coverage)
        order = [self.yfinance] + [p for p in self.providers if p.name != "yfinance" and p.is_configured()]
        last_err = None
        for prov in order:
            try:
                t0 = time.perf_counter()
                df = prov.fetch_history(sym, start=start, end=end, interval=interval, period=period)
                latency_ms = round((time.perf_counter() - t0) * 1000, 1)
                if df is not None and not df.empty:
                    cached_at = cache.set_dataframe(
                        cache_key,
                        category,
                        df,
                        ttl_seconds=ttl,
                        source=prov.name,
                        extra_meta={"latency_ms": latency_ms, "interval": interval},
                    )
                    return df, {
                        "cached_at": cached_at,
                        "source": prov.name,
                        "from_cache": False,
                        "is_stale": False,
                        "latency_ms": latency_ms,
                    }
            except Exception as exc:
                last_err = str(exc)

        # Fallback to stale cache rather than crashing during rate limits / offline use
        stale = cache.get_dataframe(cache_key, allow_stale=True)
        if stale is not None:
            df, meta = stale
            meta["warning"] = f"Live fetch failed ({last_err}); serving stale cached data."
            return df, meta

        return pd.DataFrame(), {
            "cached_at": None,
            "source": "unavailable",
            "from_cache": False,
            "is_stale": True,
            "error": last_err or f"No data returned for {sym}",
        }

    def get_quote(self, symbol: str, force_refresh: bool = False) -> Dict[str, Any]:
        sym = symbol.strip().upper()
        cache_key = f"quote:{sym}"
        info = resolve_ticker_region(sym)
        reg = get_region(info.get("region", "US")) or {}
        exch_list = reg.get("exchanges", [])
        exch = next((e for e in exch_list if e.get("code") == info.get("exchange")), exch_list[0] if exch_list else {})
        mkt_status = get_exchange_status(exch, info.get("region", "US"), reg) if exch else {"is_open": False, "status": "CLOSED"}

        if not force_refresh:
            cached = cache.get(cache_key, allow_stale=False)
            if cached is not None:
                payload, meta = cached
                payload["cached_at"] = meta["cached_at"]
                payload["from_cache"] = True
                payload["market_status"] = mkt_status["status"]
                payload["feed_status"] = "MARKET CLOSED" if not mkt_status["is_open"] else "DELAYED"
                payload["latency_ms"] = payload.get("latency_ms", 0)
                return payload

        # Prefer configured live broker/quote adapters, fall back to yfinance
        quote_order = [
            p for p in self.providers if p.is_configured() and p.name in ("india_broker", "finnhub", "twelve_data", "alpha_vantage")
        ] + [self.yfinance]

        last_err = None
        for prov in quote_order:
            try:
                t0 = time.perf_counter()
                q = prov.fetch_quote(sym)
                latency_ms = round((time.perf_counter() - t0) * 1000, 1)
                if q and q.get("price") is not None:
                    q.setdefault("name", info.get("name", sym))
                    q.setdefault("region", info.get("region"))
                    q.setdefault("exchange", info.get("exchange"))
                    q.setdefault("flag", info.get("flag"))
                    q.setdefault("locale", info.get("locale"))
                    q.setdefault("currency", info.get("currency"))
                    q["latency_ms"] = latency_ms
                    q["market_status"] = mkt_status["status"]
                    q["feed_status"] = (
                        "MARKET CLOSED"
                        if not mkt_status["is_open"]
                        else ("LIVE" if prov.name in ("india_broker", "finnhub") else "DELAYED")
                    )
                    q["from_cache"] = False
                    cached_at = cache.set(cache_key, "quote", q, settings.cache_ttl_price, source=prov.name)
                    q["cached_at"] = cached_at
                    return q
            except Exception as exc:
                last_err = str(exc)

        stale = cache.get(cache_key, allow_stale=True)
        if stale is not None:
            payload, meta = stale
            payload["cached_at"] = meta["cached_at"]
            payload["from_cache"] = True
            payload["is_stale"] = True
            payload["market_status"] = mkt_status["status"]
            payload["feed_status"] = "CACHED"
            payload["warning"] = f"Feed fallback ({last_err})"
            return payload

        return {
            "symbol": sym,
            "name": info.get("name", sym),
            "region": info.get("region"),
            "exchange": info.get("exchange"),
            "flag": info.get("flag"),
            "currency": info.get("currency"),
            "price": None,
            "market_status": mkt_status["status"],
            "feed_status": "UNAVAILABLE",
            "cached_at": None,
            "timestamp": utc_now_iso(),
            "error": last_err or "Unable to fetch quote",
        }

    def get_fundamentals_raw(self, symbol: str, force_refresh: bool = False) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        sym = symbol.strip().upper()
        cache_key = f"fundamentals:{sym}"
        if not force_refresh:
            cached = cache.get(cache_key, allow_stale=False)
            if cached is not None:
                return cached
        try:
            data = self.yfinance.fetch_fundamentals(sym)
            if data:
                iso = cache.set(cache_key, "fundamentals", data, settings.cache_ttl_fundamentals, source="yfinance")
                return data, {"cached_at": iso, "source": "yfinance", "from_cache": False}
        except Exception as exc:
            stale = cache.get(cache_key, allow_stale=True)
            if stale is not None:
                return stale
            return {"symbol": sym, "error": str(exc)}, {"cached_at": None, "source": "unavailable"}
        return {"symbol": sym}, {"cached_at": None, "source": "unavailable"}

    def search_tickers(self, query: str, region: Optional[str] = None, limit: int = 12) -> List[Dict[str, Any]]:
        q = query.strip()
        ql = q.lower()
        idx = build_ticker_index()
        local_matches: List[Dict[str, Any]] = []
        for sym, item in idx.items():
            if region and region.upper() not in ("ALL", "GLOBAL") and item.get("region") != region.upper():
                continue
            if not ql or ql in sym.lower() or ql in item.get("name", "").lower() or ql in item.get("region", "").lower():
                local_matches.append({**item, "source": "registry"})

        seen = {m["symbol"] for m in local_matches}
        results = local_matches[:limit]

        # Supplement with live yfinance search when query has >= 2 chars
        if len(q) >= 2 and len(results) < limit:
            remote = self.yfinance.search(q, limit=limit)
            for item in remote:
                if region and region.upper() not in ("ALL", "GLOBAL") and item.get("region") != region.upper():
                    continue
                if item["symbol"] not in seen:
                    seen.add(item["symbol"])
                    results.append(item)
                if len(results) >= limit:
                    break
        return results


provider_manager = ProviderManager()
