"""ARDL econometric engine page: auto-lag AIC/BIC, Pesaran bounds, ECM, diagnostics, forecast."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from st_utils import (
    align_price_frames,
    cached_regions,
    horizon_to_start_date,
    provider_manager,
    run_ardl_analysis,
)

basket = st.session_state.basket
regions = cached_regions()

with st.form("ardl_form"):
    c1, c2, c3, c4, c5 = st.columns([1.4, 2.4, 0.8, 0.8, 1], vertical_alignment="bottom")
    with c1:
        dep = st.text_input("Dependent bank", value=st.session_state.active_symbol or basket[0]).strip().upper()
    with c2:
        exog_str = st.text_input("Exogenous vars (comma-separated)", value="XLF, ^TNX, ^VIX, CL=F")
    with c3:
        ic = st.selectbox("IC", ["aic", "bic"], format_func=str.upper)
    with c4:
        fc_steps = st.number_input("Forecast d", value=10, min_value=3, max_value=30)
    with c5:
        run_btn = st.form_submit_button("Estimate ARDL", type="primary", width="stretch")

if run_btn:
    exogs = [s.strip().upper() for s in exog_str.split(",") if s.strip() and s.strip().upper() != dep]
    if not exogs:
        st.warning("Provide at least one explanatory variable distinct from the dependent bank.")
        st.stop()
    with st.spinner("Downloading macro series and estimating ARDL(p, q)..."):
        try:
            start = horizon_to_start_date(st.session_state.horizon)
            s_map = {}
            for sym in [dep] + exogs:
                df, _ = provider_manager.get_history(sym, start=start, interval="1d")
                if df is not None and not df.empty:
                    s_map[sym] = df["Close"]
            aligned, warns, _ = align_price_frames(s_map, method=st.session_state.align_method)
            valid_ex = [c for c in exogs if c in aligned.columns]
            res = run_ardl_analysis(aligned, dep, valid_ex, max_p=4, max_q=3, ic=ic, forecast_steps=int(fc_steps))
            st.session_state.ardl_res = {"res": res, "warns": warns}
        except Exception as exc:
            st.error(f"ARDL failed: {exc}", icon=":material/error:")
            st.stop()

if "ardl_res" not in st.session_state:
    st.info("Configure your dependent bank and macro variables (e.g. `^NSEBANK, USDINR=X, ^INDIAVIX, CL=F` for India or `XLF, ^TNX, ^VIX, CL=F` for US), then click **Estimate ARDL**.")
    st.stop()

res = st.session_state.ardl_res["res"]
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Selected order", f"ARDL({res['selected_order']['p']},{res['selected_order']['q']})", border=True)
k2.metric("Adjusted R²", f"{res['fit_stats']['adj_r2']:.4f}", border=True)
bt = res.get("bounds_test", {})
k3.metric("Bounds F-stat", f"{bt.get('f_stat', 'N/A')}", delta=f"5% I(1): {bt.get('bounds_5pct', {}).get('I1', 'N/A')}", delta_color="off", border=True)
k4.metric("ECT coeff", f"{bt.get('ect_coeff', 'N/A')}", delta=f"p={bt.get('ect_p_value', 'N/A')}", delta_color="off", border=True)
k5.metric("Observations", str(res["n_obs"]), border=True)

st.info(res["interpretation"], title="Plain-English interpretation")

avf_df = pd.DataFrame({
    "date": res["actual_vs_fitted"]["dates"],
    "Actual": res["actual_vs_fitted"]["actual"],
    "Fitted": res["actual_vs_fitted"]["fitted"],
})
fc = res["forecast"]
fc_df = pd.DataFrame({
    "date": fc["dates"],
    "Forecast": fc["mean"],
    "Lower95": fc["lower_95"],
    "Upper95": fc["upper_95"],
})
merged = pd.concat([avf_df, fc_df], ignore_index=True)
st.echarts_chart(
    {
        "title": {"text": f"{res['dependent']}: actual vs fitted & forecast", "left": 0},
        "legend": {"top": 24},
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": merged},
        "xAxis": {"type": "category"},
        "yAxis": {"scale": True},
        "series": [
            {"type": "line", "name": "Actual", "showSymbol": False, "encode": {"x": "date", "y": "Actual"}},
            {"type": "line", "name": "Fitted", "showSymbol": False, "lineStyle": {"type": "dotted"}, "encode": {"x": "date", "y": "Fitted"}},
            {"type": "line", "name": "Forecast", "encode": {"x": "date", "y": "Forecast"}},
            {"type": "line", "name": "95% Upper", "showSymbol": False, "lineStyle": {"type": "dashed", "width": 1}, "encode": {"x": "date", "y": "Upper95"}},
            {"type": "line", "name": "95% Lower", "showSymbol": False, "lineStyle": {"type": "dashed", "width": 1}, "encode": {"x": "date", "y": "Lower95"}},
        ],
    },
    height=360,
    alt="ARDL actual versus fitted price levels and out-of-sample forecast with 95 percent confidence bounds",
)

c1, c2 = st.columns(2)
with c1:
    cusum_df = pd.DataFrame(res["cusum_plot"])
    st.echarts_chart(
        {
            "title": {"text": "CUSUM stability test", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": cusum_df},
            "xAxis": {"type": "category"},
            "yAxis": {},
            "series": [
                {"type": "line", "name": "CUSUM", "showSymbol": False, "encode": {"x": "dates", "y": "cusum"}},
                {"type": "line", "name": "+5%", "showSymbol": False, "lineStyle": {"type": "dashed"}, "encode": {"x": "dates", "y": "upper"}},
                {"type": "line", "name": "-5%", "showSymbol": False, "lineStyle": {"type": "dashed"}, "encode": {"x": "dates", "y": "lower"}},
            ],
        },
        height=260,
        alt="CUSUM parameter stability curve relative to 5 percent critical bands",
    )
with c2:
    st.subheader("Residual diagnostics")
    diag_rows = list((res.get("diagnostics") or {}).values())
    st.dataframe(pd.DataFrame(diag_rows), width="stretch", hide_index=True, alt="Residual diagnostic tests: Breusch-Godfrey, Breusch-Pagan, Jarque-Bera, and CUSUM")

c_lr, c_sr = st.columns(2)
with c_lr:
    st.subheader("Long-run multipliers")
    st.dataframe(pd.DataFrame(res["long_run_coefficients"]), width="stretch", hide_index=True, alt="ARDL long-run equilibrium coefficients")
with c_sr:
    st.subheader("Short-run coefficients")
    st.dataframe(pd.DataFrame(res["short_run_coefficients"]), width="stretch", hide_index=True, alt="ARDL short-run dynamic coefficients")
