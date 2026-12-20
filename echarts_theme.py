"""Dark theme for every st.echarts_chart in the app.

ECharts draws its own text, so page CSS cannot recolor it. install_echarts_dark_theme()
wraps st.echarts_chart once, so all existing chart calls get readable light text,
dark tooltips, subtle grid lines and no white text outline, without editing each chart.
"""
from __future__ import annotations

from typing import Any

import streamlit as st

TEXT = "#E6EDF7"
MUTED = "#A9B8CF"
GRID = "#1F2A44"
PANEL = "#111A2E"
# Removes the white outline/shadow that makes labels look smeared
NO_HALO = {
    "textBorderWidth": 0,
    "textBorderColor": "transparent",
    "textShadowBlur": 0,
    "textShadowColor": "transparent",
}


def _as_list(x: Any):
    return x if isinstance(x, list) else None


def _axis(ax: Any) -> Any:
    if isinstance(ax, list):
        return [_axis(a) for a in ax]
    if not isinstance(ax, dict):
        return ax
    ax = dict(ax)
    ax["axisLabel"] = {**ax.get("axisLabel", {}), "color": MUTED, **NO_HALO}
    ax["nameTextStyle"] = {**ax.get("nameTextStyle", {}), "color": MUTED, **NO_HALO}
    ax["axisLine"] = {**ax.get("axisLine", {}), "lineStyle": {"color": GRID}}
    ax["axisTick"] = {**ax.get("axisTick", {}), "lineStyle": {"color": GRID}}
    ax["splitLine"] = {**ax.get("splitLine", {}), "lineStyle": {"color": GRID}}
    return ax


def _text_block(block: Any, **styles: Any) -> Any:
    """Apply textStyle-like colors to a dict or list of dicts (title, legend, ...)."""
    if isinstance(block, list):
        return [_text_block(b, **styles) for b in block]
    if not isinstance(block, dict):
        return block
    out = dict(block)
    for key, color in styles.items():
        out[key] = {**out.get(key, {}), "color": color, **NO_HALO}
    return out


def dark_options(options: dict) -> dict:
    """Return a copy of an ECharts option dict with dark-theme text and colors."""
    o = dict(options)  # shallow copy; the (possibly large) dataset is not duplicated
    o.setdefault("backgroundColor", "transparent")
    o["textStyle"] = {**o.get("textStyle", {}), "color": TEXT, **NO_HALO}

    if "title" in o:
        o["title"] = _text_block(o["title"], textStyle=TEXT, subtextStyle=MUTED)
    if "legend" in o:
        o["legend"] = _text_block(o["legend"], textStyle=TEXT)
    if "visualMap" in o:
        o["visualMap"] = _text_block(o["visualMap"], textStyle=TEXT)
    if "dataZoom" in o:
        o["dataZoom"] = _text_block(o["dataZoom"], textStyle=MUTED)

    tip = o.get("tooltip")
    if isinstance(tip, dict):
        tip = dict(tip)
        tip["backgroundColor"] = PANEL
        tip["borderColor"] = GRID
        tip["textStyle"] = {**tip.get("textStyle", {}), "color": TEXT, **NO_HALO}
        o["tooltip"] = tip

    for axis_key in ("xAxis", "yAxis", "angleAxis", "radiusAxis"):
        if axis_key in o:
            o[axis_key] = _axis(o[axis_key])

    if isinstance(o.get("series"), list):
        new_series = []
        for s in o["series"]:
            if isinstance(s, dict):
                s = dict(s)
                s["label"] = {**s.get("label", {}), "color": TEXT, **NO_HALO}
                s["labelLine"] = {**s.get("labelLine", {}), "lineStyle": {"color": MUTED}}
            new_series.append(s)
        o["series"] = new_series
    return o


def install_echarts_dark_theme() -> None:
    """Wrap st.echarts_chart once so every chart is rendered with the dark theme."""
    original = st.echarts_chart
    if getattr(original, "_bq_dark", False):
        return

    def themed(options: Any = None, *args: Any, **kwargs: Any):
        if options is None and "options" in kwargs:
            options = kwargs.pop("options")
        if isinstance(options, dict):
            options = dark_options(options)
        return original(options, *args, **kwargs)

    themed._bq_dark = True  # type: ignore[attr-defined]
    st.echarts_chart = themed  # type: ignore[assignment]
