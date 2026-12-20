"""Capture a real, offline Demo Mode snapshot (4-bank cross-region, 1Y + 5Y) into backend/app/data/demo_snapshot.json."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.api.routes_horizon import load_aligned_basket
from app.config import settings
from app.models.ardl import run_ardl_analysis
from app.models.backtest import run_backtest
from app.models.ml_models import run_ml_benchmark
from app.models.portfolio import run_portfolio_optimization
from app.services.providers.manager import horizon_to_start_date, provider_manager


def capture_example(name: str, symbols: list[str], horizons: list[str], base_ccy: str, dep: str):
    print(f"Capturing {name}: {symbols} ({horizons}) in {base_ccy}...")
    hdata = {}
    for h in horizons:
        bundle = load_aligned_basket(symbols, h, base_ccy, "inner")
        rets = bundle["fx_adjusted_returns"]
        entry = {"horizon": h, "warnings": bundle["warnings"]}
        entry["portfolio"] = run_portfolio_optimization(
            rets,
            method="max_sharpe",
            rf_pct=4.3 if base_ccy == "USD" else 6.85,
            country_map=bundle["country_map"],
            currency_map=bundle["currency_map"],
            mc_sims=100,
            mc_days=120,
            seed=42,
        )
        exogs = [s for s in bundle["local_prices"].columns if s != dep][:3]
        if exogs:
            try:
                entry["ardl"] = run_ardl_analysis(bundle["local_prices"], dep, exogs, max_p=3, max_q=2)
            except Exception as e:
                entry["ardl"] = {"error": str(e)}
        df_dep, _ = provider_manager.get_history(dep, start=horizon_to_start_date(h), interval="1d")
        if not df_dep.empty:
            entry["backtest"] = run_backtest(df_dep, "sma_crossover", tx_cost_bps=5.0, slippage_bps=3.0)
            entry["ml"] = run_ml_benchmark(df_dep, target_horizon=1, n_splits=4, seed=42)
        hdata[h] = entry

    summary = (
        f"Offline snapshot of {len(symbols)} banks ({', '.join(symbols)}) across {', '.join(horizons)} in {base_ccy}. "
        f"1Y Sharpe={hdata['1Y']['portfolio']['metrics']['sharpe']} vs 5Y Sharpe={hdata['5Y']['portfolio']['metrics']['sharpe']}."
    )
    return {
        "symbols": symbols,
        "dependent": dep,
        "horizons": horizons,
        "base_currency": base_ccy,
        "use_fx_adjusted": True,
        "align_method": "inner",
        "strategy": "sma_crossover",
        "seed": 42,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "executive_summary": summary,
        "horizons_data": hdata,
    }


def main():
    snap_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cross = capture_example(
        "cross_region",
        ["HDFCBANK.NS", "JPM", "HSBA.L", "8306.T"],
        ["1Y", "5Y"],
        "USD",
        "JPM",
    )
    india = capture_example(
        "india_banks",
        ["HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS"],
        ["1Y", "5Y"],
        "INR",
        "HDFCBANK.NS",
    )
    payload = {
        "snapshot_date": snap_date,
        "status": "ready",
        "label": f"DEMO DATA (snapshot dated {snap_date})",
        "examples": {
            "cross_region": cross,
            "india_banks": india,
        },
    }
    settings.demo_snapshot_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved demo snapshot to {settings.demo_snapshot_file}")


if __name__ == "__main__":
    main()
