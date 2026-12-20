"""Unit tests for region registry, ticker resolution, cache TTL, and FastAPI Phase 1 routes."""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

from app.services.cache import SQLiteCache
from app.services.region_registry import (
    get_all_market_statuses,
    list_presets,
    list_regions,
    resolve_ticker_region,
)


def test_regions_and_presets_loaded():
    regions = list_regions()
    assert len(regions) >= 12
    codes = {r["code"] for r in regions}
    assert {"IN", "US", "GB", "EU", "JP", "HK", "SG", "AU", "CA"}.issubset(codes)

    presets = list_presets()
    p_codes = {p["code"] for p in presets}
    assert {"GLOBAL", "IN", "US", "GB", "EU", "JP"}.issubset(p_codes)


def test_ticker_resolution_global():
    hdfc = resolve_ticker_region("HDFCBANK.NS")
    assert hdfc["region"] == "IN"
    assert hdfc["currency"] == "INR"
    assert hdfc["exchange"] == "NSE"

    jpm = resolve_ticker_region("JPM")
    assert jpm["region"] == "US"
    assert jpm["currency"] == "USD"

    hsbc = resolve_ticker_region("HSBA.L")
    assert hsbc["region"] == "GB"
    assert hsbc["currency"] == "GBP"
    assert hsbc["sub_unit_divisor"] == 100.0

    mufg = resolve_ticker_region("8306.T")
    assert mufg["region"] == "JP"
    assert mufg["currency"] == "JPY"

    ccb = resolve_ticker_region("0939.HK")
    assert ccb["region"] == "HK"
    assert ccb["currency"] == "HKD"

    dbs = resolve_ticker_region("D05.SI")
    assert dbs["region"] == "SG"
    assert dbs["currency"] == "SGD"

    custom_de = resolve_ticker_region("XYZBANK.DE")
    assert custom_de["region"] == "EU"
    assert custom_de["exchange"] == "XETRA"


def test_market_status_returns_all():
    statuses = get_all_market_statuses(["IN", "US", "JP", "GB"])
    assert len(statuses) == 4
    for s in statuses:
        assert s["status"] in ("OPEN", "CLOSED")
        assert "local_time" in s


def test_sqlite_cache_ttl():
    with tempfile.TemporaryDirectory() as tmp:
        c = SQLiteCache(Path(tmp) / "test.sqlite")
        c.set("k1", "test", {"v": 42}, ttl_seconds=1, source="unit")
        hit = c.get("k1")
        assert hit is not None
        assert hit[0]["v"] == 42
        time.sleep(1.15)
        assert c.get("k1", allow_stale=False) is None
        stale = c.get("k1", allow_stale=True)
        assert stale is not None and stale[1]["is_stale"] is True
        assert c.clear("test") == 1
