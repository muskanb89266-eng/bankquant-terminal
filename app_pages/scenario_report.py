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
        bundle = cached_basket(tuple(basket), h, st.session_state.base_currency, st.session_state.align_method)
        rets = bundle["fx_adjusted_returns"] if st.session_state.use_fx_adjusted else bundle["local_returns"]
        entry = {"horizon": h}
        entry["portfolio"] = run_portfolio_optimization(
            rets, method="max_sharpe", rf_pct=rf_pct,
            country_map=bundle["country_map"], currency_map=bundle["currency_map"],
            mc_sims=100, mc_days=120, seed=42,
        )
        exogs = [s for s in bundle["local_prices"].columns if s != dep][:3]
        if exogs:
            try:
                entry["ardl"] = run_ardl_analysis(bundle["local_prices"], dep, exogs, max_p=3, max_q=2)
            except Exception as exc:
                entry["ardl"] = {"error": str(exc)}
        dep_df, _ = provider_manager.get_history(dep, start=horizon_to_start_date(h), interval="1d")
        if dep_df is not None and not dep_df.empty:
            entry["backtest"] = run_backtest(
                dep_df, "sma_crossover",
                tx_cost_bps=float(first_meta.get("default_tx_cost_bps", 5.0)),
                slippage_bps=float(first_meta.get("default_slippage_bps", 3.0)),
                rf_pct=rf_pct,
            )
            entry["ml"] = run_ml_benchmark(dep_df, target_horizon=1, n_splits=4, seed=42)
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

# Side-by-side summary table
comp_rows = []
for h in result["horizons"]:
    hd = result["horizons_data"].get(h, {})
    pm = (hd.get("portfolio") or {}).get("metrics") or {}
    ab = (hd.get("ardl") or {}).get("bounds_test") or {}
    bm = (hd.get("backtest") or {}).get("metrics") or {}
    lb = (hd.get("ml") or {}).get("leaderboard") or []
    comp_rows.append({
        "Horizon": h,
        "Obs": (hd.get("portfolio") or {}).get("n_obs"),
        "Exp Ret %": pm.get("expected_return_pct"),
        "Vol %": pm.get("volatility_pct"),
        "Sharpe": pm.get("sharpe"),
        "Max DD %": pm.get("max_drawdown_pct"),
        "ARDL F-Stat": ab.get("f_stat"),
        "ARDL ECT": ab.get("ect_coeff"),
        "BT Ret %": bm.get("total_return_pct"),
        "ML Best AUC": lb[0].get("roc_auc") if lb else None,
    })
st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True, alt="Multi-horizon quantitative comparison table across portfolio, ARDL, backtesting, and ML metrics")

# Weight drift grouped bar chart
w_data = {"Symbol": result["symbols"]}
for h in result["horizons"]:
    wm = ((result["horizons_data"].get(h, {}).get("portfolio") or {}).get("weights") or {})
    w_data[h] = [round(float(wm.get(s, 0.0)) * 100, 2) for s in result["symbols"]]
st.echarts_chart(
    {
        "title": {"text": "Optimal weight shift across horizons (Max Sharpe %)", "left": 0},
        "legend": {"top": 24},
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": pd.DataFrame(w_data)},
        "xAxis": {"type": "category"},
        "yAxis": {"name": "Weight %"},
        "series": [{"type": "bar", "name": h, "encode": {"x": "Symbol", "y": h}} for h in result["horizons"]],
    },
    height=330,
    alt="Grouped bar chart comparing optimal Max-Sharpe bank weights across selected horizons",
)
