"""ML, VAR, VECM, GARCH(1,1), and SHAP explainability lab."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from st_utils import (
    align_price_frames,
    explain_latest_prediction,
    horizon_to_start_date,
    provider_manager,
    run_garch_forecast,
    run_ml_benchmark,
    run_var_vecm_analysis,
)

with st.form("ml_form"):
    c1, c2, c3, c4 = st.columns([1.4, 1.1, 1.5, 1], vertical_alignment="bottom")
    with c1:
        sym = st.text_input("Target bank", value=st.session_state.active_symbol).strip().upper()
    with c2:
        target_h = st.selectbox("Target step", [1, 5], format_func=lambda d: "Next day (1d)" if d == 1 else "Next week (5d)")
    with c3:
        extras = st.pills("Optional features", ["Sentiment", "Health score"], selection_mode="multi") or []
    with c4:
        run_btn = st.form_submit_button("Run ML suite", type="primary", width="stretch")

if run_btn:
    with st.spinner("Training TimeSeriesSplit models, SHAP explainer, GARCH(1,1) & VAR/VECM..."):
        try:
            start = horizon_to_start_date(st.session_state.horizon)
            df, _ = provider_manager.get_history(sym, start=start, interval="1d")
            ml_res = run_ml_benchmark(df, target_horizon=target_h, n_splits=5, seed=42)
            garch_res = run_garch_forecast(df["Close"], horizon=10)
            shap_res = explain_latest_prediction(df, target_horizon=target_h, seed=42)

            var_res = None
            if len(st.session_state.basket) >= 2:
                s_map = {}
                for b in st.session_state.basket[:5]:
                    bdf, _ = provider_manager.get_history(b, start=start, interval="1d")
                    if bdf is not None and not bdf.empty:
                        s_map[b] = bdf["Close"]
                aligned, _, _ = align_price_frames(s_map, method="inner")
                if aligned.shape[1] >= 2 and len(aligned) >= 50:
                    var_res = run_var_vecm_analysis(aligned, max_lags=5, irf_steps=10)
            st.session_state.ml_suite = {"ml": ml_res, "garch": garch_res, "shap": shap_res, "var": var_res, "sym": sym}
        except Exception as exc:
            st.error(f"ML suite failed: {exc}", icon=":material/error:")
            st.stop()

if "ml_suite" not in st.session_state:
    st.info("Pick a target bank and click **Run ML suite** to run chronological TimeSeriesSplit classifiers, SHAP, GARCH(1,1), and VAR/VECM.")
    st.stop()

ms = st.session_state.ml_suite
ml, garch, shap_r, var_r = ms["ml"], ms["garch"], ms["shap"], ms["var"]

k1, k2, k3, k4 = st.columns(4)
k1.metric("Best model", str(ml["best_model"]), border=True)
k2.metric("Ensemble P(UP)", f"{ml['ensemble_prob_up']*100:.1f}%", border=True)
k3.metric("GARCH vol (ann.)", f"{garch['current_vol_ann_pct']:.2f}%", delta=f"LR {garch['long_run_vol_ann_pct']:.2f}%", delta_color="off", border=True)
k4.metric("Johansen coint rank", str(var_r["cointegration_rank_5pct"]) if var_r else "N/A", border=True)

st.caption(f"{ml['cv_scheme']} · `n = {ml['n_obs']}` obs · Buy & hold return: `{ml['buy_and_hold_return_pct']:+.2f}%`")
st.subheader("Classification leaderboard (vs naive baseline)")
st.dataframe(pd.DataFrame(ml["leaderboard"]), width="stretch", hide_index=True, alt="Out-of-sample classification leaderboard comparing ML models against naive baseline")

c1, c2 = st.columns(2)
with c1:
    fi_df = pd.DataFrame(ml["feature_importance"][:12]).iloc[::-1]
    st.echarts_chart(
        {
            "title": {"text": f"Feature importance — {ml['best_model']}", "left": 0},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": fi_df},
            "grid": {"left": 120, "right": 20, "top": 35, "bottom": 30},
            "xAxis": {"type": "value"},
            "yAxis": {"type": "category"},
            "series": [{"type": "bar", "name": "Importance", "encode": {"x": "importance", "y": "feature"}}],
        },
        height=330,
        alt="Horizontal bar chart of top predictive features for the winning ML model",
    )
with c2:
    sh_df = pd.DataFrame(shap_r["contributions"][:10]).iloc[::-1]
    st.echarts_chart(
        {
            "title": {"text": f"SHAP drivers — {shap_r['prediction']} ({shap_r['prob_up_pct']}%)", "left": 0},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": sh_df},
            "grid": {"left": 120, "right": 20, "top": 35, "bottom": 30},
            "xAxis": {"type": "value"},
            "yAxis": {"type": "category"},
            "series": [{"type": "bar", "name": "SHAP value", "encode": {"x": "shap_value", "y": "feature"}}],
        },
        height=330,
        alt="SHAP feature attribution chart explaining why the model predicts UP or DOWN today",
    )

st.info(shap_r["summary"], title=f"Explainable AI ({shap_r['method']})")

g_hist = pd.DataFrame({"date": garch["history"]["dates"], "Historical": garch["history"]["vol_ann_pct"]})
g_fc = pd.DataFrame({"date": garch["forecast"]["dates"], "Forecast": garch["forecast"]["vol_ann_pct"]})
g_all = pd.concat([g_hist, g_fc], ignore_index=True)
st.echarts_chart(
    {
        "title": {"text": f"GARCH(1,1) conditional volatility ({ms['sym']})", "left": 0},
        "legend": {"top": 24},
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": g_all},
        "xAxis": {"type": "category"},
        "yAxis": {"name": "Ann. vol %"},
        "series": [
            {"type": "line", "name": "Historical", "showSymbol": False, "encode": {"x": "date", "y": "Historical"}},
            {"type": "line", "name": "Forecast", "lineStyle": {"type": "dashed"}, "encode": {"x": "date", "y": "Forecast"}},
        ],
    },
    height=280,
    alt="GARCH(1,1) historical annualized volatility and 10-day forward forecast",
)

if var_r:
    st.subheader(f"VAR impulse response (shock in {var_r['irf_shock_source']}, lag p={var_r['var_lag']})")
    irf_df = pd.DataFrame({"step": [str(x) for x in var_r["irf_steps"]], **var_r["irf_responses"]})
    st.echarts_chart(
        {
            "legend": {"top": 0},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": irf_df},
            "xAxis": {"type": "category", "name": "Days"},
            "yAxis": {"name": "% ret"},
            "series": [
                {"type": "line", "name": col, "encode": {"x": "step", "y": col}}
                for col in var_r["irf_responses"].keys()
            ],
        },
        height=280,
        alt="VAR impulse response functions tracking shock propagation across selected banks",
    )
    st.subheader("Granger causality matrix")
    st.dataframe(pd.DataFrame(var_r["granger_causality"]), width="stretch", hide_index=True, alt="Pairwise Granger causality F-test results across selected banks")
