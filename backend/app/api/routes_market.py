"""Market discovery, region registry, status, OHLCV + indicators, quotes, and watchlist routes."""
from __future__ import annotations

from typing import List, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from app.models.technicals import compute_indicators
from app.services.cache import cache
from app.services.currency_service import SUPPORTED_BASE_CURRENCIES
from app.services.providers.manager import horizon_to_start_date, provider_manager
from app.services.region_registry import (
    get_all_market_statuses,
    get_crises_for_regions,
    get_region,
    list_presets,
    list_regions,
    resolve_ticker_region,
)

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/regions")
def api_regions():
    return {
        "regions": list_regions(),
        "base_currencies": SUPPORTED_BASE_CURRENCIES,
    }


@router.get("/presets")
def api_presets():
    return {"presets": list_presets()}


@router.get("/crises")
def api_crises(regions: Optional[str] = Query(default=None, description="Comma-separated region codes")):
    reg_list = [r.strip().upper() for r in regions.split(",") if r.strip()] if regions else ["US", "IN", "EU", "GB", "JP"]
    return {"events": get_crises_for_regions(reg_list)}


@router.get("/status")
def api_market_status(regions: Optional[str] = Query(default=None, description="Comma-separated region codes")):
    reg_list = [r.strip().upper() for r in regions.split(",") if r.strip()] if regions else None
    return {"markets": get_all_market_statuses(reg_list)}


@router.get("/search")
def api_search(
    q: str = Query(default="", description="Bank name or ticker"),
    region: Optional[str] = Query(default=None),
    limit: int = Query(default=12, ge=1, le=30),
):
    results = provider_manager.search_tickers(q, region=region, limit=limit)
    return {"query": q, "results": results}


@router.get("/resolve/{symbol}")
def api_resolve_ticker(symbol: str):
    meta = resolve_ticker_region(symbol)
    reg = get_region(meta.get("region", "US")) or {}
    return {"ticker": meta, "region_config": reg}


@router.get("/quote/{symbol}")
def api_quote(symbol: str, refresh: bool = False):
    q = provider_manager.get_quote(symbol, force_refresh=refresh)
    return q


@router.get("/watchlist")
def api_watchlist(
    symbols: str = Query(..., description="Comma-separated tickers"),
    refresh: bool = False,
):
    sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()][:25]
    quotes = [provider_manager.get_quote(sym, force_refresh=refresh) for sym in sym_list]
    return {"quotes": quotes}


@router.get("/ohlcv/{symbol}")
def api_ohlcv(
    symbol: str,
    interval: str = Query(default="1d", pattern="^(1m|2m|5m|15m|30m|60m|1h|1d|1wk|1mo)$"),
    horizon: str = Query(default="1Y"),
    indicators: bool = Query(default=True),
    refresh: bool = False,
):
    sym = symbol.strip().upper()
    meta_ticker = resolve_ticker_region(sym)

    period = None
    start = None
    if interval in ("1m", "2m"):
        period = "5d"
    elif interval in ("5m", "15m", "30m"):
        period = "1mo"
    elif interval in ("60m", "1h"):
        period = "3mo"
    else:
        start = horizon_to_start_date(horizon)

    df, fetch_meta = provider_manager.get_history(
        sym, start=start, interval=interval, period=period, force_refresh=refresh
    )
    if df is None or df.empty:
        raise HTTPException(
            status_code=404,
            detail=f"No OHLCV data available for {sym} (interval={interval}). {fetch_meta.get('error', '')}",
        )

    work = compute_indicators(df) if indicators else df.copy()
    records: List[dict] = []
    for dt, row in work.iterrows():
        rec = {
            "date": dt.strftime("%Y-%m-%d %H:%M") if interval not in ("1d", "1wk", "1mo") else dt.strftime("%Y-%m-%d"),
            "open": None if pd.isna(row.get("Open")) else round(float(row["Open"]), 4),
            "high": None if pd.isna(row.get("High")) else round(float(row["High"]), 4),
            "low": None if pd.isna(row.get("Low")) else round(float(row["Low"]), 4),
            "close": None if pd.isna(row.get("Close")) else round(float(row["Close"]), 4),
            "volume": None if pd.isna(row.get("Volume")) else int(row["Volume"]),
        }
        if indicators:
            for src_col, dst_key in [
                ("SMA20", "sma20"),
                ("SMA50", "sma50"),
                ("SMA200", "sma200"),
                ("EMA12", "ema12"),
                ("EMA26", "ema26"),
                ("BB_UPPER", "bb_upper"),
                ("BB_MID", "bb_mid"),
                ("BB_LOWER", "bb_lower"),
                ("RSI14", "rsi14"),
                ("MACD", "macd"),
                ("MACD_SIGNAL", "macd_signal"),
                ("MACD_HIST", "macd_hist"),
            ]:
                val = row.get(src_col)
                rec[dst_key] = None if (val is None or pd.isna(val)) else round(float(val), 4)
        records.append(rec)

    return {
        "symbol": sym,
        "ticker_meta": meta_ticker,
        "interval": interval,
        "horizon": horizon,
        "count": len(records),
        "cache_meta": fetch_meta,
        "candles": records,
    }


@router.get("/providers")
def api_providers():
    return {
        "providers": provider_manager.list_provider_status(),
        "cache": cache.stats(),
    }
