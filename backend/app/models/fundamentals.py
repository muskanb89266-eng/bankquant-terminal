"""Region-aware banking fundamentals overlay & Bank Health Score (0-100)."""
from __future__ import annotations

import json
from typing import Any, Dict, Optional

from app.config import settings
from app.services.providers.manager import provider_manager
from app.services.region_registry import resolve_ticker_region

BANK_FUNDAMENTAL_KEYS = [
    "nim", "gnpa", "nnpa", "casa", "car",
    "cet1", "npl", "nco", "efficiency_ratio", "tbv_per_share",
    "pb", "pe", "roe", "roa", "dividend_yield",
]


def _load_manual_store() -> Dict[str, Dict[str, Any]]:
    if settings.manual_fundamentals_file.exists():
        try:
            return json.loads(settings.manual_fundamentals_file.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_manual_fundamentals(symbol: str, values: Dict[str, Any]) -> Dict[str, Any]:
    sym = symbol.strip().upper()
    store = _load_manual_store()
    entry = store.get(sym, {})
    for k, v in values.items():
        if k in BANK_FUNDAMENTAL_KEYS:
            if v is None or v == "":
                entry.pop(k, None)
            else:
                try:
                    entry[k] = round(float(v), 3)
                except Exception:
                    continue
    store[sym] = entry
    settings.manual_fundamentals_file.write_text(json.dumps(store, indent=2), encoding="utf-8")
    return entry


def compute_bank_health_score(f: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute composite 0–100 Bank Health Score strictly from AVAILABLE metrics
    (never invents missing fields — rescales weights across present indicators).
    """
    scores = []  # list of (weight, 0..100 score, label)

    def _lin(val: Optional[float], bad: float, good: float, w: float, label: str):
        if val is None:
            return
        sc = max(0.0, min(100.0, (float(val) - bad) / (good - bad) * 100.0))
        scores.append((w, sc, label))

    _lin(f.get("roe"), 4.0, 18.0, 20.0, "ROE")
    _lin(f.get("roa"), 0.2, 1.8, 15.0, "ROA")
    _lin(f.get("nim"), 1.5, 4.5, 15.0, "NIM")
    _lin(f.get("cet1"), 9.0, 16.0, 18.0, "CET1")
    _lin(f.get("car"), 11.0, 18.0, 18.0, "CAR")
    _lin(f.get("casa"), 25.0, 55.0, 10.0, "CASA")
    # Lower is better for NPL / GNPA / NNPA / NCO / Efficiency Ratio / P/B
    _lin(f.get("gnpa"), 6.0, 1.0, 18.0, "GNPA")
    _lin(f.get("nnpa"), 2.5, 0.3, 12.0, "NNPA")
    _lin(f.get("npl"), 5.0, 0.5, 18.0, "NPL")
    _lin(f.get("nco"), 1.5, 0.1, 10.0, "NCO")
    _lin(f.get("efficiency_ratio"), 75.0, 42.0, 10.0, "Efficiency")
    _lin(f.get("pb"), 4.0, 1.0, 8.0, "P/B Valuation")

    if not scores:
        return {"score": None, "grade": "N/A", "metrics_used": [], "coverage_count": 0}

    total_w = sum(w for w, _, _ in scores)
    final = sum(w * sc for w, sc, _ in scores) / total_w
    if final >= 80:
        grade = "A (Strong)"
    elif final >= 65:
        grade = "B (Healthy)"
    elif final >= 50:
        grade = "C (Adequate)"
    else:
        grade = "D (Watch)"

    return {
        "score": round(final, 1),
        "grade": grade,
        "metrics_used": [lbl for _, _, lbl in scores],
        "coverage_count": len(scores),
    }


def get_enriched_fundamentals(symbol: str, force_refresh: bool = False) -> Dict[str, Any]:
    sym = symbol.strip().upper()
    meta = resolve_ticker_region(sym)
    raw, cache_meta = provider_manager.get_fundamentals_raw(sym, force_refresh=force_refresh)
    manual = _load_manual_store().get(sym, {})

    merged = dict(raw)
    sources = {"provider": cache_meta.get("source", "yfinance")}
    for k, v in manual.items():
        if v is not None:
            merged[k] = v
            sources["manual_override"] = True

    merged["symbol"] = sym
    merged["name"] = merged.get("name") or meta.get("name", sym)
    merged["region"] = meta.get("region")
    merged["exchange"] = meta.get("exchange")
    merged["currency"] = meta.get("currency")
    merged["flag"] = meta.get("flag")
    merged["profile"] = meta.get("fundamentals_profile", "universal")
    merged["cached_at"] = cache_meta.get("cached_at")
    merged["health"] = compute_bank_health_score(merged)
    merged["manual_fields"] = list(manual.keys())
    return merged
