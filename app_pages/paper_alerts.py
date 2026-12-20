"""Paper trading simulator & price/change alerts."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from st_utils import cached_quote

ps = st.session_state.paper_state

# Compute live valuation
pos_rows = []
mkt_val = 0.0
for sym, pos in ps["positions"].items():
    q = cached_quote(sym)
    px = float(q.get("price") or pos["avg_cost"])
    mv = pos["qty"] * px
    unreal = (px - pos["avg_cost"]) * pos["qty"]
    mkt_val += mv
    pos_rows.append({
        "Symbol": sym,
        "Qty": pos["qty"],
        "Avg Cost": round(pos["avg_cost"], 2),
        "Last Price": round(px, 2),
        "Market Value": round(mv, 2),
        "Unrealized P&L": round(unreal, 2),
    })

tot_eq = ps["cash"] + mkt_val
pnl = tot_eq - ps["initial_capital"]
pnl_pct = (tot_eq / ps["initial_capital"] - 1.0) * 100.0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total equity", f"${tot_eq:,.2f}", border=True)
k2.metric("Available cash", f"${ps['cash']:,.2f}", border=True)
k3.metric("Market value", f"${mkt_val:,.2f}", border=True)
k4.metric("Total P&L", f"{pnl_pct:+.2f}%", delta=f"${pnl:+,.2f}", border=True)

with st.form("paper_order_form"):
    c1, c2, c3, c4 = st.columns([1.4, 1, 1, 1.1], vertical_alignment="bottom")
    with c1:
        o_sym = st.text_input("Bank ticker", value=st.session_state.active_symbol).strip().upper()
    with c2:
        o_side = st.selectbox("Side", ["BUY", "SELL"])
    with c3:
        o_qty = st.number_input("Quantity", value=10.0, min_value=1.0, step=1.0)
    with c4:
        exec_btn = st.form_submit_button("Execute order", type="primary", width="stretch")

if exec_btn:
    q = cached_quote(o_sym)
    px = q.get("price")
    if not px:
        st.error(f"Could not fetch a quote for {o_sym}.")
    else:
        px = float(px)
        cost = px * o_qty
        positions = ps["positions"]
        if o_side == "BUY":
            if cost > ps["cash"]:
                st.error(f"Insufficient cash (${ps['cash']:,.2f} available, need ${cost:,.2f}).")
            else:
                ps["cash"] -= cost
                if o_sym in positions:
                    old_q, old_c = positions[o_sym]["qty"], positions[o_sym]["avg_cost"]
                    positions[o_sym] = {"qty": old_q + o_qty, "avg_cost": (old_q * old_c + cost) / (old_q + o_qty)}
                else:
                    positions[o_sym] = {"qty": o_qty, "avg_cost": px}
                ps["trades"].append({"Time": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M"), "Symbol": o_sym, "Side": "BUY", "Qty": o_qty, "Price": round(px, 2)})
                st.success(f"Bought {o_qty:.0f} {o_sym} @ {px:.2f}")
        else:
            if o_sym not in positions or positions[o_sym]["qty"] < o_qty:
                st.error(f"Not enough shares of {o_sym} to sell.")
            else:
                ps["cash"] += cost
                rem = positions[o_sym]["qty"] - o_qty
                if rem <= 1e-6:
                    positions.pop(o_sym, None)
                else:
                    positions[o_sym]["qty"] = rem
                ps["trades"].append({"Time": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M"), "Symbol": o_sym, "Side": "SELL", "Qty": o_qty, "Price": round(px, 2)})
                st.success(f"Sold {o_qty:.0f} {o_sym} @ {px:.2f}")
        ps["equity_history"].append({"time": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S"), "equity": round(ps["cash"] + mkt_val, 2)})
        st.rerun()

if pos_rows:
    st.subheader("Open positions")
    st.dataframe(pd.DataFrame(pos_rows), width="stretch", hide_index=True, alt="Open paper trading positions with unrealized profit and loss")
else:
    st.info("No open paper positions yet. Submit an order above to begin.")

st.subheader("Price & day-change alerts")
with st.form("alert_form"):
    ac1, ac2, ac3, ac4 = st.columns([1.2, 1.4, 1, 1], vertical_alignment="bottom")
    with ac1:
        a_sym = st.text_input("Ticker", value=st.session_state.active_symbol, key="al_sym").strip().upper()
    with ac2:
        a_cond = st.selectbox("Condition", ["price_above", "price_below", "change_pct_above", "change_pct_below"])
    with ac3:
        a_thr = st.number_input("Threshold", value=100.0, step=1.0)
    with ac4:
        a_add = st.form_submit_button("Add alert", width="stretch")

if a_add:
    st.session_state.alerts.append({"symbol": a_sym, "condition": a_cond, "threshold": a_thr})

if st.session_state.alerts:
    eval_rows = []
    for a in st.session_state.alerts:
        q = cached_quote(a["symbol"])
        val = q.get("price") if "price" in a["condition"] else q.get("change_pct")
        triggered = False
        if val is not None:
            triggered = (val >= a["threshold"]) if "above" in a["condition"] else (val <= a["threshold"])
        eval_rows.append({
            "Symbol": a["symbol"],
            "Condition": a["condition"],
            "Threshold": a["threshold"],
            "Last Value": val,
            "Status": "TRIGGERED" if triggered else "WATCHING",
        })
    st.dataframe(pd.DataFrame(eval_rows), width="stretch", hide_index=True, alt="Configured price and percentage change alerts with current trigger status")
