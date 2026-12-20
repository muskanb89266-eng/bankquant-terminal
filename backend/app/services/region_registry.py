"""Config-driven global region registry, presets, crisis catalog, and market hours."""
from __future__ import annotations

from datetime import datetime, time, timezone
from functools import lru_cache
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import yaml

from app.config import CONFIG_DIR

try:
    import holidays as py_holidays
except Exception:
    py_holidays = None


@lru_cache(maxsize=1)
def load_regions() -> Dict[str, Dict[str, Any]]:
    data = yaml.safe_load((CONFIG_DIR / "regions.yaml").read_text(encoding="utf-8"))
    return data.get("regions", {})


@lru_cache(maxsize=1)
def load_presets() -> Dict[str, Dict[str, Any]]:
    data = yaml.safe_load((CONFIG_DIR / "presets.yaml").read_text(encoding="utf-8"))
    return data.get("presets", {})


@lru_cache(maxsize=1)
def load_crisis_events() -> Dict[str, Dict[str, Any]]:
    data = yaml.safe_load((CONFIG_DIR / "crisis_events.yaml").read_text(encoding="utf-8"))
    return data.get("events", {})


def get_region(region_code: str) -> Optional[Dict[str, Any]]:
    regions = load_regions()
    return regions.get(region_code.upper())


def list_regions() -> List[Dict[str, Any]]:
    out = []
    for code, cfg in load_regions().items():
        out.append({"code": code, **cfg})
    return out


def list_presets() -> List[Dict[str, Any]]:
    out = []
    for code, cfg in load_presets().items():
        out.append({"code": code, **cfg})
    return out


def build_ticker_index() -> Dict[str, Dict[str, Any]]:
    """Index all known preset tickers for instant universal search & metadata."""
    idx: Dict[str, Dict[str, Any]] = {}
    regions = load_regions()
    for preset in load_presets().values():
        for t in preset.get("tickers", []):
            sym = t["symbol"].upper()
            reg_cfg = regions.get(t["region"], {})
            idx[sym] = {
                **t,
                "symbol": sym,
                "flag": reg_cfg.get("flag", "🌐"),
                "locale": reg_cfg.get("locale", "en-US"),
                "currency_symbol": reg_cfg.get("currency_symbol", ""),
                "sector": "Banks",
                "benchmark": reg_cfg.get("benchmark_index", {}).get("symbol"),
            }
    return idx


def resolve_ticker_region(symbol: str) -> Dict[str, Any]:
    """Infer region, exchange, currency, flag, and sub-unit normalization from ticker."""
    sym = symbol.strip().upper()
    preset_idx = build_ticker_index()
    if sym in preset_idx:
        info = preset_idx[sym].copy()
        reg = get_region(info["region"]) or {}
        exch = _find_exchange(reg, info.get("exchange"))
        info["sub_unit_currency"] = exch.get("sub_unit_currency")
        info["sub_unit_divisor"] = exch.get("sub_unit_divisor", 1.0)
        info["timezone"] = exch.get("timezone", "America/New_York")
        info["region_name"] = reg.get("name", info["region"])
        info["fundamentals_profile"] = reg.get("fundamentals_profile", "universal")
        info["risk_free_rate_pct"] = reg.get("risk_free_rate", {}).get("default_pct", 4.0)
        info["default_tx_cost_bps"] = reg.get("default_tx_cost_bps", 5.0)
        info["default_slippage_bps"] = reg.get("default_slippage_bps", 3.0)
        return info

    # Match suffix from region registry (longest suffix first)
    candidates = []
    for reg_code, reg_cfg in load_regions().items():
        for exch in reg_cfg.get("exchanges", []):
            suf = exch.get("suffix", "")
            if suf:
                candidates.append((len(suf), suf.upper(), reg_code, reg_cfg, exch))
    candidates.sort(key=lambda x: -x[0])

    for _, suf, reg_code, reg_cfg, exch in candidates:
        if sym.endswith(suf):
            return {
                "symbol": sym,
                "name": sym,
                "region": reg_code,
                "region_name": reg_cfg.get("name", reg_code),
                "exchange": exch["code"],
                "currency": reg_cfg.get("currency", "USD"),
                "currency_symbol": reg_cfg.get("currency_symbol", ""),
                "flag": reg_cfg.get("flag", "🌐"),
                "locale": reg_cfg.get("locale", "en-US"),
                "sector": "Banks",
                "timezone": exch.get("timezone", "UTC"),
                "sub_unit_currency": exch.get("sub_unit_currency"),
                "sub_unit_divisor": exch.get("sub_unit_divisor", 1.0),
                "benchmark": reg_cfg.get("benchmark_index", {}).get("symbol"),
                "fundamentals_profile": reg_cfg.get("fundamentals_profile", "universal"),
                "risk_free_rate_pct": reg_cfg.get("risk_free_rate", {}).get("default_pct", 4.0),
                "default_tx_cost_bps": reg_cfg.get("default_tx_cost_bps", 5.0),
                "default_slippage_bps": reg_cfg.get("default_slippage_bps", 3.0),
            }

    # Special index mapping
    for reg_code, reg_cfg in load_regions().items():
        b_sym = (reg_cfg.get("benchmark_index") or {}).get("symbol", "").upper()
        br_sym = (reg_cfg.get("broad_index") or {}).get("symbol", "").upper()
        if sym in (b_sym, br_sym) and sym:
            exch = _find_exchange(reg_cfg, reg_cfg.get("default_exchange"))
            return {
                "symbol": sym,
                "name": reg_cfg.get("benchmark_index", {}).get("name", sym),
                "region": reg_code,
                "region_name": reg_cfg.get("name", reg_code),
                "exchange": exch.get("code", ""),
                "currency": reg_cfg.get("currency", "USD"),
                "currency_symbol": reg_cfg.get("currency_symbol", ""),
                "flag": reg_cfg.get("flag", "🌐"),
                "locale": reg_cfg.get("locale", "en-US"),
                "sector": "Index",
                "timezone": exch.get("timezone", "UTC"),
                "sub_unit_currency": None,
                "sub_unit_divisor": 1.0,
                "benchmark": sym,
                "fundamentals_profile": reg_cfg.get("fundamentals_profile", "universal"),
                "risk_free_rate_pct": reg_cfg.get("risk_free_rate", {}).get("default_pct", 4.0),
                "default_tx_cost_bps": reg_cfg.get("default_tx_cost_bps", 5.0),
                "default_slippage_bps": reg_cfg.get("default_slippage_bps", 3.0),
            }

    # Default fallback: US equity
    us = get_region("US") or {}
    return {
        "symbol": sym,
        "name": sym,
        "region": "US",
        "region_name": "United States",
        "exchange": "NYSE/NASDAQ",
        "currency": "USD",
        "currency_symbol": "$",
        "flag": "🇺🇸",
        "locale": "en-US",
        "sector": "Banks",
        "timezone": "America/New_York",
        "sub_unit_currency": None,
        "sub_unit_divisor": 1.0,
        "benchmark": "XLF",
        "fundamentals_profile": "us_eu",
        "risk_free_rate_pct": us.get("risk_free_rate", {}).get("default_pct", 4.3),
        "default_tx_cost_bps": 2.0,
        "default_slippage_bps": 2.0,
    }


