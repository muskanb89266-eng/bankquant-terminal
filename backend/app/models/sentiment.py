"""News Sentiment scorer per bank using RSS / NewsAPI + VADER sentiment."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import quote_plus

import httpx

from app.config import settings
from app.services.cache import cache
from app.services.region_registry import resolve_ticker_region

try:
    import feedparser
except Exception:
    feedparser = None

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    _vader = SentimentIntensityAnalyzer()
except Exception:
    _vader = None


def _score_text(text: str) -> float:
    if _vader is not None:
        return float(_vader.polarity_scores(text)["compound"])
    # Minimal keyword fallback if vaderSentiment not installed
    tl = text.lower()
    pos = sum(w in tl for w in ("profit", "surge", "beat", "growth", "upgrade", "strong", "dividend", "record"))
    neg = sum(w in tl for w in ("loss", "drop", "cut", "downgrade", "fine", "default", "miss", "risk", "lawsuit"))
    if pos + neg == 0:
        return 0.0
    return max(-1.0, min(1.0, (pos - neg) / (pos + neg)))


def _label(score: float) -> str:
    if score >= 0.15:
        return "Bullish"
    if score <= -0.15:
        return "Bearish"
    return "Neutral"


def fetch_bank_sentiment(symbol: str, force_refresh: bool = False) -> Dict[str, Any]:
    sym = symbol.strip().upper()
    cache_key = f"sentiment:{sym}"
    if not force_refresh:
        hit = cache.get(cache_key, allow_stale=False)
        if hit is not None:
            payload, meta = hit
            payload["cached_at"] = meta["cached_at"]
            return payload

    meta = resolve_ticker_region(sym)
    search_term = meta.get("name", sym)
    if search_term == sym:
        search_term = f"{sym} bank"

    articles: List[Dict[str, Any]] = []
    source_used = "google_news_rss"

    # Optional NewsAPI if user supplied key
    news_key = settings.get_key("NEWS_API_KEY")
    if news_key:
        try:
            with httpx.Client(timeout=8) as client:
                r = client.get(
                    "https://newsapi.org/v2/everything",
                    params={"q": search_term, "language": "en", "pageSize": 10, "sortBy": "publishedAt", "apiKey": news_key},
                )
                for a in (r.json().get("articles") or [])[:10]:
                    title = a.get("title") or ""
                    if not title:
                        continue
                    sc = _score_text(f"{title}. {a.get('description') or ''}")
                    articles.append({
                        "title": title,
                        "publisher": (a.get("source") or {}).get("name", "NewsAPI"),
                        "published": a.get("publishedAt"),
                        "url": a.get("url"),
                        "score": round(sc, 3),
                        "sentiment": _label(sc),
                    })
            source_used = "newsapi"
        except Exception:
            pass

    # Fallback: public Google News RSS feed (no API key required)
    if not articles and feedparser is not None:
        try:
            rss_url = f"https://news.google.com/rss/search?q={quote_plus(search_term + ' stock')}&hl=en-US&gl=US&ceid=US:en"
            feed = feedparser.parse(rss_url)
            for entry in (feed.entries or [])[:10]:
                title = getattr(entry, "title", "")
                if not title:
                    continue
                sc = _score_text(title)
                src = getattr(getattr(entry, "source", None), "title", None) or "Google News"
                articles.append({
                    "title": title,
                    "publisher": src,
                    "published": getattr(entry, "published", ""),
                    "url": getattr(entry, "link", ""),
                    "score": round(sc, 3),
                    "sentiment": _label(sc),
                })
        except Exception:
            pass

    if articles:
        avg_score = float(sum(a["score"] for a in articles) / len(articles))
        status = "LIVE"
    else:
        avg_score = 0.0
        status = "UNAVAILABLE"

    result = {
        "symbol": sym,
        "name": meta.get("name", sym),
        "query": search_term,
        "source": source_used,
        "status": status,
        "score": round(avg_score, 3),
        "label": _label(avg_score) if articles else "N/A",
        "article_count": len(articles),
        "articles": articles,
        "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    iso = cache.set(cache_key, "sentiment", result, settings.cache_ttl_news, source=source_used)
    result["cached_at"] = iso
    return result
