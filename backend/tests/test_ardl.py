"""Unit tests for ARDL pipeline, bounds test, ECM, and residual diagnostics."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.models.ardl import run_ardl_analysis


def test_ardl_cointegrated_series():
    rng = np.random.default_rng(42)
    n = 260
    dates = pd.bdate_range("2022-01-03", periods=n)
    x1 = np.cumsum(rng.normal(0.0, 0.01, n)) + 4.5
    x2 = np.cumsum(rng.normal(0.0, 0.008, n)) + 3.0
    # Construct y cointegrated with x1 and x2
    eq_err = rng.normal(0.0, 0.015, n)
    y_log = np.zeros(n)
    y_log[0] = 1.2 * x1[0] - 0.5 * x2[0]
    for t in range(1, n):
        target = 1.2 * x1[t] - 0.5 * x2[t]
        y_log[t] = y_log[t - 1] - 0.35 * (y_log[t - 1] - target) + eq_err[t]

    df = pd.DataFrame({"BANK": np.exp(y_log), "IDX": np.exp(x1), "FX": np.exp(x2)}, index=dates)
    res = run_ardl_analysis(df, "BANK", ["IDX", "FX"], max_p=3, max_q=2, ic="aic", forecast_steps=5)

    assert res["n_obs"] > 200
    assert res["bounds_test"]["available"] is True
    assert res["bounds_test"]["f_stat"] > res["bounds_test"]["bounds_5pct"]["I1"]
    assert res["bounds_test"]["ect_coeff"] < 0
    assert "breusch_godfrey" in res["diagnostics"]
    assert "cusum" in res["diagnostics"]
    assert len(res["forecast"]["mean"]) == 5
    assert len(res["interpretation"]) > 30
