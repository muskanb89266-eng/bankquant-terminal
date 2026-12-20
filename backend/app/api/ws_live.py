"""Real-time WebSocket quote streamer with honest status badges & latency reporting."""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.providers.manager import provider_manager
from app.services.region_registry import get_exchange_status, get_region, resolve_ticker_region

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/live/{symbol}")
async def ws_live_quote(websocket: WebSocket, symbol: str):
    """
    Streams quote updates for any listed bank ticker at the fastest rate
    the upstream data source safely allows (~3s polling for public feeds,
    faster when a live broker API is configured). Never fabricates ticks.
    """
    await websocket.accept()
    sym = symbol.strip().upper()
    info = resolve_ticker_region(sym)
    reg = get_region(info.get("region", "US")) or {}
    exch_list = reg.get("exchanges", [])
    exch = next((e for e in exch_list if e.get("code") == info.get("exchange")), exch_list[0] if exch_list else {})

    try:
        # Allow client to send {"symbol": "..."} to switch streams cleanly
        poll_interval = 3.0
        while True:
            t0 = time.perf_counter()
            mkt = get_exchange_status(exch, info.get("region", "US"), reg) if exch else {"is_open": False, "status": "CLOSED"}
            quote = await asyncio.to_thread(provider_manager.get_quote, sym, bool(mkt.get("is_open")))
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)

            payload = {
                "type": "tick",
                "symbol": sym,
                "quote": quote,
                "latency_ms": latency_ms,
                "market_status": mkt.get("status", "CLOSED"),
                "market_reason": mkt.get("reason", ""),
                "local_time": mkt.get("local_time"),
                "feed_status": quote.get("feed_status", "DELAYED"),
                "server_time": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            }
            await websocket.send_json(payload)

            # Adaptive cadence: 10s when market closed to avoid hammering upstream
            poll_interval = 3.0 if mkt.get("is_open") else 10.0
            try:
                msg = await asyncio.wait_for(websocket.receive_json(), timeout=poll_interval)
                if isinstance(msg, dict) and msg.get("symbol"):
                    sym = str(msg["symbol"]).strip().upper()
                    info = resolve_ticker_region(sym)
                    reg = get_region(info.get("region", "US")) or {}
                    exch_list = reg.get("exchanges", [])
                    exch = next((e for e in exch_list if e.get("code") == info.get("exchange")), exch_list[0] if exch_list else {})
            except asyncio.TimeoutError:
                pass
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
