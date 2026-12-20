"""Multi-scenario comparison, offline demo snapshot, PDF/Excel reports, and Cheat Sheet."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from st_utils import (
    build_scenario_excel,
    build_scenario_pdf,
    cached_basket,
    cached_cheat_sheet_pdf,
    cached_demo_snapshot,
    get_default_rf,
    horizon_to_start_date,
    provider_manager,
    resolve_ticker_region,
    run_ardl_analysis,
    run_backtest,
    run_ml_benchmark,
    run_portfolio_optimization,
)

basket = st.session_state.basket
col_cfg, col_dl = st.columns([3, 1], vertical_alignment="bottom")
with col_cfg:
    sel_horizons = st.pills(
        "Horizons to compare",
        ["6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y"],
        selection_mode="multi",
        default=["1Y", "5Y"],
    ) or ["1Y", "5Y"]
with col_dl:
    st.download_button(
        "Cheat sheet PDF",
        data=cached_cheat_sheet_pdf(),
        file_name="BankQuant_Methodology_Cheat_Sheet.pdf",
        mime="application/pdf",
        icon=":material/menu_book:",
        width="stretch",
    )

run_btn = st.button("Run multi-horizon comparison", type="primary", icon=":material/play_arrow:", disabled=len(basket) < 2)

result = None
if st.session_state.demo_mode and not run_btn:
    snap = cached_demo_snapshot()
    ex_key = st.segmented_control(
        "Offline demo snapshot",
        options=["cross_region", "india_banks"],
        default="cross_region",
        format_func=lambda k: "Global 4-bank (USD)" if k == "cross_region" else "India 4-bank (INR)",
    ) or "cross_region"
    result = (snap.get("examples") or {}).get(ex_key)
    if result:
        st.warning(f"Viewing bundled offline data dated `{snap.get('snapshot_date')}`.", title="DEMO DATA")

if run_btn:
    hdata = {}
    dep = basket[0]
    first_meta = resolve_ticker_region(dep)
    rf_pct = get_default_rf(dep)
    pb = st.progress(0, text="Starting multi-horizon scenario analysis...")
    for idx, h in enumerate(sel_horizons):
        pb.progress(int((idx / len(sel_horizons)) * 90), text=f"[{h}] Aligning data, optimizing portfolio, ARDL, backtest, ML...")
        entry = {"horizon": h, "warnings": []}
        try:
            bundle = cached_basket(tuple(basket), h, st.session_state.base_currency, st.session_state.align_method)
        except Exception as exc:
            entry["warnings"].append(f"Data load failed: {exc}")
            hdata[h] = entry
            continue
        rets = bundle["fx_adjusted_returns"] if st.session_state.use_fx_adjusted else bundle["local_returns"]
        try:
            entry["portfolio"] = run_portfolio_optimization(
                rets, method="max_sharpe", rf_pct=rf_pct,
                country_map=bundle["country_map"], currency_map=bundle["currency_map"],
                mc_sims=100, mc_days=120, seed=42,
            )
        except Exception as exc:
            entry["warnings"].append(f"Portfolio optimization failed: {exc}")
        exogs = [s for s in bundle["local_prices"].columns if s != dep][:3]
        if exogs:
            try:
                entry["ardl"] = run_ardl_analysis(bundle["local_prices"], dep, exogs, max_p=3, max_q=2)
            except Exception as exc:
                entry["ardl"] = {"error": str(exc)}
                entry["warnings"].append(f"ARDL failed: {exc}")
        try:
            dep_df, _ = provider_manager.get_history(dep, start=horizon_to_start_date(h), interval="1d")
            if dep_df is not None and not dep_df.empty:
                entry["backtest"] = run_backtest(
                    dep_df, "sma_crossover",
                    tx_cost_bps=float(first_meta.get("default_tx_cost_bps", 5.0)),
                    slippage_bps=float(first_meta.get("default_slippage_bps", 3.0)),
                    rf_pct=rf_pct,
                )
                entry["ml"] = run_ml_benchmark(dep_df, target_horizon=1, n_splits=4, seed=42)
        except Exception as exc:
            entry["warnings"].append(f"Backtest/ML failed: {exc}")
        hdata[h] = entry
    pb.progress(100, text="Completed!")
    result = {
        "symbols": basket,
        "dependent": dep,
        "horizons": sel_horizons,
        "base_currency": st.session_state.base_currency,
        "use_fx_adjusted": st.session_state.use_fx_adjusted,
        "align_method": st.session_state.align_method,
        "strategy": "sma_crossover",
        "seed": 42,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "executive_summary": f"Compared {len(basket)} banks ({', '.join(basket)}) across {', '.join(sel_horizons)} in {st.session_state.base_currency}.",
        "horizons_data": hdata,
    }
    st.session_state.scenario_res = result

if result is None:
    result = st.session_state.get("scenario_res")

if not result:
    st.info("Click **Run multi-horizon comparison** above, or toggle **Demo mode** in the sidebar to view the bundled offline snapshot.")
    st.stop()

st.success(result.get("executive_summary", ""), title="Executive summary")

# Download buttons
dl1, dl2 = st.columns(2)
with dl1:
    st.download_button(
        "Download full PDF report",
        data=build_scenario_pdf(result),
        file_name="BankQuant_Scenario_Report.pdf",
        mime="application/pdf",
        icon=":material/picture_as_pdf:",
        type="primary",
        width="stretch",
    )
with dl2:
    st.download_button(
        "Download Excel workbook (.xlsx)",
        data=build_scenario_excel(result),
        file_name="BankQuant_Scenario_Tables.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        icon=":material/table_view:",
        width="stretch",
    )

# ---------------------------------------------------------------------------
# Side-by-side comparison across horizons
# ---------------------------------------------------------------------------
hz = list(result["horizons"])
hdat = result["horizons_data"]


def _get(h, *path):
    """Safe nested lookup in the per-horizon result dict."""
    cur = hdat.get(h, {})
    for p in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    return cur


def _num(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


rows = []
for h in hz:
    lb = _get(h, "ml", "leaderboard") or []
    model_rows = [r for r in lb if not str(r.get("model", "")).startswith("Naive")]
    best = model_rows[0] if model_rows else None
    rows.append({
        "Horizon": h,
        "Obs": _get(h, "portfolio", "n_obs"),
        "Exp Return %": _num(_get(h, "portfolio", "metrics", "expected_return_pct")),
        "Volatility %": _num(_get(h, "portfolio", "metrics", "volatility_pct")),
        "Sharpe": _num(_get(h, "portfolio", "metrics", "sharpe")),
        "Max DD %": _num(_get(h, "portfolio", "metrics", "max_drawdown_pct")),
        "ARDL F-stat": _num(_get(h, "ardl", "bounds_test", "f_stat")),
        "ARDL ECT": _num(_get(h, "ardl", "bounds_test", "ect_coeff")),
        "Strategy Ret %": _num(_get(h, "backtest", "metrics", "total_return_pct")),
        "Buy&Hold Ret %": _num(_get(h, "backtest", "buy_and_hold", "total_return_pct")),
        "Strategy Sharpe": _num(_get(h, "backtest", "metrics", "sharpe")),
        "Best ML model": best.get("model") if best else None,
        "ML AUC": _num(best.get("roc_auc")) if best else None,
    })
cmp_df = pd.DataFrame(rows)

# Surface any per-horizon problems instead of silently showing empty cells
problems = [(h, w) for h in hz for w in (_get(h, "warnings") or [])]
if problems:
    with st.expander(f"{len(problems)} warning(s) while computing", icon=":material/warning:"):
        for h, w in problems:
            st.write(f"**{h}**: {w}")

st.subheader("1. Summary table: every horizon side by side")
st.dataframe(
    cmp_df,
    width="stretch",
    hide_index=True,
    column_config={
        "Exp Return %": st.column_config.NumberColumn(format="%.2f"),
        "Volatility %": st.column_config.NumberColumn(format="%.2f"),
        "Sharpe": st.column_config.NumberColumn(format="%.3f"),
        "Max DD %": st.column_config.NumberColumn(format="%.2f"),
        "ARDL F-stat": st.column_config.NumberColumn(format="%.2f"),
        "ARDL ECT": st.column_config.NumberColumn(format="%.3f"),
        "Strategy Ret %": st.column_config.NumberColumn(format="%.2f"),
        "Buy&Hold Ret %": st.column_config.NumberColumn(format="%.2f"),
        "Strategy Sharpe": st.column_config.NumberColumn(format="%.3f"),
        "ML AUC": st.column_config.NumberColumn(format="%.3f"),
    },
    alt="Multi-horizon quantitative comparison table across portfolio, ARDL, backtesting, and ML metrics",
)

# Portfolio risk / return by horizon
st.subheader("2. Portfolio: risk and return by horizon")
ch1, ch2 = st.columns(2)
with ch1:
    st.echarts_chart(
        {
            "title": {"text": "Expected return, volatility and max drawdown (%)", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": cmp_df[["Horizon", "Exp Return %", "Volatility %", "Max DD %"]]},
            "xAxis": {"type": "category", "name": "Horizon"},
            "yAxis": {"name": "%"},
            "series": [
                {"type": "bar", "name": "Exp Return %", "encode": {"x": "Horizon", "y": "Exp Return %"}, "itemStyle": {"color": "#00C48C"}},
                {"type": "bar", "name": "Volatility %", "encode": {"x": "Horizon", "y": "Volatility %"}, "itemStyle": {"color": "#3B82F6"}},
                {"type": "bar", "name": "Max DD %", "encode": {"x": "Horizon", "y": "Max DD %"}, "itemStyle": {"color": "#FF4D5E"}},
            ],
        },
        height=340,
        alt="Grouped bars of portfolio expected return, volatility and maximum drawdown for each horizon",
    )
with ch2:
    st.echarts_chart(
        {
            "title": {"text": "Portfolio Sharpe ratio vs strategy Sharpe", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": cmp_df[["Horizon", "Sharpe", "Strategy Sharpe"]]},
            "xAxis": {"type": "category", "name": "Horizon"},
            "yAxis": {"name": "Sharpe"},
            "series": [
                {"type": "line", "name": "Portfolio Sharpe", "encode": {"x": "Horizon", "y": "Sharpe"}, "itemStyle": {"color": "#8B5CF6"}, "symbolSize": 9},
                {"type": "line", "name": "SMA strategy Sharpe", "encode": {"x": "Horizon", "y": "Strategy Sharpe"}, "itemStyle": {"color": "#FFB020"}, "symbolSize": 9},
            ],
        },
        height=340,
        alt="Line chart comparing portfolio Sharpe ratio and SMA strategy Sharpe ratio across horizons",
    )

# Optimal weights per horizon
st.subheader("3. How the optimal portfolio changes with horizon")
w_data = {"Bank": result["symbols"]}
for h in hz:
    wm = _get(h, "portfolio", "weights") or {}
    w_data[h] = [round(float(wm.get(s, 0.0)) * 100, 2) for s in result["symbols"]]
w_df = pd.DataFrame(w_data)
wc1, wc2 = st.columns([1, 1.4])
with wc1:
    st.dataframe(
        w_df,
        width="stretch",
        hide_index=True,
        column_config={h: st.column_config.NumberColumn(f"{h} weight %", format="%.2f") for h in hz},
        alt="Optimal Max-Sharpe weights for each bank at each horizon",
    )
with wc2:
    st.echarts_chart(
        {
            "title": {"text": "Optimal weight shift across horizons (Max Sharpe %)", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": w_df},
            "xAxis": {"type": "category", "axisLabel": {"interval": 0, "rotate": 15}},
            "yAxis": {"name": "Weight %"},
            "series": [{"type": "bar", "name": h, "encode": {"x": "Bank", "y": h}} for h in hz],
        },
        height=340,
        alt="Grouped bar chart comparing optimal Max-Sharpe bank weights across selected horizons",
    )

# Algo trading vs buy and hold
st.subheader("4. Algo trading: SMA strategy vs buy-and-hold")
st.echarts_chart(
    {
        "title": {"text": f"Total return % for {result.get('dependent', '')}", "left": 0},
        "legend": {"top": 24},
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": cmp_df[["Horizon", "Strategy Ret %", "Buy&Hold Ret %"]]},
        "xAxis": {"type": "category", "name": "Horizon"},
        "yAxis": {"name": "Total return %"},
        "series": [
            {"type": "bar", "name": "SMA strategy", "encode": {"x": "Horizon", "y": "Strategy Ret %"}, "itemStyle": {"color": "#3B82F6"}},
            {"type": "bar", "name": "Buy & hold", "encode": {"x": "Horizon", "y": "Buy&Hold Ret %"}, "itemStyle": {"color": "#8FA3BF"}},
        ],
    },
    height=320,
    alt="Bar chart comparing SMA crossover strategy total return with buy-and-hold across horizons",
)

# ARDL coefficient stability
st.subheader("5. ARDL: long-run coefficient stability across horizons")
ardl_rows = {}
for h in hz:
    for r in (_get(h, "ardl", "long_run_coefficients") or []):
        ardl_rows.setdefault(r["variable"], {"Variable": r["variable"]})[h] = _num(r.get("coefficient"))
if ardl_rows:
    ardl_df = pd.DataFrame(list(ardl_rows.values()))
    for h in hz:
        if h not in ardl_df.columns:
            ardl_df[h] = None
    st.dataframe(
        ardl_df[["Variable"] + hz],
        width="stretch",
        hide_index=True,
        column_config={h: st.column_config.NumberColumn(f"{h}", format="%.4f") for h in hz},
        alt="Long-run ARDL coefficients for each explanatory bank at each horizon",
    )
    st.echarts_chart(
        {
            "title": {"text": f"Long-run effect on {result.get('dependent', '')} by horizon", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": ardl_df[["Variable"] + hz]},
            "xAxis": {"type": "category"},
            "yAxis": {"name": "Coefficient"},
            "series": [{"type": "bar", "name": h, "encode": {"x": "Variable", "y": h}} for h in hz],
        },
        height=320,
        alt="Grouped bars of ARDL long-run coefficients across horizons showing stability",
    )
else:
    st.info("ARDL coefficients are unavailable for these horizons (needs at least 2 banks and enough observations).")

# ML models
st.subheader("6. ML models: best classifier per horizon vs naive baseline")
ml_rows = []
for h in hz:
    for r in (_get(h, "ml", "leaderboard") or []):
        ml_rows.append({
            "Horizon": h,
            "Model": r.get("model"),
            "Accuracy %": _num(r.get("accuracy_pct")),
            "F1 %": _num(r.get("f1_pct")),
            "ROC-AUC": _num(r.get("roc_auc")),
        })
if ml_rows:
    st.dataframe(
        pd.DataFrame(ml_rows),
        width="stretch",
        hide_index=True,
        column_config={
            "Accuracy %": st.column_config.NumberColumn(format="%.2f"),
            "F1 %": st.column_config.NumberColumn(format="%.2f"),
            "ROC-AUC": st.column_config.NumberColumn(format="%.3f"),
        },
        alt="Machine learning leaderboard for every horizon including the naive baseline",
    )
    st.caption("ROC-AUC of 0.50 means no better than a coin flip. Anything close to 0.50 has no real predictive edge.")
else:
    st.info("ML results are unavailable for these horizons.")
