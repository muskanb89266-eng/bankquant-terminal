"""News sentiment and combined Model Confidence Meter routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.models.confidence import compute_confidence_meter
from app.models.sentiment import fetch_bank_sentiment
from app.services.providers.manager import horizon_to_start_date, provider_manager

router = APIRouter(prefix="/api/sentiment", tags=["sentiment"])


@router.get("/confidence/{symbol}")
def api_confidence(
    symbol: str,
    horizon: str = Query(default="1Y"),
    base_currency: str = Query(default="USD"),
):
    sym = symbol.strip().upper()
    df, meta = provider_manager.get_history(sym, start=horizon_to_start_date(horizon), interval="1d")
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No data for {sym}.")
    res = compute_confidence_meter(sym, df)
    return {**res, "horizon": horizon, "base_currency": base_currency, "cache_meta": meta}


@router.get("/{symbol}")
def api_sentiment(symbol: str, refresh: bool = False):
    return fetch_bank_sentiment(symbol, force_refresh=refresh)
