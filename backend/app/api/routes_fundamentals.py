"""Region-aware banking fundamentals, manual override, CSV upload & Bank Health Score routes."""
from __future__ import annotations

import csv
import io
from typing import Any, Dict, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

from app.models.fundamentals import (
    BANK_FUNDAMENTAL_KEYS,
    get_enriched_fundamentals,
    save_manual_fundamentals,
)

router = APIRouter(prefix="/api/fundamentals", tags=["fundamentals"])


class ManualFundamentalsRequest(BaseModel):
    symbol: str
    values: Dict[str, Optional[float]]


@router.get("/batch")
def api_fundamentals_batch(
    symbols: str = Query(..., description="Comma-separated bank tickers"),
    refresh: bool = False,
):
    sym_list = [s.strip().upper() for s in symbols.split(",") if s.strip()][:20]
    rows = [get_enriched_fundamentals(sym, force_refresh=refresh) for sym in sym_list]
    return {"fields": BANK_FUNDAMENTAL_KEYS, "banks": rows}


@router.post("/manual")
def api_fundamentals_manual(req: ManualFundamentalsRequest):
    saved = save_manual_fundamentals(req.symbol, req.values)
    enriched = get_enriched_fundamentals(req.symbol)
    return {"saved": saved, "bank": enriched}


@router.post("/upload-csv")
async def api_fundamentals_csv(file: UploadFile = File(...)):
    """Upload CSV with columns: symbol,<fundamental_field>,... (missing cells ignored)."""
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames or "symbol" not in [f.strip().lower() for f in reader.fieldnames]:
        raise HTTPException(status_code=400, detail="CSV must include a 'symbol' header column.")

    updated = []
    for row in reader:
        norm = {k.strip().lower(): v.strip() if isinstance(v, str) else v for k, v in row.items() if k}
        sym = norm.get("symbol", "").upper()
        if not sym:
            continue
        vals: Dict[str, Any] = {}
        for k in BANK_FUNDAMENTAL_KEYS:
            raw_v = norm.get(k)
            if raw_v not in (None, "", "N/A", "na", "null"):
                try:
                    vals[k] = float(str(raw_v).replace("%", "").strip())
                except Exception:
                    continue
        if vals:
            save_manual_fundamentals(sym, vals)
            updated.append({"symbol": sym, "fields": list(vals.keys())})
    return {"updated_count": len(updated), "updated": updated}
