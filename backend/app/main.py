"""FastAPI application entrypoint for BankQuant Terminal."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_fundamentals,
    routes_horizon,
    routes_market,
    routes_ml,
    routes_scenario,
    routes_sentiment,
    routes_workspace,
    ws_live,
)
from app.config import settings
from app.services.cache import cache

app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="Global quantitative analysis platform for listed bank stocks.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all routers (Phases 1–4)
app.include_router(routes_market.router)
app.include_router(routes_horizon.router)
app.include_router(routes_ml.router)
app.include_router(routes_fundamentals.router)
app.include_router(routes_sentiment.router)
app.include_router(routes_scenario.router)
app.include_router(routes_workspace.router)
app.include_router(ws_live.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.version,
        "cache": cache.stats(),
        "disclaimer": "For educational/research purposes only. Not investment advice. Data may be delayed or inaccurate.",
    }
