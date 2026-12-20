"""Live market page: quotes, candlestick + indicators, and global bank watchlist."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from st_utils import (
    cached_ohlcv,
    cached_quote,
    provider_manager,
)

# Ticker picker / search
with st.container(border=True):
    c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.2, 0.9], vertical_alignment="bottom")
    with c1:
        symbol_input = st.text_input(
            "Bank ticker or search name",
            value=st.session_state.active_symbol,
            help="Examples: JPM, HDFCBANK.NS, ICICIBANK.NS, HSBA.L, 8306.T, 1398.HK, BNP.PA, D05.SI",
        ).strip().upper()
    with c2:
        interval = st.selectbox("Interval", ["1d", "1wk", "1h", "15m", "5m"], index=0)
    with c3:
        overlays = st.pills(
            "Indicators",
            ["SMA", "EMA", "Bollinger", "RSI", "MACD"],
            selection_mode="multi",
            default=["SMA", "RSI"],
        ) or []
    with c4:
        refresh = st.button("Refresh", icon=":material/refresh:", width="stretch")

if symbol_input and symbol_input != st.session_state.active_symbol:
    # Try resolving bank name if spaces present
    if " " in symbol_input:
        matches = provider_manager.search_tickers(symbol_input, limit=1)
        if matches:
            symbol_input = matches[0]["symbol"]
    st.session_state.active_symbol = symbol_input

sym = st.session_state.active_symbol
quote = cached_quote(sym, refresh_token=1 if refresh else 0)
df, meta = cached_ohlcv(sym, interval=interval, horizon=st.session_state.horizon)

ccy = quote.get("currency", "USD")
feed_status = quote.get("feed_status", "DELAYED")
st.caption(
    f"{quote.get('flag', '')} **{quote.get('name', sym)}** (`{quote.get('exchange', 'GLOBAL')}`, `{ccy}`) · "
    f"Feed: **{feed_status}** · Source: `{meta.get('source', 'yfinance')}` · "
    f"Cached at: `{meta.get('cached_at') or quote.get('cached_at') or 'live'}` · "
    f"Latency: `{quote.get('latency_ms', 0):.0f} ms`"
)

# KPI row
m1, m2, m3, m4, m5, m6 = st.columns(6)
px = quote.get("price")
chg_pct = quote.get("change_pct")
with m1:
    st.metric(
        "Last price",
        f"{px:,.2f} {ccy}" if px is not None else "N/A",
        delta=f"{chg_pct:+.2f}%" if chg_pct is not None else None,
        border=True,
    )
with m2:
    prev = quote.get("previous_close")
    st.metric("Previous close", f"{prev:,.2f}" if prev is not None else "N/A", border=True)
with m3:
    dh, dl = quote.get("day_high"), quote.get("day_low")
    st.metric("Day range", f"{dh:,.2f}" if dh is not None else "N/A", delta=f"Low {dl:,.2f}" if dl is not None else None, delta_color="off", border=True)
with m4:
    op = quote.get("open")
    st.metric("Open", f"{op:,.2f}" if op is not None else "N/A", border=True)
with m5:
    vol = quote.get("volume")
    st.metric("Volume", f"{vol:,}" if vol is not None else "N/A", border=True)
with m6:
    st.metric("Market status", quote.get("market_status", "CLOSED"), border=True)

if df is None or df.empty:
    st.error(f"No OHLCV data returned for {sym} (interval={interval}). Check the ticker suffix.", icon=":material/error:")
else:
    chart_df = df.reset_index().rename(columns={df.index.name or "index": "Date"})
    chart_df["DateStr"] = pd.to_datetime(chart_df["Date"]).dt.strftime(
        "%Y-%m-%d" if interval in ("1d", "1wk") else "%Y-%m-%d %H:%M"
    )
    series: list[dict] = [
        {
            "type": "candlestick",
            "name": sym,
            "encode": {"x": "DateStr", "y": ["Open", "Close", "Low", "High"]},
            "itemStyle": {
                "color": "#00C48C",
                "color0": "#FF4D5E",
                "borderColor": "#00C48C",
                "borderColor0": "#FF4D5E",
            },
        }
    ]
    if "SMA" in overlays:
        series.append({"type": "line", "name": "SMA 20", "showSymbol": False, "encode": {"x": "DateStr", "y": "SMA20"}})
        series.append({"type": "line", "name": "SMA 50", "showSymbol": False, "encode": {"x": "DateStr", "y": "SMA50"}})
    if "EMA" in overlays:
        series.append({"type": "line", "name": "EMA 12", "showSymbol": False, "lineStyle": {"type": "dotted"}, "encode": {"x": "DateStr", "y": "EMA12"}})
        series.append({"type": "line", "name": "EMA 26", "showSymbol": False, "lineStyle": {"type": "dotted"}, "encode": {"x": "DateStr", "y": "EMA26"}})
    if "Bollinger" in overlays:
        series.append({"type": "line", "name": "BB Upper", "showSymbol": False, "lineStyle": {"type": "dashed", "width": 1}, "encode": {"x": "DateStr", "y": "BB_UPPER"}})
        series.append({"type": "line", "name": "BB Lower", "showSymbol": False, "lineStyle": {"type": "dashed", "width": 1}, "encode": {"x": "DateStr", "y": "BB_LOWER"}})

    st.echarts_chart(
        {
            "title": {"text": f"{sym} price action ({interval}, {len(chart_df)} bars)", "left": 0},
            "legend": {"top": 24},
            "tooltip": {"trigger": "axis", "axisPointer": {"type": "cross"}},
            "dataset": {"source": chart_df},
            "xAxis": {"type": "category"},
            "yAxis": {"scale": True, "name": ccy},
            "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 18}],
            "series": series,
        },
        height=430,
        alt=f"{sym} candlestick price chart with selected moving average and volatility overlays",
    )

    if "RSI" in overlays:
        st.echarts_chart(
            {
                "title": {"text": "RSI (14)", "left": 0},
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": chart_df},
                "xAxis": {"type": "category"},
                "yAxis": {"min": 0, "max": 100},
                "series": [
                    {
                        "type": "line",
                        "name": "RSI 14",
                        "showSymbol": False,
                        "encode": {"x": "DateStr", "y": "RSI14"},
                        "markLine": {"data": [{"yAxis": 30}, {"yAxis": 70}], "symbol": "none"},
                    }
                ],
            },
            height=220,
            alt=f"{sym} 14-period Relative Strength Index oscillator with 30 and 70 thresholds",
        )

    if "MACD" in overlays:
        st.echarts_chart(
            {
                "title": {"text": "MACD (12, 26, 9)", "left": 0},
                "legend": {"top": 22},
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": chart_df},
                "xAxis": {"type": "category"},
                "yAxis": {},
                "series": [
                    {"type": "bar", "name": "Histogram", "encode": {"x": "DateStr", "y": "MACD_HIST"}},
                    {"type": "line", "name": "MACD", "showSymbol": False, "encode": {"x": "DateStr", "y": "MACD"}},
                    {"type": "line", "name": "Signal", "showSymbol": False, "encode": {"x": "DateStr", "y": "MACD_SIGNAL"}},
                ],
            },
            height=220,
            alt=f"{sym} MACD momentum indicator with signal line and histogram",
        )

# Multi-region watchlist
st.subheader("Global multi-region watchlist")
wl_syms = list(dict.fromkeys(st.session_state.basket + ["HDFCBANK.NS", "JPM", "HSBA.L", "8306.T", "1398.HK", "BNP.PA", "D05.SI"]))[:12]
rows = []
for s in wl_syms:
    q = cached_quote(s)
    rows.append({
        "Symbol": s,
        "Region": q.get("region"),
        "Exchange": q.get("exchange"),
        "Bank": q.get("name"),
        "Currency": q.get("currency"),
        "Price": q.get("price"),
        "Change %": q.get("change_pct"),
        "Volume": q.get("volume"),
        "Market": q.get("market_status"),
        "Feed": q.get("feed_status"),
    })
st.dataframe(
    pd.DataFrame(rows),
    width="stretch",
    hide_index=True,
    alt="Global bank watchlist showing latest prices, percentage changes, volumes, and market statuses",
)
