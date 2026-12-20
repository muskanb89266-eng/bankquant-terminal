"""FX conversion, base-currency return adjustment, and FX risk contribution."""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

SUPPORTED_BASE_CURRENCIES = [
    "USD", "INR", "EUR", "GBP", "JPY", "HKD", "CNY", "SGD", "AUD", "CAD", "CHF", "BRL", "ZAR", "SAR"
]


def normalize_sub_unit_prices(df: pd.DataFrame, sub_unit_divisor: float) -> pd.DataFrame:
    """Normalize pence/cents quotes (e.g. GBp on LSE, ZAc on JSE) to major currency."""
    if not sub_unit_divisor or sub_unit_divisor == 1.0:
        return df
    out = df.copy()
    for col in ("Open", "High", "Low", "Close", "Adj Close"):
        if col in out.columns:
            out[col] = out[col] / float(sub_unit_divisor)
    return out


def fetch_fx_series_to_base(
    local_currency: str,
    base_currency: str,
    start: str,
    end: Optional[str],
    fetch_fn: Callable[[str, str, Optional[str]], Tuple[pd.DataFrame, Dict[str, Any]]],
) -> Tuple[pd.Series, str, Optional[str]]:
    """
    Returns FX multiplier series S_t such that:
        value_in_base_t = value_in_local_t * S_t
    Also returns (fx_ticker_used, warning_or_none).
    """
    loc = local_currency.upper()
    base = base_currency.upper()
    if loc == base:
        return pd.Series(dtype=float), f"{loc}{base}=X", None

    direct_pair = f"{loc}{base}=X"
    df_direct, _ = fetch_fn(direct_pair, start, end)
    if df_direct is not None and not df_direct.empty and "Close" in df_direct.columns:
        return df_direct["Close"].dropna(), direct_pair, None

    inverse_pair = f"{base}{loc}=X"
    df_inv, _ = fetch_fn(inverse_pair, start, end)
    if df_inv is not None and not df_inv.empty and "Close" in df_inv.columns:
        s = df_inv["Close"].replace(0, np.nan).dropna()
        return (1.0 / s), f"1/({inverse_pair})", None

    # Cross via USD
    if loc != "USD" and base != "USD":
        s_loc_usd, pair1, w1 = fetch_fx_series_to_base(loc, "USD", start, end, fetch_fn)
        s_usd_base, pair2, w2 = fetch_fx_series_to_base("USD", base, start, end, fetch_fn)
        if not s_loc_usd.empty and not s_usd_base.empty:
            joined = pd.concat([s_loc_usd.rename("a"), s_usd_base.rename("b")], axis=1).ffill().dropna()
            if not joined.empty:
                return joined["a"] * joined["b"], f"{pair1} * {pair2}", None

    return (
        pd.Series(dtype=float),
        "UNAVAILABLE",
        f"FX series {loc}->{base} unavailable; falling back to local currency returns.",
    )


def convert_prices_and_decompose(
    local_prices: pd.DataFrame,
    currency_map: Dict[str, str],
    base_currency: str,
    fx_series_map: Dict[str, pd.Series],
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, List[str]]:
    """
    Given aligned local prices, returns:
      - fx_adjusted_prices (in base_currency)
      - local_log_returns
      - fx_log_returns (aligned to local_prices index; 0 where same currency or missing)
      - warnings
    """
    warnings: List[str] = []
    base = base_currency.upper()
    adj_prices = pd.DataFrame(index=local_prices.index)
    fx_rates_df = pd.DataFrame(index=local_prices.index)

    for sym in local_prices.columns:
        loc_ccy = currency_map.get(sym, base).upper()
        if loc_ccy == base:
            adj_prices[sym] = local_prices[sym]
            fx_rates_df[sym] = 1.0
            continue
        fx_ser = fx_series_map.get(loc_ccy)
        if fx_ser is None or fx_ser.empty:
            warnings.append(
                f"No FX series for {loc_ccy}->{base}; {sym} kept in local currency."
            )
            adj_prices[sym] = local_prices[sym]
            fx_rates_df[sym] = 1.0
            continue
        s = fx_ser.copy()
        idx = pd.to_datetime(s.index)
        if idx.tz is not None:
            idx = idx.tz_convert("UTC").tz_localize(None)
        s.index = idx.normalize()
        s = s[~s.index.duplicated(keep="last")].sort_index()
        aligned_fx = s.reindex(local_prices.index).ffill().bfill()
        adj_prices[sym] = local_prices[sym] * aligned_fx
        fx_rates_df[sym] = aligned_fx

    local_ret = np.log(local_prices / local_prices.shift(1)).dropna()
    fx_ret = np.log(fx_rates_df / fx_rates_df.shift(1)).reindex(local_ret.index).fillna(0.0)
    return adj_prices, local_ret, fx_ret, warnings


def compute_fx_risk_breakdown(
    weights: Dict[str, float],
    local_returns: pd.DataFrame,
    fx_returns: pd.DataFrame,
    currency_map: Dict[str, str],
    base_currency: str,
    trading_days: int = 252,
) -> Dict[str, Any]:
    """
    Exact variance decomposition of FX-adjusted portfolio returns:
      r_port = r_local + r_fx
      Var(r_port) = Var(r_local) + Var(r_fx) + 2*Cov(r_local, r_fx)
    """
    syms = [s for s in local_returns.columns if s in weights]
    w = np.array([weights[s] for s in syms], dtype=float)
    r_loc = (local_returns[syms].values @ w)
    r_fx = (fx_returns[syms].reindex(local_returns.index).fillna(0.0).values @ w)
    r_tot = r_loc + r_fx

    var_loc = float(np.var(r_loc, ddof=1) * trading_days)
    var_fx = float(np.var(r_fx, ddof=1) * trading_days)
    cov_loc_fx = float(2.0 * np.cov(r_loc, r_fx, ddof=1)[0, 1] * trading_days)
    var_tot = max(float(np.var(r_tot, ddof=1) * trading_days), 1e-12)

    currency_exposure: Dict[str, float] = {}
    for sym in syms:
        ccy = currency_map.get(sym, base_currency).upper()
        currency_exposure[ccy] = currency_exposure.get(ccy, 0.0) + float(weights[sym])

    return {
        "base_currency": base_currency.upper(),
        "local_return_ann_pct": round(float(np.mean(r_loc) * trading_days * 100), 3),
        "fx_return_ann_pct": round(float(np.mean(r_fx) * trading_days * 100), 3),
        "total_return_ann_pct": round(float(np.mean(r_tot) * trading_days * 100), 3),
        "total_vol_ann_pct": round(float(np.sqrt(var_tot) * 100), 3),
        "local_vol_ann_pct": round(float(np.sqrt(max(var_loc, 0.0)) * 100), 3),
        "fx_vol_ann_pct": round(float(np.sqrt(max(var_fx, 0.0)) * 100), 3),
        "variance_share_pct": {
            "equity_local": round((var_loc / var_tot) * 100, 2),
            "fx_translation": round((var_fx / var_tot) * 100, 2),
            "equity_fx_covariance": round((cov_loc_fx / var_tot) * 100, 2),
        },
        "currency_exposure_pct": {
            k: round(v * 100, 2) for k, v in sorted(currency_exposure.items(), key=lambda x: -x[1])
        },
    }
