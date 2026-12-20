"""Return calculations and ADF / KPSS stationarity diagnostics."""
from __future__ import annotations

import warnings
from typing import Any, Dict

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import adfuller, kpss


def compute_log_returns(prices: pd.DataFrame | pd.Series):
    """Compute log returns ln(P_t / P_{t-1}) dropping the leading NaN row."""
    clean = prices.replace(0, np.nan)
    return np.log(clean / clean.shift(1)).dropna()


def run_stationarity_tests(series: pd.Series, name: str = "series") -> Dict[str, Any]:
    """Run ADF (H0: unit root) and KPSS (H0: stationary) and return structured verdict."""
    s = pd.Series(series).dropna().astype(float)
    n = int(len(s))
    result: Dict[str, Any] = {
        "name": name,
        "n_obs": n,
        "adf": None,
        "kpss": None,
        "verdict": "Insufficient data",
        "order_hint": "N/A",
    }
    if n < 20 or float(s.std()) == 0.0:
        return result

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            adf_stat, adf_p, adf_lags, adf_nobs, adf_crit, _ = adfuller(s, autolag="AIC")
            result["adf"] = {
                "statistic": round(float(adf_stat), 4),
                "p_value": round(float(adf_p), 5),
                "lags": int(adf_lags),
                "n_obs": int(adf_nobs),
                "critical_5pct": round(float(adf_crit.get("5%", -2.86)), 4),
                "stationary_5pct": bool(adf_p < 0.05),
            }
        except Exception as exc:
            result["adf"] = {"error": str(exc)}

        try:
            kpss_stat, kpss_p, kpss_lags, kpss_crit = kpss(s, regression="c", nlags="auto")
            result["kpss"] = {
                "statistic": round(float(kpss_stat), 4),
                "p_value": round(float(kpss_p), 5),
                "lags": int(kpss_lags),
                "critical_5pct": round(float(kpss_crit.get("5%", 0.463)), 4),
                "stationary_5pct": bool(kpss_p >= 0.05),
            }
        except Exception as exc:
            result["kpss"] = {"error": str(exc)}

    adf_ok = (result["adf"] or {}).get("stationary_5pct")
    kpss_ok = (result["kpss"] or {}).get("stationary_5pct")

    if adf_ok is True and kpss_ok is True:
        result["verdict"] = "Stationary — I(0)"
        result["order_hint"] = "I(0)"
    elif adf_ok is False and kpss_ok is False:
        result["verdict"] = "Non-stationary — likely I(1)"
        result["order_hint"] = "I(1)"
    elif adf_ok is True and kpss_ok is False:
        result["verdict"] = "Trend-stationary / inconclusive"
        result["order_hint"] = "I(0)/trend"
    elif adf_ok is False and kpss_ok is True:
        result["verdict"] = "Weak unit root / low power"
        result["order_hint"] = "I(0)/I(1)"
    else:
        result["verdict"] = "Partial result"
        result["order_hint"] = "N/A"
    return result
