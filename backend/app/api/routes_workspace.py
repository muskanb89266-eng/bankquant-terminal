"""Workspace routes: Settings/API keys, Cache stats/clear, Demo Mode, Sessions, Paper Trading & Alerts."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.services.cache import cache
from app.services.providers.manager import provider_manager

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


def _read_json(path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def _write_json(path, data):
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


# --- Settings & Cache ---
class SettingsUpdateRequest(BaseModel):
    keys: Dict[str, Optional[str]]


@router.get("/settings")
def api_get_settings():
    return {
        "api_keys": settings.get_masked_keys(),
        "providers": provider_manager.list_provider_status(),
        "cache": cache.stats(),
    }


@router.post("/settings")
def api_save_settings(req: SettingsUpdateRequest):
    settings.save_runtime_keys(req.keys)
    return {
        "saved": True,
        "api_keys": settings.get_masked_keys(),
        "providers": provider_manager.list_provider_status(),
    }


@router.post("/cache/clear")
def api_clear_cache(category: Optional[str] = None):
    deleted = cache.clear(category=category)
    return {"deleted_entries": deleted, "cache": cache.stats()}


# --- Demo Mode Snapshot ---
@router.get("/demo")
def api_demo_snapshot():
    if settings.demo_snapshot_file.exists():
        try:
            return json.loads(settings.demo_snapshot_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    # Minimal safe fallback metadata before snapshot script runs
    return {
        "snapshot_date": None,
        "status": "pending",
        "message": "Demo snapshot has not been captured yet.",
        "examples": {},
    }


# --- Sessions (Save/Load JSON) ---
class SessionSaveRequest(BaseModel):
    name: str
    config: Dict[str, Any]


@router.get("/sessions")
def api_list_sessions():
    return {"sessions": _read_json(settings.sessions_file, {})}


@router.post("/sessions")
def api_save_session(req: SessionSaveRequest):
    sessions = _read_json(settings.sessions_file, {})
    sessions[req.name.strip()] = {
        "name": req.name.strip(),
        "saved_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "config": req.config,
    }
    _write_json(settings.sessions_file, sessions)
    return {"saved": True, "sessions": sessions}


@router.delete("/sessions/{name}")
def api_delete_session(name: str):
    sessions = _read_json(settings.sessions_file, {})
    sessions.pop(name, None)
    _write_json(settings.sessions_file, sessions)
    return {"deleted": True, "sessions": sessions}


# --- Paper Trading ---
class PaperTradeRequest(BaseModel):
    symbol: str
    side: str  # BUY or SELL
    quantity: float
    price: Optional[float] = None


def _default_paper(capital: float = 100000.0) -> Dict[str, Any]:
    return {
        "base_currency": "USD",
        "initial_capital": capital,
        "cash": capital,
        "positions": {},  # symbol -> {qty, avg_cost}
        "trades": [],
        "equity_history": [
            {"timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), "equity": capital}
        ],
    }


@router.get("/paper")
def api_get_paper():
    state = _read_json(settings.paper_file, _default_paper())
    positions_view = []
    market_val = 0.0
    for sym, pos in state.get("positions", {}).items():
        qty = float(pos["qty"])
        avg_cost = float(pos["avg_cost"])
        q = provider_manager.get_quote(sym)
        live_px = float(q.get("price") or avg_cost)
        mv = qty * live_px
        unreal = (live_px - avg_cost) * qty
        unreal_pct = ((live_px / avg_cost) - 1.0) * 100.0 if avg_cost else 0.0
        market_val += mv
        positions_view.append({
            "symbol": sym,
            "qty": round(qty, 4),
            "avg_cost": round(avg_cost, 4),
            "current_price": round(live_px, 4),
            "market_value": round(mv, 2),
            "unrealized_pnl": round(unreal, 2),
            "unrealized_pnl_pct": round(unreal_pct, 2),
            "currency": q.get("currency", "USD"),
            "feed_status": q.get("feed_status", "DELAYED"),
        })
    total_eq = float(state["cash"]) + market_val
    return {
        **state,
        "market_value": round(market_val, 2),
        "total_equity": round(total_eq, 2),
        "total_pnl": round(total_eq - float(state["initial_capital"]), 2),
        "total_pnl_pct": round((total_eq / float(state["initial_capital"]) - 1.0) * 100.0, 2),
        "positions_view": positions_view,
    }


@router.post("/paper/trade")
def api_paper_trade(req: PaperTradeRequest):
    side = req.side.upper()
    if side not in ("BUY", "SELL"):
        raise HTTPException(status_code=400, detail="Side must be BUY or SELL.")
    if req.quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be > 0.")

    sym = req.symbol.strip().upper()
    px = req.price
    if px is None:
        q = provider_manager.get_quote(sym)
        px = q.get("price")
    if not px or px <= 0:
        raise HTTPException(status_code=400, detail=f"Could not determine quote price for {sym}.")
    px = float(px)

    state = _read_json(settings.paper_file, _default_paper())
    cost = px * req.quantity
    positions = state.setdefault("positions", {})

    if side == "BUY":
        if cost > state["cash"]:
            raise HTTPException(status_code=400, detail=f"Insufficient cash ({state['cash']:.2f} available, need {cost:.2f}).")
        state["cash"] = round(state["cash"] - cost, 2)
        if sym in positions:
            old_q = positions[sym]["qty"]
            old_c = positions[sym]["avg_cost"]
            new_q = old_q + req.quantity
            positions[sym] = {"qty": new_q, "avg_cost": (old_q * old_c + cost) / new_q}
        else:
            positions[sym] = {"qty": req.quantity, "avg_cost": px}
    else:
        if sym not in positions or positions[sym]["qty"] < req.quantity:
            raise HTTPException(status_code=400, detail=f"Insufficient shares of {sym} to sell.")
        state["cash"] = round(state["cash"] + cost, 2)
        rem = positions[sym]["qty"] - req.quantity
        if rem <= 1e-6:
            positions.pop(sym, None)
        else:
            positions[sym]["qty"] = rem

    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    state.setdefault("trades", []).append({
        "id": str(uuid.uuid4())[:8],
        "timestamp": now_iso,
        "symbol": sym,
        "side": side,
        "quantity": req.quantity,
        "price": round(px, 4),
        "value": round(cost, 2),
    })

    # Snapshot equity curve point
    mv = 0.0
    for s, p in positions.items():
        qp = provider_manager.get_quote(s).get("price") or p["avg_cost"]
        mv += float(p["qty"]) * float(qp)
    state.setdefault("equity_history", []).append({"timestamp": now_iso, "equity": round(state["cash"] + mv, 2)})
    _write_json(settings.paper_file, state)
    return api_get_paper()


@router.post("/paper/reset")
def api_paper_reset(capital: float = 100000.0):
    state = _default_paper(capital)
    _write_json(settings.paper_file, state)
    return api_get_paper()


# --- Alerts ---
class AlertCreateRequest(BaseModel):
    symbol: str
    condition: str  # price_above | price_below | change_pct_above | change_pct_below
    threshold: float
    note: str = ""


@router.get("/alerts")
def api_list_alerts():
    return {"alerts": _read_json(settings.alerts_file, [])}


@router.post("/alerts")
def api_add_alert(req: AlertCreateRequest):
    alerts = _read_json(settings.alerts_file, [])
    alert = {
        "id": str(uuid.uuid4())[:8],
        "symbol": req.symbol.strip().upper(),
        "condition": req.condition,
        "threshold": req.threshold,
        "note": req.note,
        "triggered": False,
        "last_value": None,
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    alerts.append(alert)
    _write_json(settings.alerts_file, alerts)
    return {"alert": alert, "alerts": alerts}


@router.delete("/alerts/{alert_id}")
def api_delete_alert(alert_id: str):
    alerts = [a for a in _read_json(settings.alerts_file, []) if a.get("id") != alert_id]
    _write_json(settings.alerts_file, alerts)
    return {"alerts": alerts}


@router.post("/alerts/evaluate")
def api_eval_alerts():
    alerts = _read_json(settings.alerts_file, [])
    for a in alerts:
        q = provider_manager.get_quote(a["symbol"])
        cond = a["condition"]
        thr = float(a["threshold"])
        if cond in ("price_above", "price_below") and q.get("price") is not None:
            v = float(q["price"])
            a["last_value"] = v
            a["triggered"] = (v >= thr) if cond == "price_above" else (v <= thr)
        elif cond in ("change_pct_above", "change_pct_below") and q.get("change_pct") is not None:
            v = float(q["change_pct"])
            a["last_value"] = v
            a["triggered"] = (v >= thr) if cond == "change_pct_above" else (v <= thr)
    _write_json(settings.alerts_file, alerts)
    return {"alerts": alerts}
