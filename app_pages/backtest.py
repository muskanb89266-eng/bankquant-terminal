"""Algorithmic trading & backtesting page: strict t->t+1 execution, costs/SL/TP, optimizer."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from st_utils import (
    horizon_to_start_date,
    optimize_backtest_params,
    provider_manager,
    resolve_ticker_region,
    run_backtest,
)

STRATEGIES = {
    "sma_crossover": "SMA crossover",
    "ema_crossover": "EMA crossover",
    "rsi_mean_reversion": "RSI mean-reversion",
    "macd": "MACD crossover",
    "bollinger_breakout": "Bollinger breakout",
    "momentum": "Momentum",
    "pairs_trading": "Pairs trading (z-score)",
    "ml_signal": "ML signal (walk-forward)",
}

with st.form("bt_form"):
    c1, c2, c3, c4, c5, c6 = st.columns([1.2, 1.8, 1.2, 0.9, 0.9, 1], vertical_alignment="bottom")
    with c1:
        sym = st.text_input("Bank ticker", value=st.session_state.active_symbol).strip().upper()
    with c2:
        strat = st.selectbox("Strategy", list(STRATEGIES.keys()), format_func=lambda k: STRATEGIES[k])
    with c3:
        pair_sym = st.text_input("Pair (pairs only)", value=st.session_state.basket[1] if len(st.session_state.basket) > 1 else "BAC").strip().upper()
    with c4:
        tx_bps = st.number_input("Fee bps", value=5.0, min_value=0.0, step=1.0)
    with c5:
        slip_bps = st.number_input("Slip bps", value=3.0, min_value=0.0, step=1.0)
    with c6:
        run_bt = st.form_submit_button("Run backtest", type="primary", width="stretch")

if run_bt or "bt_res" not in st.session_state:
    with st.spinner(f"Backtesting {STRATEGIES[strat]} on {sym} (strict t → t+1)..."):
        try:
            df, _ = provider_manager.get_history(sym, start=horizon_to_start_date(st.session_state.horizon), interval="1d")
            pair_close = None
            if strat == "pairs_trading":
                pdf, _ = provider_manager.get_history(pair_sym, start=horizon_to_start_date(st.session_state.horizon), interval="1d")
                pair_close = pdf["Close"]
            meta = resolve_ticker_region(sym)
            res = run_backtest(
                df,
                strategy=strat,
                pair_close=pair_close,
                tx_cost_bps=tx_bps,
                slippage_bps=slip_bps,
                rf_pct=float(meta.get("risk_free_rate_pct", 0.0)),
            )
            st.session_state.bt_res = {"res": res, "df": df, "sym": sym, "strat": strat, "tx": tx_bps, "slip": slip_bps}
        except Exception as exc:
            st.error(f"Backtest failed: {exc}", icon=":material/error:")
            st.stop()

bt = st.session_state["bt_res"]["res"]
m, bh = bt["metrics"], bt["buy_and_hold"]
st.caption(f"No look-ahead bias verified (`t → t+1`) · `n = {bt['n_obs']}` bars ({bt['start_date']} to {bt['end_date']})")

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Total return", f"{m['total_return_pct']:+.2f}%", delta=f"B&H {bh['total_return_pct']:+.2f}%", delta_color="off", border=True)
k2.metric("CAGR", f"{m['cagr_pct']:+.2f}%", border=True)
k3.metric("Sharpe", f"{m['sharpe']:.2f}", delta=f"OOS {bt['walk_forward']['out_of_sample']['sharpe']:.2f}", delta_color="off", border=True)
k4.metric("Max drawdown", f"{m['max_drawdown_pct']:.2f}%", border=True)
k5.metric("Win rate", f"{m['win_rate_pct']:.1f}%", delta=f"PF {m['profit_factor']}", delta_color="off", border=True)
k6.metric("Trades", str(m["trade_count"]), border=True)

eq_df = pd.DataFrame(bt["equity_curve"])
c1, c2 = st.columns(2)
with c1:
    st.echarts_chart(
        {
            "title": {"text": "Equity curve vs buy & hold", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": eq_df},
            "xAxis": {"type": "category"},
            "yAxis": {"scale": True},
            "series": [
                {"type": "line", "name": "Strategy", "showSymbol": False, "encode": {"x": "dates", "y": "strategy"}},
                {"type": "line", "name": "Buy & hold", "showSymbol": False, "lineStyle": {"type": "dashed"}, "encode": {"x": "dates", "y": "buy_and_hold"}},
            ],
        },
        height=320,
        alt="Backtest equity curve comparing strategy performance against buy-and-hold benchmark",
    )
with c2:
    st.echarts_chart(
        {
            "title": {"text": "Underwater drawdown (%)", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": eq_df},
            "xAxis": {"type": "category"},
            "yAxis": {},
            "series": [
                {"type": "line", "name": "Strategy DD %", "showSymbol": False, "areaStyle": {"opacity": 0.25}, "encode": {"x": "dates", "y": "drawdown_pct"}},
                {"type": "line", "name": "B&H DD %", "showSymbol": False, "lineStyle": {"type": "dotted"}, "encode": {"x": "dates", "y": "bh_drawdown_pct"}},
            ],
        },
        height=320,
        alt="Underwater drawdown curve comparing strategy and buy-and-hold peak-to-trough declines",
    )

mr = bt.get("monthly_returns", {})
if mr.get("years"):
    hm = []
    for yi, y_vals in enumerate(mr["matrix"]):
        for mi, val in enumerate(y_vals):
            if val is not None:
                hm.append([mi, yi, round(float(val), 1)])
    st.echarts_chart(
        {
            "title": {"text": "Monthly returns heatmap (%)", "left": 0},
            "tooltip": {"position": "top"},
            "xAxis": {"type": "category", "data": mr["months"]},
            "yAxis": {"type": "category", "data": [str(y) for y in mr["years"]]},
            "visualMap": {"min": -15, "max": 15, "orient": "horizontal", "left": "center", "bottom": 0},
            "series": [{"type": "heatmap", "data": hm, "label": {"show": True}}],
        },
        height=240,
        alt="Calendar heatmap of monthly compounded strategy returns",
    )

if st.button("Run IS/OOS parameter optimizer", icon=":material/auto_fix_high:", disabled=strat in ("pairs_trading", "ml_signal")):
    with st.spinner("Grid searching first 70% (IS) and testing on final 30% (OOS)..."):
        st_b = st.session_state["bt_res"]
        opt = optimize_backtest_params(st_b["df"], st_b["strat"], tx_cost_bps=st_b["tx"], slippage_bps=st_b["slip"])
        if opt["overfit_warning"]:
            st.warning(opt["message"], title="Overfitting risk detected")
        else:
            st.success(opt["message"], title="Optimizer summary")
        st.dataframe(pd.DataFrame(opt["results"]), width="stretch", hide_index=True, alt="Parameter optimization results comparing in-sample and out-of-sample Sharpe ratios")

st.subheader("Trade log")
st.dataframe(pd.DataFrame(bt["trades"]), width="stretch", hide_index=True, alt="Individual backtest trades with entry/exit dates, prices, and net returns")
