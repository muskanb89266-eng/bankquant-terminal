"""ML Lab, VAR/VECM, GARCH(1,1), HMM Regime Detector, SHAP & Stress Testing routes."""
from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.models.explain import explain_latest_prediction
from app.models.fundamentals import get_enriched_fundamentals
from app.models.ml_models import run_garch_forecast, run_ml_benchmark, run_var_vecm_analysis
from app.models.regime import detect_market_regimes
from app.models.sentiment import fetch_bank_sentiment
from app.models.stress import apply_custom_shock, replay_historical_crises
from app.services.calendar_service import align_price_frames
from app.services.providers.manager import horizon_to_start_date, provider_manager
from app.services.region_registry import resolve_ticker_region

router = APIRouter(prefix="/api/ml", tags=["ml"])


class MlRequest(BaseModel):
    symbol: str
    horizon: str = "2Y"
    target_horizon: int = 1
    n_splits: int = 5
    include_sentiment: bool = False
    include_fundamentals: bool = False
    seed: int = 42


class MultiSymbolRequest(BaseModel):
    symbols: List[str] = Field(..., min_length=2, max_length=10)
    horizon: str = "2Y"
    max_lags: int = 5
    irf_steps: int = 10


class GarchRequest(BaseModel):
    symbol: str
    horizon: str = "2Y"
    forecast_days: int = 10


class RegimeRequest(BaseModel):
    symbol: str
    horizon: str = "3Y"
    n_states: int = 3
    seed: int = 42


class StressRequest(BaseModel):
    symbols: List[str] = Field(..., min_length=1, max_length=15)
    weights: Optional[Dict[str, float]] = None
    base_currency: str = "USD"
    rate_bps: float = 100.0
    npa_bps: float = 150.0
    fx_shock_pct: float = -5.0
    market_shock_pct: float = -15.0


@router.post("/run")
def api_ml_run(req: MlRequest):
    sym = req.symbol.strip().upper()
    df, meta = provider_manager.get_history(sym, start=horizon_to_start_date(req.horizon), interval="1d")
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No price data for {sym}.")

    sent_score = None
    if req.include_sentiment:
        s = fetch_bank_sentiment(sym)
        if s.get("status") == "LIVE":
            sent_score = float(s.get("score", 0.0))

    health_score = None
    if req.include_fundamentals:
        f = get_enriched_fundamentals(sym)
        hs = (f.get("health") or {}).get("score")
        if hs is not None:
            health_score = float(hs)

    try:
        res = run_ml_benchmark(
            df,
            target_horizon=req.target_horizon,
            n_splits=req.n_splits,
            sentiment_score=sent_score,
            health_score=health_score,
            seed=req.seed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {**res, "symbol": sym, "horizon": req.horizon, "cache_meta": meta}


@router.post("/var-vecm")
def api_var_vecm(req: MultiSymbolRequest):
    syms = list(dict.fromkeys([s.strip().upper() for s in req.symbols if s.strip()]))
    start = horizon_to_start_date(req.horizon)
    series_map: Dict[str, pd.Series] = {}
    for s in syms:
        df, _ = provider_manager.get_history(s, start=start, interval="1d")
        if df is not None and not df.empty:
            series_map[s] = df["Close"]
    aligned, warns, _ = align_price_frames(series_map, method="inner")
    if aligned.shape[1] < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 symbols with overlapping history.")
    try:
        res = run_var_vecm_analysis(aligned, max_lags=req.max_lags, irf_steps=req.irf_steps)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {**res, "horizon": req.horizon, "warnings": warns}


@router.post("/garch")
def api_garch(req: GarchRequest):
    sym = req.symbol.strip().upper()
    df, meta = provider_manager.get_history(sym, start=horizon_to_start_date(req.horizon), interval="1d")
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No data for {sym}.")
    try:
        res = run_garch_forecast(df["Close"], horizon=req.forecast_days)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {**res, "symbol": sym, "horizon": req.horizon, "cache_meta": meta}


@router.post("/regime")
def api_regime(req: RegimeRequest):
    sym = req.symbol.strip().upper()
    df, meta = provider_manager.get_history(sym, start=horizon_to_start_date(req.horizon), interval="1d")
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No data for {sym}.")
    try:
        res = detect_market_regimes(df["Close"], n_states=req.n_states, seed=req.seed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {**res, "symbol": sym, "horizon": req.horizon, "cache_meta": meta}


@router.post("/shap")
def api_shap(req: MlRequest):
    sym = req.symbol.strip().upper()
    df, meta = provider_manager.get_history(sym, start=horizon_to_start_date(req.horizon), interval="1d")
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No data for {sym}.")
    sent_score = None
    if req.include_sentiment:
        s = fetch_bank_sentiment(sym)
        if s.get("status") == "LIVE":
            sent_score = float(s.get("score", 0.0))
    health_score = None
    if req.include_fundamentals:
        f = get_enriched_fundamentals(sym)
        hs = (f.get("health") or {}).get("score")
        if hs is not None:
            health_score = float(hs)
    try:
        res = explain_latest_prediction(
            df,
            target_horizon=req.target_horizon,
            sentiment_score=sent_score,
            health_score=health_score,
            seed=req.seed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {**res, "symbol": sym, "horizon": req.horizon, "cache_meta": meta}


@router.post("/stress")
def api_stress(req: StressRequest):
    syms = list(dict.fromkeys([s.strip().upper() for s in req.symbols if s.strip()]))
    weights = req.weights or {s: 1.0 / len(syms) for s in syms}
    # Normalize weights
    tot = sum(weights.get(s, 0.0) for s in syms) or 1.0
    norm_w = {s: float(weights.get(s, 0.0)) / tot for s in syms}

    regions = list({resolve_ticker_region(s).get("region", "US") for s in syms})
    # Pull long history back to 2008 for genuine historical replays
    hist_map: Dict[str, pd.DataFrame] = {}
    for s in syms:
        df, _ = provider_manager.get_history(s, start="2008-01-01", interval="1d")
        hist_map[s] = df

    historical = replay_historical_crises(hist_map, norm_w, regions)
    custom = apply_custom_shock(
        syms,
        norm_w,
        base_currency=req.base_currency,
        rate_bps=req.rate_bps,
        npa_bps=req.npa_bps,
        fx_shock_pct=req.fx_shock_pct,
        market_shock_pct=req.market_shock_pct,
    )
    return {
        "symbols": syms,
        "regions": regions,
        "weights": {k: round(v, 4) for k, v in norm_w.items()},
        "historical_crises": historical,
        "custom_shock": custom,
    }
