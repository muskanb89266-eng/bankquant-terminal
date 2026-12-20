"""Model Confidence Meter aggregating Technical, ML, ARDL/Trend & Sentiment with disagreement metric."""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from app.models.ml_models import run_ml_benchmark
from app.models.sentiment import fetch_bank_sentiment
from app.models.technicals import compute_indicators


def compute_confidence_meter(symbol: str, df: pd.DataFrame) -> Dict[str, Any]:
    """
    Aggregates independent signal families on a [-100, +100] scale:
      - Technical Momentum (RSI, MACD, SMA20 vs SMA50)
      - ML Ensemble (TimeSeriesSplit probability UP)
      - Trend/Mean-Reversion Proxy (20d & 60d drift)
      - News Sentiment (VADER score)
    Also computes a Disagreement Index (0-100) warning when models conflict.
    """
    ind = compute_indicators(df)
    last = ind.iloc[-1]
    close = ind["Close"].astype(float)

    components: List[Dict[str, Any]] = []

    # 1. Technicals
    tech_pts = 0.0
    if pd.notna(last.get("SMA20")) and pd.notna(last.get("SMA50")):
        tech_pts += 40.0 if last["SMA20"] > last["SMA50"] else -40.0
    if pd.notna(last.get("MACD")) and pd.notna(last.get("MACD_SIGNAL")):
        tech_pts += 35.0 if last["MACD"] > last["MACD_SIGNAL"] else -35.0
    if pd.notna(last.get("RSI14")):
        rsi = float(last["RSI14"])
        if rsi < 35:
            tech_pts += 25.0  # oversold bounce tilt
        elif rsi > 70:
            tech_pts -= 25.0  # overbought caution
        else:
            tech_pts += (rsi - 50.0) * 0.6
    tech_score = max(-100.0, min(100.0, tech_pts))
    components.append({"name": "Technicals", "score": round(tech_score, 1), "weight": 0.30})

    # 2. ML Ensemble
    ml_score = 0.0
    try:
        ml_res = run_ml_benchmark(df, target_horizon=1, n_splits=3)
        prob_up = float(ml_res.get("ensemble_prob_up", 0.5))
        ml_score = max(-100.0, min(100.0, (prob_up - 0.5) * 200.0 * 2.0))
        ml_note = f"Ensemble P(UP) = {prob_up*100:.1f}%"
    except Exception:
        ml_note = "Insufficient data"
    components.append({"name": "ML Ensemble", "score": round(ml_score, 1), "weight": 0.35, "note": ml_note})

    # 3. Medium-Term Trend (ARDL drift proxy)
    r20 = float(np.log(close.iloc[-1] / close.iloc[-21])) if len(close) > 21 else 0.0
    r60 = float(np.log(close.iloc[-1] / close.iloc[-61])) if len(close) > 61 else r20
    trend_score = max(-100.0, min(100.0, (0.5 * r20 + 0.5 * r60) * 500.0))
    components.append({"name": "Trend / ARDL", "score": round(trend_score, 1), "weight": 0.20, "note": f"20d {r20*100:+.1f}% · 60d {r60*100:+.1f}%"})

    # 4. News Sentiment
    sent_res = fetch_bank_sentiment(symbol)
    sent_score = float(sent_res.get("score", 0.0)) * 100.0 if sent_res.get("status") == "LIVE" else 0.0
    sent_w = 0.15 if sent_res.get("status") == "LIVE" else 0.0
    components.append({
        "name": "News Sentiment",
        "score": round(sent_score, 1),
        "weight": sent_w,
        "note": f"{sent_res.get('label', 'N/A')} ({sent_res.get('article_count', 0)} articles)",
    })

    # Weighted composite
    tot_w = sum(c["weight"] for c in components) or 1.0
    composite = sum(c["score"] * c["weight"] for c in components) / tot_w

    active_scores = [c["score"] for c in components if c["weight"] > 0]
    disagreement = float(np.std(active_scores)) if len(active_scores) >= 2 else 0.0
    high_disagreement = disagreement >= 35.0

    if composite >= 45:
        verdict = "Strong Buy"
    elif composite >= 15:
        verdict = "Buy"
    elif composite > -15:
        verdict = "Hold / Neutral"
    elif composite > -45:
        verdict = "Sell"
    else:
        verdict = "Strong Sell"

    return {
        "symbol": symbol.upper(),
        "score": round(composite, 1),
        "verdict": verdict,
        "disagreement_index": round(disagreement, 1),
        "high_disagreement": high_disagreement,
        "disagreement_note": (
            "Signals strongly conflict — reduce conviction and inspect individual modules."
            if high_disagreement
            else "Signals are reasonably aligned."
        ),
        "components": components,
    }
