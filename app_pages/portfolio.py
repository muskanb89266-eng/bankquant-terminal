"""Portfolio optimization page: 8 methods, efficient frontier, Monte Carlo, FX-risk breakdown."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from st_utils import (
    cached_basket,
    compute_fx_risk_breakdown,
    get_default_rf,
    run_portfolio_optimization,
)

METHODS = {
    "max_sharpe": "Max Sharpe",
    "min_variance": "Min variance",
    "hrp": "Hierarchical risk parity (HRP)",
    "risk_parity": "Risk parity",
    "black_litterman": "Black-Litterman",
    "cvar": "CVaR (95%)",
    "mvo": "Mean-variance (MVO)",
    "equal_weight": "Equal weight",
}

basket = st.session_state.basket
if len(basket) < 2:
    st.warning("Add at least 2 bank tickers in the sidebar basket to run portfolio optimization.")
    st.stop()

with st.form("portfolio_form"):
    c1, c2, c3, c4, c5 = st.columns([1.8, 1, 1, 1, 1], vertical_alignment="bottom")
    with c1:
        method = st.selectbox("Method", list(METHODS.keys()), format_func=lambda k: METHODS[k])
    with c2:
        rf_pct = st.number_input("Risk-free %", value=get_default_rf(basket[0]), step=0.1, format="%.2f")
    with c3:
        min_w = st.number_input("Min weight %", value=0.0, min_value=0.0, max_value=45.0, step=1.0)
    with c4:
        max_w = st.number_input("Max weight %", value=100.0, min_value=10.0, max_value=100.0, step=5.0)
    with c5:
        submitted = st.form_submit_button("Optimize", type="primary", width="stretch")

if submitted or "pf_result" not in st.session_state:
    with st.spinner("Aligning prices, fetching FX series, and running 8 portfolio optimizers..."):
        try:
            bundle = cached_basket(
                tuple(basket),
                st.session_state.horizon,
                st.session_state.base_currency,
                st.session_state.align_method,
            )
            rets = bundle["fx_adjusted_returns"] if st.session_state.use_fx_adjusted else bundle["local_returns"]
            res = run_portfolio_optimization(
                returns=rets,
                method=method,
                rf_pct=rf_pct,
                min_weight=min_w / 100.0,
                max_weight=max_w / 100.0,
                country_map=bundle["country_map"],
                currency_map=bundle["currency_map"],
                mc_sims=250,
                mc_days=252,
                seed=42,
            )
            fx_bd = compute_fx_risk_breakdown(
                weights=res["weights"],
                local_returns=bundle["local_returns"],
                fx_returns=bundle["fx_returns"],
                currency_map=bundle["currency_map"],
                base_currency=st.session_state.base_currency,
            )
            st.session_state.pf_result = {"res": res, "fx_bd": fx_bd, "warnings": bundle["warnings"]}
        except Exception as exc:
            st.error(f"Optimization failed: {exc}", icon=":material/error:")
            st.stop()

payload = st.session_state.get("pf_result")
if not payload:
    st.stop()

res = payload["res"]
fx_bd = payload["fx_bd"]
m = res["metrics"]

if payload["warnings"]:
    st.warning(" | ".join(payload["warnings"]), title="Calendar / FX alignment note")

st.caption(
    f"Window: `{res['start_date']}` to `{res['end_date']}` (`n = {res['n_obs']}` obs) · "
    f"Base currency: `{st.session_state.base_currency}` "
    f"({'FX-adjusted' if st.session_state.use_fx_adjusted else 'local currency'})"
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Expected return", f"{m['expected_return_pct']:+.2f}%", border=True)
k2.metric("Volatility (ann.)", f"{m['volatility_pct']:.2f}%", border=True)
k3.metric("Sharpe ratio", f"{m['sharpe']:.3f}", border=True)
k4.metric("Sortino ratio", f"{m['sortino']:.3f}", border=True)
k5.metric("Max drawdown", f"{m['max_drawdown_pct']:.2f}%", border=True)
k6.metric("VaR / CVaR (95%)", f"{m['var_95_daily_pct']:.2f}%", delta=f"CVaR {m['cvar_95_daily_pct']:.2f}%", delta_color="off", border=True)

c_left, c_right = st.columns(2)
with c_left:
    cloud = res["efficient_frontier"]["cloud"]
    cloud_df = pd.DataFrame({
        "vol": cloud["vol_pct"],
        "ret": cloud["ret_pct"],
        "sharpe": cloud["sharpe"],
    })
    curve_df = pd.DataFrame({
        "vol": res["efficient_frontier"]["curve"]["vol_pct"],
        "ret": res["efficient_frontier"]["curve"]["ret_pct"],
    })
    sel_df = pd.DataFrame({"vol": [m["volatility_pct"]], "ret": [m["expected_return_pct"]]})
    st.echarts_chart(
        {
            "title": {"text": "Efficient frontier & selected portfolio", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "item"},
            "dataset": [
                {"source": cloud_df},
                {"source": curve_df},
                {"source": sel_df},
            ],
            "xAxis": {"type": "value", "name": "Vol (%)", "scale": True},
            "yAxis": {"type": "value", "name": "Ret (%)", "scale": True},
            "series": [
                {"type": "scatter", "name": "Feasible cloud", "datasetIndex": 0, "symbolSize": 4, "encode": {"x": "vol", "y": "ret"}},
                {"type": "line", "name": "Frontier", "datasetIndex": 1, "showSymbol": False, "encode": {"x": "vol", "y": "ret"}},
                {"type": "scatter", "name": METHODS.get(res["selected_method"], res["selected_method"]), "datasetIndex": 2, "symbolSize": 14, "symbol": "diamond", "encode": {"x": "vol", "y": "ret"}},
            ],
        },
        height=350,
        alt="Efficient frontier scatter plot showing feasible portfolios, efficient curve, and selected optimal allocation",
    )

with c_right:
    w_rows = [{"name": k, "value": round(v * 100, 2)} for k, v in res["weights"].items() if v > 0.001]
    st.echarts_chart(
        {
            "title": {"text": f"Optimal weights — {METHODS.get(res['selected_method'], res['selected_method'])}", "left": 0},
            "tooltip": {"trigger": "item", "formatter": "{b}: {c}%"},
            "legend": {"bottom": 0},
            "series": [
                {
                    "type": "pie",
                    "radius": ["45%", "70%"],
                    "label": {"formatter": "{b}: {d}%"},
                    "data": w_rows,
                }
            ],
        },
        height=350,
        alt="Donut chart of optimal bank portfolio weights summing to 100 percent",
    )

c_l2, c_r2 = st.columns(2)
with c_l2:
    cum_df = pd.DataFrame({
        "date": res["cumulative_curve"]["dates"],
        "Selected": res["cumulative_curve"]["selected"],
        "EqualWeight": res["cumulative_curve"]["equal_weight"],
    })
    st.echarts_chart(
        {
            "title": {"text": "Cumulative wealth (start = 100)", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": cum_df},
            "xAxis": {"type": "category"},
            "yAxis": {"scale": True},
            "series": [
                {"type": "line", "name": "Selected portfolio", "showSymbol": False, "encode": {"x": "date", "y": "Selected"}},
                {"type": "line", "name": "Equal weight", "showSymbol": False, "lineStyle": {"type": "dashed"}, "encode": {"x": "date", "y": "EqualWeight"}},
            ],
        },
        height=310,
        alt="Cumulative wealth comparison between the selected optimized portfolio and equal-weight benchmark",
    )

with c_r2:
    mc = res["monte_carlo"]
    mc_df = pd.DataFrame({
        "day": [str(d) for d in mc["days"]],
        "p5": mc["p5"],
        "p50": mc["p50"],
        "p95": mc["p95"],
        "band": [round(hi - lo, 2) for lo, hi in zip(mc["p5"], mc["p95"])],
    })
    st.echarts_chart(
        {
            "title": {"text": f"Monte Carlo fan (P loss: {mc['prob_loss_pct']}%)", "left": 0},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": mc_df},
            "xAxis": {"type": "category", "name": "Day"},
            "yAxis": {"scale": True},
            "series": [
                {"type": "line", "name": "5-95% band", "stack": "b", "stackStrategy": "all", "showSymbol": False, "lineStyle": {"width": 0}, "encode": {"x": "day", "y": "p5"}},
                {"type": "line", "name": "5-95% band", "stack": "b", "stackStrategy": "all", "showSymbol": False, "lineStyle": {"width": 0}, "areaStyle": {"opacity": 0.2}, "encode": {"x": "day", "y": "band"}},
                {"type": "line", "name": "Median (P50)", "showSymbol": False, "encode": {"x": "day", "y": "p50"}},
            ],
        },
        height=310,
        alt="Monte Carlo fan chart showing median path and 5th to 95th percentile confidence band over 252 trading days",
    )

c_l3, c_r3 = st.columns(2)
with c_l3:
    corr_syms = res["correlation"]["symbols"]
    mat = res["correlation"]["matrix"]
    hm_data = [[j, i, round(float(mat[i][j]), 2)] for i in range(len(corr_syms)) for j in range(len(corr_syms))]
    st.echarts_chart(
        {
            "title": {"text": "Pairwise correlation heatmap", "left": 0},
            "tooltip": {"position": "top"},
            "grid": {"left": 100, "bottom": 50, "top": 40, "right": 20},
            "xAxis": {"type": "category", "data": corr_syms},
            "yAxis": {"type": "category", "data": corr_syms},
            "visualMap": {"min": -1, "max": 1, "orient": "horizontal", "left": "center", "bottom": 0},
            "series": [{"type": "heatmap", "data": hm_data, "label": {"show": True}}],
        },
        height=320,
        alt="Correlation heatmap across selected banks",
    )

with c_r3:
    fx_shares = fx_bd["variance_share_pct"]
    fx_df = pd.DataFrame({
        "Component": ["Local equity", "FX translation", "Equity-FX cov"],
        "SharePct": [fx_shares["equity_local"], fx_shares["fx_translation"], fx_shares["equity_fx_covariance"]],
    })
    st.echarts_chart(
        {
            "title": {"text": f"FX risk variance breakdown ({fx_bd['base_currency']})", "left": 0},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": fx_df},
            "xAxis": {"type": "category"},
            "yAxis": {"name": "% of var"},
            "series": [{"type": "bar", "name": "Variance share %", "encode": {"x": "Component", "y": "SharePct"}, "label": {"show": True, "position": "top"}}],
        },
        height=320,
        alt="Bar chart decomposing portfolio variance into local equity, FX translation, and equity-FX covariance",
    )

st.subheader("Asset metrics & weights")
st.dataframe(pd.DataFrame(res["asset_stats"]), width="stretch", hide_index=True, alt="Individual bank return, risk, Sharpe, drawdown, VaR, and optimal weight table")

st.subheader("All 8 optimization methods comparison")
comp_rows = [{"Method": METHODS.get(k, k), **v["metrics"]} for k, v in res["comparison"].items()]
st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True, alt="Side-by-side performance comparison of all eight portfolio optimization methods")
