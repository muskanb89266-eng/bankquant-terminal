"""Unit tests for FX conversion, sub-unit normalization, and multi-exchange calendar alignment."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.services.calendar_service import align_price_frames
from app.services.currency_service import (
    compute_fx_risk_breakdown,
    convert_prices_and_decompose,
    normalize_sub_unit_prices,
)


def test_gbp_pence_normalization():
    df = pd.DataFrame({"Open": [650.0], "High": [660.0], "Low": [640.0], "Close": [655.0]})
    out = normalize_sub_unit_prices(df, 100.0)
    assert out["Close"].iloc[0] == 6.55


def test_calendar_alignment_inner_vs_ffill():
    d1 = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"])
    d2 = pd.to_datetime(["2024-01-02", "2024-01-04", "2024-01-05"])  # holiday on Jan 3
    s1 = pd.Series([100.0, 101.0, 102.0, 103.0], index=d1)
    s2 = pd.Series([50.0, 52.0, 53.0], index=d2)

    inner, w_in, _ = align_price_frames({"US": s1, "IN": s2}, method="inner")
    assert len(inner) == 3
    assert any("dropped" in w.lower() for w in w_in)

    ffill, w_ff, _ = align_price_frames({"US": s1, "IN": s2}, method="ffill")
    assert len(ffill) == 4
    assert ffill.loc[pd.Timestamp("2024-01-03"), "IN"] == 50.0
    assert any("filled" in w.lower() for w in w_ff)


def test_fx_conversion_and_variance_decomposition():
    dates = pd.bdate_range("2024-01-02", periods=60)
    rng = np.random.default_rng(1)
    loc_a = pd.Series(100.0 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, 60))), index=dates)
    loc_b = pd.Series(1000.0 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, 60))), index=dates)
    fx_inr_usd = pd.Series(0.012 * np.exp(np.cumsum(rng.normal(-0.0001, 0.004, 60))), index=dates)

    prices = pd.DataFrame({"JPM": loc_a, "HDFCBANK.NS": loc_b}, index=dates)
    cmap = {"JPM": "USD", "HDFCBANK.NS": "INR"}
    adj, lret, fret, warns = convert_prices_and_decompose(prices, cmap, "USD", {"INR": fx_inr_usd})
    assert not warns
    assert np.allclose(adj["JPM"].values, prices["JPM"].values)
    assert np.allclose(adj["HDFCBANK.NS"].values, (loc_b * fx_inr_usd).values)

    bd = compute_fx_risk_breakdown({"JPM": 0.5, "HDFCBANK.NS": 0.5}, lret, fret, cmap, "USD")
    total_share = sum(bd["variance_share_pct"].values())
    assert abs(total_share - 100.0) < 0.2
    assert bd["currency_exposure_pct"]["USD"] == 50.0
    assert bd["currency_exposure_pct"]["INR"] == 50.0