def _find_exchange(region_cfg: Dict[str, Any], code: Optional[str]) -> Dict[str, Any]:
    exchanges = region_cfg.get("exchanges", [])
    if code:
        for e in exchanges:
            if e.get("code", "").upper() == code.upper():
                return e
    return exchanges[0] if exchanges else {}


def _is_holiday(holiday_country: Optional[str], dt_local: datetime) -> Optional[str]:
    if not holiday_country or py_holidays is None:
        return None
    try:
        hols = py_holidays.country_holidays(holiday_country, years=dt_local.year)
        name = hols.get(dt_local.date())
        return str(name) if name else None
    except Exception:
        return None


def get_exchange_status(exchange: Dict[str, Any], region_code: str, region_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Compute real-time open/closed state for an exchange."""
    tz_name = exchange.get("timezone", "UTC")
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    now_local = datetime.now(tz)

    open_h, open_m = [int(x) for x in exchange.get("open_time", "09:00").split(":")]
    close_h, close_m = [int(x) for x in exchange.get("close_time", "16:00").split(":")]
    open_t = time(open_h, open_m)
    close_t = time(close_h, close_m)

    trading_days = exchange.get("trading_days", [0, 1, 2, 3, 4])
    holiday_name = _is_holiday(exchange.get("holiday_country"), now_local)
    is_trading_day = now_local.weekday() in trading_days and holiday_name is None
    is_open = is_trading_day and (open_t <= now_local.time() < close_t)

    reason = "Trading session active"
    if not is_open:
        if holiday_name:
            reason = f"Holiday: {holiday_name}"
        elif now_local.weekday() not in trading_days:
            reason = "Weekend"
        elif now_local.time() < open_t:
            reason = f"Pre-open (opens {exchange.get('open_time')})"
        else:
            reason = f"After-hours (closed {exchange.get('close_time')})"

    return {
        "region": region_code,
        "region_name": region_cfg.get("name", region_code),
        "flag": region_cfg.get("flag", "🌐"),
        "exchange": exchange.get("code"),
        "exchange_name": exchange.get("name"),
        "currency": region_cfg.get("currency"),
        "timezone": tz_name,
        "local_time": now_local.strftime("%H:%M:%S"),
        "local_date": now_local.strftime("%Y-%m-%d"),
        "open_time": exchange.get("open_time"),
        "close_time": exchange.get("close_time"),
        "is_open": is_open,
        "status": "OPEN" if is_open else "CLOSED",
        "reason": reason,
    }


def get_all_market_statuses(region_codes: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    regions = load_regions()
    targets = [c.upper() for c in region_codes] if region_codes else list(regions.keys())
    statuses = []
    seen = set()
    for code in targets:
        if code in seen or code not in regions:
            continue
        seen.add(code)
        cfg = regions[code]
        exch = _find_exchange(cfg, cfg.get("default_exchange"))
        statuses.append(get_exchange_status(exch, code, cfg))
    return statuses


def get_crises_for_regions(region_codes: List[str]) -> List[Dict[str, Any]]:
    events = load_crisis_events()
    upper = {r.upper() for r in region_codes}
    out = []
    for ev in events.values():
        ev_regions = set(ev.get("regions", []))
        if "ALL" in ev_regions or bool(ev_regions & upper):
            out.append(ev)
    return out
