"""BankQuant Terminal — Streamlit Cloud & Local Entrypoint."""
from __future__ import annotations

import streamlit as st

from bank_catalog import ALL_LABELS, to_symbol
from st_utils import (
    HORIZONS,
    SUPPORTED_BASE_CURRENCIES,
    apply_preset_callback,
    basket_labels,
    cached_demo_snapshot,
    cached_market_statuses,
    cached_presets,
    init_session_state,
)
from echarts_theme import install_echarts_dark_theme
from styles import apply_theme

st.set_page_config(
    page_title="BankQuant Terminal",
    page_icon=":material/account_balance:",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()  # forced dark theme + custom CSS (styles.py)
install_echarts_dark_theme()  # readable text/tooltips in every chart (echarts_theme.py)
init_session_state()


def _sync_basket_widgets() -> None:
    """Push st.session_state.basket into the sidebar basket widgets."""
    known, custom = basket_labels(st.session_state.basket)
    st.session_state["basket_pick"] = known
    st.session_state["basket_extra"] = ", ".join(custom)


def _on_preset(code: str, take: int = 4) -> None:
    apply_preset_callback(code, take)
    _sync_basket_widgets()


def _on_basket_change() -> None:
    """Rebuild the basket whenever the dropdown or the extra-ticker box changes."""
    syms = [to_symbol(lbl) for lbl in st.session_state.get("basket_pick", [])]
    extra = [s.strip().upper() for s in st.session_state.get("basket_extra", "").split(",") if s.strip()]
    syms += [s for s in extra if s not in syms]
    if syms:
        st.session_state.basket = syms
        if st.session_state.active_symbol not in syms:
            st.session_state.active_symbol = syms[0]


if "basket_pick" not in st.session_state:
    _sync_basket_widgets()

# Navigation across all quantitative modules (uses app_pages/, never legacy pages/)
pages = [
    st.Page(
        "app_pages/live_market.py",
        title="Live market",
        icon=":material/candlestick_chart:",
        help="Real-time/delayed quotes, candlesticks with SMA/EMA/Bollinger/RSI/MACD, and global bank watchlist.",
    ),
    st.Page(
        "app_pages/portfolio.py",
        title="Portfolio optimization",
        icon=":material/pie_chart:",
        help="8 portfolio optimizers, efficient frontier & CML, Monte Carlo fan chart, and FX-risk decomposition.",
    ),
    st.Page(
        "app_pages/ardl_engine.py",
        title="ARDL engine",
        icon=":material/trending_up:",
        help="Auto-lag ARDL, Pesaran bounds test, ECM, residual diagnostics, CUSUM stability, and forecasts.",
    ),
    st.Page(
        "app_pages/backtest.py",
        title="Algo backtesting",
        icon=":material/smart_toy:",
        help="8 trading strategies with strict t->t+1 execution, fees/slippage, heatmaps, and IS/OOS optimizer.",
    ),
    st.Page(
        "app_pages/ml_lab.py",
        title="ML & econometrics lab",
        icon=":material/psychology:",
        help="TimeSeriesSplit ML leaderboard, SHAP drivers, GARCH(1,1) volatility, VAR Granger & Johansen VECM.",
    ),
    st.Page(
        "app_pages/regime_stress.py",
        title="Regime, stress & fundamentals",
        icon=":material/shield:",
        help="HMM regimes, crisis replays, custom shocks, Bank Health Score, news sentiment, and confidence gauge.",
    ),
    st.Page(
        "app_pages/scenario_report.py",
        title="Multi-scenario & reports",
        icon=":material/description:",
        help="Side-by-side multi-horizon comparison, offline demo snapshot, and PDF/Excel/Cheat Sheet exports.",
    ),
    st.Page(
        "app_pages/paper_alerts.py",
        title="Paper trading & alerts",
        icon=":material/account_balance_wallet:",
        help="Virtual capital order execution against latest quotes plus automated price and change alerts.",
    ),
]

page = st.navigation(pages, position="sidebar")

# Shared global sidebar controls
with st.sidebar:
    st.caption("Global controls")
    presets = cached_presets()
    preset_codes = ["GLOBAL", "IN", "US", "GB", "EU", "JP"]
    with st.container(horizontal=True):
        for code in preset_codes[:3]:
            st.button(code, key=f"preset_{code}", width="stretch", on_click=_on_preset, args=(code, 4))
    with st.container(horizontal=True):
        for code in preset_codes[3:]:
            st.button(code, key=f"preset_{code}", width="stretch", on_click=_on_preset, args=(code, 4))

    st.multiselect(
        "Active bank basket (click and type a bank name)",
        options=ALL_LABELS,
        key="basket_pick",
        on_change=_on_basket_change,
        help="Pick banks from any country. Type part of a name (e.g. 'baroda', 'hsbc') or a country (e.g. 'india').",
    )
    st.text_input(
        "Other tickers not in the list (comma-separated)",
        key="basket_extra",
        on_change=_on_basket_change,
        placeholder="e.g. 1398.HK, BNP.PA",
        help="Any Yahoo Finance ticker worldwide.",
    )

    col_a, col_b = st.columns(2)
    with col_a:
        st.session_state.base_currency = st.selectbox(
            "Base currency",
            SUPPORTED_BASE_CURRENCIES,
            index=SUPPORTED_BASE_CURRENCIES.index(st.session_state.base_currency)
            if st.session_state.base_currency in SUPPORTED_BASE_CURRENCIES
            else 0,
        )
    with col_b:
        st.session_state.horizon = st.selectbox(
            "Horizon",
            HORIZONS,
            index=HORIZONS.index(st.session_state.horizon) if st.session_state.horizon in HORIZONS else 3,
        )

    st.session_state.align_method = st.segmented_control(
        "Calendar alignment",
        options=["inner", "ffill"],
        default=st.session_state.align_method,
        format_func=lambda v: "Inner join" if v == "inner" else "Forward fill",
    ) or "inner"
    st.session_state.use_fx_adjusted = st.toggle(
        "FX-adjusted returns",
        value=st.session_state.use_fx_adjusted,
        help="Convert non-base-currency bank returns using FX series.",
    )
    st.session_state.demo_mode = st.toggle(
        "Demo mode (offline snapshot)",
        value=st.session_state.demo_mode,
        help="Load bundled snapshot on Multi-scenario & reports page with zero network calls.",
    )

    st.divider()
    st.caption("Market status")
    for m in cached_market_statuses(("US", "IN", "GB", "EU", "JP")):
        dot = ":green[●]" if m["is_open"] else ":gray[●]"
        st.markdown(f"{dot} **{m['exchange']}** `{m['local_time'][:5]}` {'OPEN' if m['is_open'] else 'CLOSED'}")

    st.divider()
    st.caption(
        "For educational/research purposes only. Not investment advice. Data may be delayed or inaccurate."
    )

# Shared header rendered above every page
head_l, head_r = st.columns([4, 1], vertical_alignment="bottom")
with head_l:
    st.title(page.title, icon=page.icon)
with head_r:
    if st.session_state.demo_mode:
        snap = cached_demo_snapshot()
        st.badge(f"DEMO ({snap.get('snapshot_date') or 'offline'})", color="orange", icon=":material/database:")

page.run()
