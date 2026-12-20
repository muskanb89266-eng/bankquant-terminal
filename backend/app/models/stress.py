"""Historical crisis replay & custom macro shock stress testing engine."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.services.region_registry import get_crises_for_regions, resolve_ticker_region


def replay_historical_crises(
    price_history_map: Dict[str, pd.DataFrame],
    weights: Dict[str, float],
    regions: List[str],
) -> List[Dict[str, Any]]:
    """Compute actual portfolio and per-bank drawdowns across region-relevant crises."""
    events = get_crises_for_regions(regions)
    results: List[Dict[str, Any]] = []

    for ev in events:
        start_dt = pd.to_datetime(ev["start"])
        end_dt = pd.to_datetime(ev["end"])
        bank_impacts: Dict[str, Optional[float]] = {}
        weighted_sum = 0.0
        covered_weight = 0.0

        for sym, df in price_history_map.items():
            if df is None or df.empty:
                bank_impacts[sym] = None
                continue
            s = df["Close"].copy()
            idx = pd.to_datetime(s.index)
            if idx.tz is not None:
                idx = idx.tz_convert("UTC").tz_localize(None)
            s.index = idx.normalize()
            win = s.loc[(s.index >= start_dt) & (s.index <= end_dt)].dropna()
            if len(win) < 2:
                bank_impacts[sym] = None
                continue
            ret_pct = float((win.iloc[-1] / win.iloc[0] - 1.0) * 100.0)
            bank_impacts[sym] = round(ret_pct, 2)
            w = float(weights.get(sym, 0.0))
            weighted_sum += w * ret_pct
            covered_weight += w

        port_ret = round(weighted_sum / covered_weight, 2) if covered_weight > 0 else None
        results.append({
            "id": ev["id"],
            "name": ev["name"],
            "start": ev["start"],
            "end": ev["end"],
            "description": ev["description"],
            "portfolio_impact_pct": port_ret,
            "coverage_pct": round(covered_weight * 100, 1),
            "bank_impacts_pct": bank_impacts,
            "status": "HISTORICAL" if port_ret is not None else "NO_HISTORY",
        })
    return results


def apply_custom_shock(
    symbols: List[str],
    weights: Dict[str, float],
    base_currency: str = "USD",
    rate_bps: float = 0.0,
    npa_bps: float = 0.0,
    fx_shock_pct: float = 0.0,
    equity_beta_map: Optional[Dict[str, float]] = None,
    market_shock_pct: float = 0.0,
) -> Dict[str, Any]:
    """
    Linearized bank stress test model:
      - Rate shock: net sensitivity combining duration mark-to-market loss vs NIM expansion proxy
      - NPA/Credit shock: higher non-performing assets hit bank equity (~ -0.055% per +10bps NPA)
      - FX shock: applied directly to non-base-currency holdings
      - Market shock: beta-scaled equity drawdown
    """
    per_bank = []
    port_total = 0.0
    for sym in symbols:
        meta = resolve_ticker_region(sym)
        w = float(weights.get(sym, 1.0 / len(symbols)))
        beta = float((equity_beta_map or {}).get(sym, 1.1))
        # Rate shock sensitivity: sharp hikes (>0) hurt bond book/funding slightly; large cuts hurt NIM
        rate_impact = -0.025 * (rate_bps / 10.0) if rate_bps > 0 else -0.015 * (abs(rate_bps) / 10.0)
        # NPA credit cost shock (always negative when npa_bps > 0)
        npa_impact = -0.08 * (npa_bps / 10.0)
        # FX translation shock applies to foreign currency exposures
        fx_impact = fx_shock_pct if meta.get("currency", "USD").upper() != base_currency.upper() else 0.0
        mkt_impact = market_shock_pct * beta
        total = rate_impact + npa_impact + fx_impact + mkt_impact
        contrib = w * total
        port_total += contrib
        per_bank.append({
            "symbol": sym,
            "region": meta.get("region"),
            "currency": meta.get("currency"),
            "weight_pct": round(w * 100, 2),
            "rate_impact_pct": round(rate_impact, 2),
            "npa_impact_pct": round(npa_impact, 2),
            "fx_impact_pct": round(fx_impact, 2),
            "market_impact_pct": round(mkt_impact, 2),
            "total_impact_pct": round(total, 2),
            "portfolio_contrib_pct": round(contrib, 2),
        })

    return {
        "assumptions": {
            "rate_bps": rate_bps,
            "npa_bps": npa_bps,
            "fx_shock_pct": fx_shock_pct,
            "market_shock_pct": market_shock_pct,
            "base_currency": base_currency.upper(),
        },
        "portfolio_impact_pct": round(port_total, 2),
        "per_bank": per_bank,
        "methodology_note": "Illustrative linearized factor shock (educational approximation; not a regulatory ICAAP/CCAR stress model).",
    }
