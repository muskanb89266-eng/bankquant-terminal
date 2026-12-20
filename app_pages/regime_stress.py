"""Regime detection, historical/custom stress tests, fundamentals & Bank Health Score, sentiment, confidence."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from st_utils import (
    BANK_FUNDAMENTAL_KEYS,
    apply_custom_shock,
    cached_fundamentals,
    cached_sentiment,
    compute_confidence_meter,
    detect_market_regimes,
    horizon_to_start_date,
    provider_manager,
    replay_historical_crises,
    resolve_ticker_region,
    save_manual_fundamentals,
)

basket = st.session_state.basket
with st.form("risk_form"):
    c1, c2, c3, c4, c5, c6 = st.columns([1.3, 0.9, 0.9, 0.9, 0.9, 1], vertical_alignment="bottom")
    with c1:
        sym = st.text_input("Focus bank", value=st.session_state.active_symbol).strip().upper()
    with c2:
        rate_bps = st.number_input("Rate bps", value=100, step=25)
    with c3:
        npa_bps = st.number_input("NPA bps", value=150, step=25)
    with c4:
        fx_shock = st.number_input("FX shock %", value=-5.0, step=1.0)
    with c5:
        mkt_shock = st.number_input("Mkt shock %", value=-15.0, step=2.5)
    with c6:
        run_btn = st.form_submit_button("Run risk suite", type="primary", width="stretch")

if run_btn:
    with st.spinner("Running HMM regime detector, stress tests, fundamentals, sentiment & confidence meter..."):
        try:
            h_use = "2Y" if st.session_state.horizon == "1M" else st.session_state.horizon
            df_reg, _ = provider_manager.get_history(sym, start=horizon_to_start_date(h_use), interval="1d")
            regime = detect_market_regimes(df_reg["Close"], n_states=3, seed=42)
            conf = compute_confidence_meter(sym, df_reg)
            sent = cached_sentiment(sym)

            hist_map = {}
            for b in basket:
                bdf, _ = provider_manager.get_history(b, start="2008-01-01", interval="1d")
                hist_map[b] = bdf
            w = {b: 1.0 / len(basket) for b in basket}
            regions = list({resolve_ticker_region(b).get("region", "US") for b in basket})
            crises = replay_historical_crises(hist_map, w, regions)
            custom = apply_custom_shock(
                basket,
                w,
                base_currency=st.session_state.base_currency,
                rate_bps=rate_bps,
                npa_bps=npa_bps,
                fx_shock_pct=fx_shock,
                market_shock_pct=mkt_shock,
            )
            st.session_state.risk_suite = {"regime": regime, "conf": conf, "sent": sent, "crises": crises, "custom": custom, "sym": sym}
        except Exception as exc:
            st.error(f"Risk suite failed: {exc}", icon=":material/error:")
            st.stop()

if "risk_suite" in st.session_state:
    rs = st.session_state.risk_suite
    conf, regime, sent = rs["conf"], rs["regime"], rs["sent"]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Model confidence", conf["verdict"], delta=f"Score {conf['score']:+.1f} / 100", delta_color="off", border=True)
    k2.metric("Disagreement index", str(conf["disagreement_index"]), delta="CONFLICT" if conf["high_disagreement"] else "ALIGNED", delta_color="off", border=True)
    k3.metric("Current regime", regime["current_regime"], delta=regime["method"], delta_color="off", border=True)
    k4.metric("News sentiment", sent["label"], delta=f"{sent['score']:+.3f} ({sent['article_count']} news)", delta_color="off", border=True)

    tl = pd.DataFrame(regime["timeline"])
    st.echarts_chart(
        {
            "title": {"text": f"HMM market regime timeline ({rs['sym']})", "left": 0},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": tl},
            "xAxis": {"type": "category"},
            "yAxis": {"scale": True},
            "series": [{"type": "line", "name": rs["sym"], "showSymbol": False, "encode": {"x": "dates", "y": "close"}}],
        },
        height=280,
        alt="Price history accompanied by Hidden Markov Model regime classification summary",
    )
    st.dataframe(pd.DataFrame(regime["regime_stats"]), width="stretch", hide_index=True, alt="Summary statistics for Bear, Sideways, and Bull HMM regimes")

    c1, c2 = st.columns(2)
    with c1:
        cr_df = pd.DataFrame([
            {"Crisis": c["name"].split(" ")[0] + " " + c["name"].split(" ")[1], "ImpactPct": c["portfolio_impact_pct"] or 0.0}
            for c in rs["crises"]
        ])
        st.echarts_chart(
            {
                "title": {"text": "Historical crisis replays (%)", "left": 0},
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": cr_df},
                "xAxis": {"type": "category"},
                "yAxis": {"name": "Return %"},
                "series": [{"type": "bar", "name": "Portfolio %", "encode": {"x": "Crisis", "y": "ImpactPct"}, "label": {"show": True, "position": "bottom"}}],
            },
            height=300,
            alt="Bar chart of historical banking crisis drawdowns across the selected portfolio",
        )
    with c2:
        cu_df = pd.DataFrame(rs["custom"]["per_bank"])
        st.echarts_chart(
            {
                "title": {"text": f"Custom shock impact ({rs['custom']['portfolio_impact_pct']:+.2f}%)", "left": 0},
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": cu_df},
                "xAxis": {"type": "category"},
                "yAxis": {"name": "Impact %"},
                "series": [{"type": "bar", "name": "Total %", "encode": {"x": "symbol", "y": "total_impact_pct"}, "label": {"show": True, "position": "bottom"}}],
            },
            height=300,
            alt="Bar chart of estimated per-bank drawdown under custom interest rate, NPA, FX, and market shocks",
        )

    if sent.get("articles"):
        with st.expander(f"Latest news headlines ({len(sent['articles'])})", on_change="rerun"):
            for a in sent["articles"][:8]:
                st.markdown(f"- **[{a['title']}]({a.get('url', '')})** — `{a.get('publisher')}` · `{a['sentiment']} ({a['score']:+.2f})`")

st.subheader("Region-aware banking fundamentals & Health Score")
st.caption("Missing regulatory ratios (GNPA, NNPA, CASA, CAR, CET1, NPL) are shown honestly as `N/A` and never fabricated.")
funds = cached_fundamentals(tuple(basket))
f_rows = []
for f in funds:
    f_rows.append({
        "Symbol": f["symbol"],
        "Region": f.get("region"),
        "Health": (f.get("health") or {}).get("score"),
        "Grade": (f.get("health") or {}).get("grade"),
        "P/B": f.get("pb"),
        "P/E": f.get("pe"),
        "ROE %": f.get("roe"),
        "ROA %": f.get("roa"),
        "Div %": f.get("dividend_yield"),
        "NIM %": f.get("nim"),
        "CET1/CAR %": f.get("cet1") if f.get("cet1") is not None else f.get("car"),
        "GNPA/NPL %": f.get("gnpa") if f.get("gnpa") is not None else f.get("npl"),
        "CASA %": f.get("casa"),
    })
st.dataframe(pd.DataFrame(f_rows), width="stretch", hide_index=True, alt="Banking fundamentals table including P/B, P/E, ROE, ROA, NIM, CET1/CAR, GNPA/NPL, CASA, and composite Health Score")

with st.expander("Manual bank ratio override"):
    mc1, mc2, mc3, mc4 = st.columns([1.2, 1.2, 1, 1], vertical_alignment="bottom")
    with mc1:
        m_sym = st.selectbox("Bank", basket)
    with mc2:
        m_fld = st.selectbox("Field", BANK_FUNDAMENTAL_KEYS)
    with mc3:
        m_val = st.number_input("Value", value=14.0, step=0.1)
    with mc4:
        if st.button("Save ratio", width="stretch"):
            save_manual_fundamentals(m_sym, {m_fld: m_val})
            st.cache_data.clear()
            st.success(f"Saved {m_fld.upper()} = {m_val} for {m_sym}.", icon=":material/check_circle:")
