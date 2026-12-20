"""Multi-Scenario Comparison async jobs + PDF/Excel/Cheat-Sheet report export routes."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.api.routes_horizon import load_aligned_basket
from app.models.ardl import run_ardl_analysis
from app.models.backtest import run_backtest
from app.models.ml_models import run_ml_benchmark
from app.models.portfolio import run_portfolio_optimization
from app.services.calendar_service import AlignMethod, align_price_frames
from app.services.jobs import job_manager
from app.services.providers.manager import horizon_to_start_date, provider_manager
from app.services.region_registry import get_region, resolve_ticker_region
from app.services.report_service import (
    build_cheat_sheet_pdf,
    build_scenario_excel,
    build_scenario_pdf,
)

router = APIRouter(prefix="/api/scenario", tags=["scenario"])


class ScenarioRequest(BaseModel):
    symbols: List[str] = Field(..., min_length=2, max_length=12)
    horizons: List[str] = Field(default=["1Y", "5Y"], min_length=1, max_length=5)
    base_currency: str = "USD"
    use_fx_adjusted: bool = True
    align_method: AlignMethod = "inner"
    strategy: str = "sma_crossover"
    dependent_symbol: Optional[str] = None
    rf_pct: Optional[float] = None
    seed: int = 42


def _build_exec_summary(symbols: List[str], horizons: List[str], hdata: Dict[str, Any], base_ccy: str) -> str:
    parts = [f"Analyzed {len(symbols)} banks ({', '.join(symbols)}) across {len(horizons)} horizon(s) ({', '.join(horizons)}) in {base_ccy}."]
    best_sharpe = None
    best_h = None
    for h in horizons:
        pm = ((hdata.get(h) or {}).get("portfolio") or {}).get("metrics") or {}
        sh = pm.get("sharpe")
        if sh is not None and (best_sharpe is None or sh > best_sharpe):
            best_sharpe = sh
            best_h = h
    if best_h is not None:
        parts.append(f"Highest Max-Sharpe risk-adjusted portfolio occurred on the {best_h} horizon (Sharpe = {best_sharpe}).")
    if len(horizons) >= 2:
        w1 = ((hdata.get(horizons[0]) or {}).get("portfolio") or {}).get("weights") or {}
        w2 = ((hdata.get(horizons[-1]) or {}).get("portfolio") or {}).get("weights") or {}
        turnover = sum(abs(float(w1.get(s, 0)) - float(w2.get(s, 0))) for s in symbols) / 2.0 * 100
        parts.append(f"Optimal weight turnover between {horizons[0]} and {horizons[-1]} is {turnover:.1f}%, illustrating horizon sensitivity of bank allocations.")
    return " ".join(parts)


@router.post("/run")
def api_run_scenario(req: ScenarioRequest):
    syms = list(dict.fromkeys([s.strip().upper() for s in req.symbols if s.strip()]))
    if len(syms) < 2:
        raise HTTPException(status_code=400, detail="Select at least 2 banks.")
    horizons = list(dict.fromkeys([h.strip().upper() for h in req.horizons if h.strip()]))
    dep = (req.dependent_symbol or syms[0]).strip().upper()
    if dep not in syms:
        dep = syms[0]

    def worker(progress_cb):
        total = max(len(horizons), 1)
        hdata: Dict[str, dict] = {}
        first_meta = resolve_ticker_region(dep)
        rf_pct = req.rf_pct if req.rf_pct is not None else float((get_region(first_meta.get("region", "US")) or {}).get("risk_free_rate", {}).get("default_pct", 4.3))
        tx_bps = float(first_meta.get("default_tx_cost_bps", 5.0))
        slip_bps = float(first_meta.get("default_slippage_bps", 3.0))

        for i, h in enumerate(horizons):
            base_pct = int((i / total) * 90)
            progress_cb(base_pct + 5, f"[{h}] Aligning prices & FX...")
            bundle = load_aligned_basket(syms, h, req.base_currency, req.align_method)
            rets = bundle["fx_adjusted_returns"] if req.use_fx_adjusted else bundle["local_returns"]
            entry: dict = {"horizon": h, "warnings": bundle["warnings"]}

            # 1. Portfolio Optimization
            progress_cb(base_pct + int(20 / total), f"[{h}] Running Portfolio Optimization (8 methods)...")
            try:
                entry["portfolio"] = run_portfolio_optimization(
                    returns=rets,
                    method="max_sharpe",
                    rf_pct=rf_pct,
                    country_map=bundle["country_map"],
                    currency_map=bundle["currency_map"],
                    mc_sims=120,
                    mc_days=126,
                    seed=req.seed,
                )
            except Exception as exc:
                entry["portfolio"] = {"error": str(exc)}

            # 2. ARDL using remaining banks + regional benchmark
            progress_cb(base_pct + int(45 / total), f"[{h}] Running ARDL & Pesaran Bounds Test...")
            try:
                exogs = [s for s in bundle["local_prices"].columns if s != dep]
                if exogs:
                    entry["ardl"] = run_ardl_analysis(
                        df_levels=bundle["local_prices"],
                        dependent_col=dep,
                        exog_cols=exogs[:4],
                        max_p=3,
                        max_q=2,
                        ic="aic",
                        forecast_steps=8,
                    )
            except Exception as exc:
                entry["ardl"] = {"error": str(exc)}

            # 3. Backtesting
            progress_cb(base_pct + int(65 / total), f"[{h}] Backtesting {req.strategy} (t → t+1)...")
            try:
                dep_df, _ = provider_manager.get_history(dep, start=horizon_to_start_date(h), interval="1d")
                if dep_df is not None and not dep_df.empty:
                    entry["backtest"] = run_backtest(
                        df=dep_df,
                        strategy=req.strategy,
                        tx_cost_bps=tx_bps,
                        slippage_bps=slip_bps,
                        rf_pct=rf_pct,
                    )
            except Exception as exc:
                entry["backtest"] = {"error": str(exc)}

            # 4. ML Lab
            progress_cb(base_pct + int(80 / total), f"[{h}] Running ML TimeSeriesSplit benchmark...")
            try:
                dep_df, _ = provider_manager.get_history(dep, start=horizon_to_start_date(h), interval="1d")
                if dep_df is not None and not dep_df.empty:
                    entry["ml"] = run_ml_benchmark(dep_df, target_horizon=1, n_splits=4, seed=req.seed)
            except Exception as exc:
                entry["ml"] = {"error": str(exc)}

            hdata[h] = entry

        # Build compact weight drift matrix
        weight_matrix = []
        for s in syms:
            row: dict = {"symbol": s}
            for h in horizons:
                wm = ((hdata.get(h) or {}).get("portfolio") or {}).get("weights") or {}
                row[h] = round(float(wm.get(s, 0.0)) * 100, 2) if s in wm else None
            weight_matrix.append(row)

        summary = _build_exec_summary(syms, horizons, hdata, req.base_currency.upper())
        return {
            "symbols": syms,
            "dependent": dep,
            "horizons": horizons,
            "base_currency": req.base_currency.upper(),
            "use_fx_adjusted": req.use_fx_adjusted,
            "align_method": req.align_method,
            "strategy": req.strategy,
            "rf_pct": rf_pct,
            "seed": req.seed,
            "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "executive_summary": summary,
            "weight_matrix": weight_matrix,
            "horizons_data": hdata,
        }

    job_id = job_manager.create_and_submit(
        title=f"Multi-Scenario: {', '.join(syms[:4])} ({', '.join(horizons)})",
        fn=worker,
    )
    return {"job_id": job_id, "status": "queued"}


@router.get("/jobs")
def api_list_jobs():
    return {"jobs": job_manager.list_jobs()}


@router.get("/jobs/{job_id}")
def api_get_job(job_id: str):
    j = job_manager.get(job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Job not found.")
    return j


@router.get("/jobs/{job_id}/report.pdf")
def api_download_pdf(job_id: str):
    j = job_manager.get(job_id)
    if not j or j.get("status") != "completed" or not j.get("result"):
        raise HTTPException(status_code=404, detail="Completed scenario job not found.")
    pdf_bytes = build_scenario_pdf(j["result"])
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="bankquant_report_{job_id}.pdf"'},
    )


@router.get("/jobs/{job_id}/report.xlsx")
def api_download_excel(job_id: str):
    j = job_manager.get(job_id)
    if not j or j.get("status") != "completed" or not j.get("result"):
        raise HTTPException(status_code=404, detail="Completed scenario job not found.")
    xlsx_bytes = build_scenario_excel(j["result"])
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="bankquant_tables_{job_id}.xlsx"'},
    )


@router.get("/cheat-sheet.pdf")
def api_download_cheat_sheet():
    pdf_bytes = build_cheat_sheet_pdf()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="BankQuant_Methodology_Cheat_Sheet.pdf"'},
    )
