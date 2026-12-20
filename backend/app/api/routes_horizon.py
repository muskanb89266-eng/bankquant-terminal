"""Horizon Analysis Engine API routes: Portfolio Optimization, ARDL, Algorithmic Backtesting."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.models.ardl import run_ardl_analysis
from app.models.backtest import optimize_backtest_params, run_backtest
from app.models.portfolio import run_portfolio_optimization
from app.models.stationarity import compute_log_returns, run_stationarity_tests
from app.services.calendar_service import AlignMethod, align_price_frames
from app.services.currency_service import (
    compute_fx_risk_breakdown,
    convert_prices_and_decompose,
    fetch_fx_series_to_base,
)
from app.services.providers.manager import horizon_to_start_date, provider_manager
from app.services.region_registry import get_region, resolve_ticker_region

router = APIRouter(prefix="/api/horizon", tags=["horizon"])


class PortfolioRequest(BaseModel):
    symbols: List[str] = Field(..., min_length=2, max_length=20)
    horizon: str = "1Y"
    base_currency: str = "USD"
    use_fx_adjusted: bool = True
    align_method: AlignMethod = "inner"
    method: str = "max_sharpe"
    rf_pct: Optional[float] = None
    min_weight: float = 0.0
    max_weight: float = 1.0
    max_country_weight: Optional[float] = None
    bl_views_pct: Optional[Dict[str, float]] = None
    benchmark: Optional[str] = None
    seed: int = 42


class ArdlRequest(BaseModel):
    dependent: str
    exogenous: List[str] = Field(..., min_length=1, max_length=8)
    horizon: str = "2Y"
    base_currency: str = "USD"
    align_method: AlignMethod = "ffill"
    max_p: int = 4
    max_q: int = 4
    ic: str = "aic"
    forecast_steps: int = 10
    use_log_levels: bool = True


class BacktestRequest(BaseModel):
    symbol: str
    strategy: str = "sma_crossover"
    horizon: str = "2Y"
    params: Dict[str, Any] = Field(default_factory=dict)
    pair_symbol: Optional[str] = None
    tx_cost_bps: Optional[float] = None
    slippage_bps: Optional[float] = None
    position_size: float = 1.0
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None
    initial_capital: float = 100000.0
    rf_pct: Optional[float] = None


def load_aligned_basket(
    symbols: List[str],
    horizon: str,
    base_currency: str,
    align_method: AlignMethod = "inner",
):
    start = horizon_to_start_date(horizon)
    price_map: Dict[str, pd.Series] = {}
    currency_map: Dict[str, str] = {}
    country_map: Dict[str, str] = {}
    cache_times: Dict[str, Any] = {}
    warnings: List[str] = []

    for raw in symbols:
        sym = raw.strip().upper()
        meta = resolve_ticker_region(sym)
        df, fetch_meta = provider_manager.get_history(sym, start=start, interval="1d")
        if df is None or df.empty:
            warnings.append(f"Could not fetch {sym}: {fetch_meta.get('error', 'no data')}")
            continue
        price_map[sym] = df["Close"]
        currency_map[sym] = meta.get("currency", "USD")
        country_map[sym] = meta.get("region", "US")
        cache_times[sym] = fetch_meta.get("cached_at")

    aligned_local, align_warns, raw_counts = align_price_frames(price_map, method=align_method)
    warnings.extend(align_warns)
    if aligned_local.empty:
        raise HTTPException(status_code=404, detail="No overlapping price data found for the selected symbols.")

    # Fetch FX series for non-base currencies
    fx_series_map: Dict[str, pd.Series] = {}
    unique_ccys = set(currency_map.values())
    for ccy in unique_ccys:
        if ccy.upper() == base_currency.upper():
            continue
        fx_s, fx_pair, fx_w = fetch_fx_series_to_base(
            ccy,
            base_currency,
            start=aligned_local.index.min().strftime("%Y-%m-%d"),
            end=None,
            fetch_fn=lambda pair, s, e: provider_manager.get_history(pair, start=s, end=e, interval="1d", category="fx"),
        )
        if fx_w:
            warnings.append(fx_w)
        if not fx_s.empty:
            fx_series_map[ccy.upper()] = fx_s

    adj_prices, local_rets, fx_rets, fx_warns = convert_prices_and_decompose(
        aligned_local, currency_map, base_currency, fx_series_map
    )
    warnings.extend(fx_warns)

    return {
        "local_prices": aligned_local,
        "fx_adjusted_prices": adj_prices,
        "local_returns": local_rets,
        "fx_returns": fx_rets,
        "fx_adjusted_returns": local_rets + fx_rets,
        "currency_map": currency_map,
        "country_map": country_map,
        "raw_counts": raw_counts,
        "cache_times": cache_times,
        "warnings": warnings,
    }


@router.post("/portfolio")
def api_portfolio(req: PortfolioRequest):
    syms = list(dict.fromkeys([s.strip().upper() for s in req.symbols if s.strip()]))
    if len(syms) < 2:
        raise HTTPException(status_code=400, detail="Please provide at least 2 distinct bank tickers.")

    bundle = load_aligned_basket(syms, req.horizon, req.base_currency, req.align_method)
    if bundle["local_returns"].shape[1] < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 banks with valid price history.")

    returns = bundle["fx_adjusted_returns"] if req.use_fx_adjusted else bundle["local_returns"]

    # Determine default risk-free rate from region registry if not supplied
    first_region = resolve_ticker_region(syms[0]).get("region", "US")
    rf_pct = req.rf_pct
    if rf_pct is None:
        reg_cfg = get_region(first_region) or {}
        rf_pct = float(reg_cfg.get("risk_free_rate", {}).get("default_pct", 4.3))

    # Benchmark series for Beta
    bench_sym = req.benchmark or resolve_ticker_region(syms[0]).get("benchmark") or "XLF"
    bench_rets = None
    try:
        bdf, _ = provider_manager.get_history(bench_sym, start=horizon_to_start_date(req.horizon), interval="1d")
        if not bdf.empty:
            bs = bdf["Close"].copy()
            idx = pd.to_datetime(bs.index)
            if idx.tz is not None:
                idx = idx.tz_convert("UTC").tz_localize(None)
            bs.index = idx.normalize()
            bs = bs[~bs.index.duplicated(keep="last")].sort_index()
            bench_rets = compute_log_returns(bs)
    except Exception:
        bench_rets = None

    try:
        res = run_portfolio_optimization(
            returns=returns,
            method=req.method,
            rf_pct=rf_pct,
            min_weight=req.min_weight,
            max_weight=req.max_weight,
            max_country_weight=req.max_country_weight,
            country_map=bundle["country_map"],
            currency_map=bundle["currency_map"],
            bench_returns=bench_rets,
            bl_views_pct=req.bl_views_pct,
            seed=req.seed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    fx_breakdown = compute_fx_risk_breakdown(
        weights=res["weights"],
        local_returns=bundle["local_returns"],
        fx_returns=bundle["fx_returns"],
        currency_map=bundle["currency_map"],
        base_currency=req.base_currency,
    )

    stationarity = [run_stationarity_tests(returns[s], name=s) for s in returns.columns]

    return {
        **res,
        "horizon": req.horizon,
        "base_currency": req.base_currency.upper(),
        "use_fx_adjusted": req.use_fx_adjusted,
        "align_method": req.align_method,
        "benchmark": bench_sym,
        "fx_risk_breakdown": fx_breakdown,
        "stationarity": stationarity,
        "raw_counts": bundle["raw_counts"],
        "cache_times": bundle["cache_times"],
        "warnings": bundle["warnings"],
    }


@router.post("/ardl")
def api_ardl(req: ArdlRequest):
    dep = req.dependent.strip().upper()
    exogs = list(dict.fromkeys([e.strip().upper() for e in req.exogenous if e.strip() and e.strip().upper() != dep]))
    if not exogs:
        raise HTTPException(status_code=400, detail="Select at least 1 explanatory variable distinct from dependent bank.")

    start = horizon_to_start_date(req.horizon)
    series_map: Dict[str, pd.Series] = {}
    warnings: List[str] = []
    cache_times: Dict[str, Any] = {}

    for sym in [dep] + exogs:
        df, meta = provider_manager.get_history(sym, start=start, interval="1d")
        if df is None or df.empty:
            warnings.append(f"Excluded {sym}: no historical data returned.")
            continue
        series_map[sym] = df["Close"]
        cache_times[sym] = meta.get("cached_at")

    if dep not in series_map:
        raise HTTPException(status_code=404, detail=f"No price data available for dependent ticker {dep}.")

    aligned, align_warns, raw_counts = align_price_frames(series_map, method=req.align_method)
    warnings.extend(align_warns)
    valid_exogs = [c for c in exogs if c in aligned.columns]
    if not valid_exogs:
        raise HTTPException(status_code=400, detail="No explanatory variables had valid overlapping data.")

    try:
        res = run_ardl_analysis(
            df_levels=aligned,
            dependent_col=dep,
            exog_cols=valid_exogs,
            max_p=req.max_p,
            max_q=req.max_q,
            ic=req.ic,
            forecast_steps=req.forecast_steps,
            use_log_levels=req.use_log_levels,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        **res,
        "horizon": req.horizon,
        "align_method": req.align_method,
        "raw_counts": raw_counts,
        "cache_times": cache_times,
        "warnings": warnings,
    }


@router.post("/backtest")
def api_backtest(req: BacktestRequest):
    sym = req.symbol.strip().upper()
    meta = resolve_ticker_region(sym)
    start = horizon_to_start_date(req.horizon)
    df, fetch_meta = provider_manager.get_history(sym, start=start, interval="1d")
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No price data available for {sym}.")

    pair_close = None
    if req.strategy.lower() == "pairs_trading":
        if not req.pair_symbol:
            raise HTTPException(status_code=400, detail="Pairs trading requires pair_symbol.")
        pdf, _ = provider_manager.get_history(req.pair_symbol.strip().upper(), start=start, interval="1d")
        if pdf is None or pdf.empty:
            raise HTTPException(status_code=404, detail=f"No data for pair symbol {req.pair_symbol}.")
        pair_close = pdf["Close"]

    tx_bps = req.tx_cost_bps if req.tx_cost_bps is not None else float(meta.get("default_tx_cost_bps", 5.0))
    slip_bps = req.slippage_bps if req.slippage_bps is not None else float(meta.get("default_slippage_bps", 3.0))
    rf_pct = req.rf_pct if req.rf_pct is not None else float(meta.get("risk_free_rate_pct", 0.0))

    try:
        res = run_backtest(
            df=df,
            strategy=req.strategy,
            params=req.params,
            pair_close=pair_close,
            tx_cost_bps=tx_bps,
            slippage_bps=slip_bps,
            position_size=req.position_size,
            stop_loss_pct=req.stop_loss_pct,
            take_profit_pct=req.take_profit_pct,
            initial_capital=req.initial_capital,
            rf_pct=rf_pct,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        **res,
        "symbol": sym,
        "currency": meta.get("currency", "USD"),
        "region": meta.get("region"),
        "horizon": req.horizon,
        "cache_meta": fetch_meta,
        "stationarity": run_stationarity_tests(compute_log_returns(df["Close"]), name=f"{sym} log-ret"),
    }


@router.post("/backtest/optimize")
def api_backtest_optimize(req: BacktestRequest):
    sym = req.symbol.strip().upper()
    meta = resolve_ticker_region(sym)
    df, fetch_meta = provider_manager.get_history(sym, start=horizon_to_start_date(req.horizon), interval="1d")
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail=f"No price data available for {sym}.")
    tx_bps = req.tx_cost_bps if req.tx_cost_bps is not None else float(meta.get("default_tx_cost_bps", 5.0))
    slip_bps = req.slippage_bps if req.slippage_bps is not None else float(meta.get("default_slippage_bps", 3.0))
    try:
        res = optimize_backtest_params(df, req.strategy, tx_cost_bps=tx_bps, slippage_bps=slip_bps)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {**res, "symbol": sym, "horizon": req.horizon, "cache_meta": fetch_meta}
