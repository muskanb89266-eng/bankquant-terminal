"""Shared Streamlit helpers bridging the UI directly to BankQuant's quant backend modules."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from bank_catalog import (
    ALL_LABELS,
    label_for,
    labels_for_region,
    to_symbol,
)
from app.api.routes_horizon import load_aligned_basket
from app.config import settings
from app.models.ardl import run_ardl_analysis
from app.models.backtest import optimize_backtest_params, run_backtest
from app.models.confidence import compute_confidence_meter
from app.models.explain import explain_latest_prediction
from app.models.fundamentals import (
    BANK_FUNDAMENTAL_KEYS,
    get_enriched_fundamentals,
    save_manual_fundamentals,
)
from app.models.ml_models import (
    run_garch_forecast,
    run_ml_benchmark,
    run_var_vecm_analysis,
)
from app.models.portfolio import run_portfolio_optimization
from app.models.regime import detect_market_regimes
from app.models.sentiment import fetch_bank_sentiment
from app.models.stationarity import compute_log_returns, run_stationarity_tests
from app.models.stress import apply_custom_shock, replay_historical_crises
from app.models.technicals import compute_indicators
from app.services.calendar_service import align_price_frames
from app.services.currency_service import (
    SUPPORTED_BASE_CURRENCIES,
    compute_fx_risk_breakdown,
)
from app.services.providers.manager import horizon_to_start_date, provider_manager
from app.services.region_registry import (
    get_all_market_statuses,
    get_region,
    list_presets,
    list_regions,
    resolve_ticker_region,
)
from app.services.report_service import (
    build_cheat_sheet_pdf,
    build_scenario_excel,
    build_scenario_pdf,
)


HORIZONS = ["1M", "1Q", "6M", "1Y", "2Y", "3Y", "4Y", "5Y", "6Y", "7Y", "8Y", "9Y", "10Y"]
DEFAULT_BASKET = ["HDFCBANK.NS", "JPM", "HSBA.L", "8306.T"]


@st.cache_data(ttl=3600, max_entries=16)
def cached_regions() -> List[Dict[str, Any]]:
    return list_regions()


@st.cache_data(ttl=3600, max_entries=16)
def cached_presets() -> List[Dict[str, Any]]:
    return list_presets()


@st.cache_data(ttl=120, max_entries=16)
def cached_market_statuses(codes: tuple[str, ...]) -> List[Dict[str, Any]]:
    return get_all_market_statuses(list(codes))


@st.cache_data(ttl=300, max_entries=128)
def cached_quote(symbol: str, refresh_token: int = 0) -> Dict[str, Any]:
    return provider_manager.get_quote(symbol, force_refresh=(refresh_token > 0))


@st.cache_data(ttl=1800, max_entries=128)
def cached_ohlcv(symbol: str, interval: str = "1d", horizon: str = "1Y") -> tuple[pd.DataFrame, Dict[str, Any]]:
    period = None
    start = None
    if interval in ("5m", "15m", "30m"):
        period = "1mo"
    elif interval in ("1h", "60m"):
        period = "3mo"
    else:
        start = horizon_to_start_date(horizon)
    df, meta = provider_manager.get_history(symbol, start=start, interval=interval, period=period)
    if df is not None and not df.empty:
        df = compute_indicators(df)
    return df, meta


@st.cache_data(ttl=1800, max_entries=64)
def cached_basket(
    symbols: tuple[str, ...], horizon: str, base_currency: str, align_method: str
) -> Dict[str, Any]:
    return load_aligned_basket(list(symbols), horizon, base_currency, align_method)


@st.cache_data(ttl=3600, max_entries=128)
def cached_fundamentals(symbols: tuple[str, ...]) -> List[Dict[str, Any]]:
    return [get_enriched_fundamentals(s) for s in symbols]


@st.cache_data(ttl=1800, max_entries=64)
def cached_sentiment(symbol: str) -> Dict[str, Any]:
    return fetch_bank_sentiment(symbol)


@st.cache_data(ttl=3600, max_entries=4)
def cached_demo_snapshot() -> Dict[str, Any]:
    if settings.demo_snapshot_file.exists():
        try:
            return json.loads(settings.demo_snapshot_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"snapshot_date": None, "status": "unavailable", "examples": {}}


@st.cache_data(ttl=86400, max_entries=4)
def cached_cheat_sheet_pdf() -> bytes:
    return build_cheat_sheet_pdf()


def get_default_rf(symbol: str) -> float:
    reg_code = resolve_ticker_region(symbol).get("region", "US")
    reg = get_region(reg_code) or {}
    return float(reg.get("risk_free_rate", {}).get("default_pct", 4.3))


def init_session_state() -> None:
    if "basket" not in st.session_state:
        st.session_state.basket = list(DEFAULT_BASKET)
    if "active_symbol" not in st.session_state:
        st.session_state.active_symbol = "JPM"
    if "base_currency" not in st.session_state:
        st.session_state.base_currency = "USD"
    if "horizon" not in st.session_state:
        st.session_state.horizon = "1Y"
    if "align_method" not in st.session_state:
        st.session_state.align_method = "inner"
    if "use_fx_adjusted" not in st.session_state:
        st.session_state.use_fx_adjusted = True
    if "demo_mode" not in st.session_state:
        st.session_state.demo_mode = False
    if "paper_state" not in st.session_state:
        st.session_state.paper_state = {
            "cash": 100000.0,
            "initial_capital": 100000.0,
            "positions": {},
            "trades": [],
            "equity_history": [{"time": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S"), "equity": 100000.0}],
        }
    if "alerts" not in st.session_state:
        st.session_state.alerts = []


def apply_preset_callback(preset_code: str, take: int = 4) -> None:
    presets = cached_presets()
    p = next((x for x in presets if x["code"] == preset_code), None)
    if not p:
        return
    syms = [t["symbol"] for t in p.get("tickers", [])[:take]]
    if syms:
        st.session_state.basket = syms
        st.session_state.active_symbol = syms[0]
    ccy_map = {"IN": "INR", "GB": "GBP", "EU": "EUR", "JP": "JPY", "US": "USD", "GLOBAL": "USD"}
    if preset_code in ccy_map:
        st.session_state.base_currency = ccy_map[preset_code]


def bank_picker(
    label: str,
    default_symbol: str,
    key: str,
    region: str | None = None,
    help: str | None = None,
) -> str:
    """Searchable bank dropdown. Returns a ticker symbol.

    Click the box and type part of a bank name (e.g. "baroda", "barclays") or a
    country (e.g. "india"). Anything not in the catalog can still be typed and
    confirmed with Enter, so every Yahoo Finance ticker keeps working.
    """
    options = labels_for_region(region) if region else ALL_LABELS
    options = list(options)
    current = label_for(default_symbol)
    if current not in options:  # custom ticker or one outside the chosen region
        options = [current] + options
    value = st.selectbox(
        label,
        options,
        index=options.index(current),
        key=f"{key}__{current}",  # new key when the default changes, so presets/other pages refresh it
        accept_new_options=True,
        placeholder="Type a bank name or ticker...",
        help=help or "Type a bank name, country or ticker. Press Enter to use a custom ticker.",
    )
    return to_symbol(value)


def basket_labels(symbols: List[str]) -> tuple[List[str], List[str]]:
    """Split a basket into (catalog labels, custom tickers not in the catalog)."""
    known, custom = [], []
    for s in symbols:
        lab = label_for(s)
        (known if lab in ALL_LABELS else custom).append(lab if lab in ALL_LABELS else s)
    return known, custom
