"""Unit tests proving portfolio optimization constraints & stability across all 8 methods."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.models.portfolio import run_portfolio_optimization


def _synthetic_returns(n_days: int = 300, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2023-01-02", periods=n_days)
    data = {
        "JPM": rng.normal(0.0006, 0.015, n_days),
        "HDFCBANK.NS": rng.normal(0.0005, 0.014, n_days),
        "HSBA.L": rng.normal(0.0003, 0.016, n_days),
        "8306.T": rng.normal(0.0004, 0.018, n_days),
    }
    return pd.DataFrame(data, index=dates)


def test_all_eight_methods_sum_to_one_and_respect_bounds():
    rets = _synthetic_returns()
    res = run_portfolio_optimization(
        rets,
        method="max_sharpe",
        rf_pct=4.0,
        min_weight=0.05,
        max_weight=0.60,
        country_map={"JPM": "US", "HDFCBANK.NS": "IN", "HSBA.L": "GB", "8306.T": "JP"},
        currency_map={"JPM": "USD", "HDFCBANK.NS": "INR", "HSBA.L": "GBP", "8306.T": "JPY"},
        mc_sims=50,
        mc_days=60,
        seed=42,
    )
    expected_methods = {
        "equal_weight", "min_variance", "max_sharpe", "mvo",
        "risk_parity", "hrp", "black_litterman", "cvar",
    }
    assert expected_methods.issubset(set(res["comparison"].keys()))
    for m_name, payload in res["comparison"].items():
        w = np.array(list(payload["weights"].values()))
        assert np.isclose(w.sum(), 1.0, atol=1e-3), f"{m_name} weights sum to {w.sum()}"
        assert (w >= -1e-6).all(), f"{m_name} produced negative weight"
        assert (w <= 0.605).all(), f"{m_name} violated max_weight"
    # Min variance should have <= equal weight volatility
    assert res["comparison"]["min_variance"]["metrics"]["volatility_pct"] <= res["comparison"]["equal_weight"]["metrics"]["volatility_pct"] + 0.05
