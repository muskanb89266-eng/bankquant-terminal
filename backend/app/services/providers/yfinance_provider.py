"""Primary yfinance provider adapter with sub-unit normalization & defensive error handling."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import yfinance as yf

from app.services.currency_service import normalize_sub_unit_prices
from app.services.providers.base import MarketDataProvider
from app.services.region_registry import resolve_ticker_region


class YFinanceProvider(MarketDataProvider):
    name = "yfinance"
    requires_api_key = False

    def is_configured(self) -> bool:
        return True

    def _normalize_df(self, df: pd.DataFrame, symbol: str) -> pd.DataFrame:
        if df is None or df.empty:
            return pd.DataFrame()
        out = df.copy()
        if isinstance(out.columns, pd.MultiIndex):
            out.columns = out.columns.get_level_values(0)
        keep = [c for c in ("Open", "High", "Low", "Close", "Adj Close", "Volume") if c in out.columns]
        out = out[keep].copy()
        if "Close" not in out.columns and "Adj Close" in out.columns:
            out["Close"] = out["Adj Close"]
        out.dropna(subset=["Close"], inplace=True)
        # Normalize pence/cents (e.g. LSE GBp, JSE ZAc) for equity tickers
        if not symbol.endswith("=X") and not symbol.startswith("^"):
            info = resolve_ticker_region(symbol)
            div = float(info.get("sub_unit_divisor") or 1.0)
            if div > 1.0:
                out = normalize_sub_unit_prices(out, div)
        return out

    def fetch_history(
        self,
        symbol: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        interval: str = "1d",
        period: Optional[str] = None,
    ) -> pd.DataFrame:
        sym = symbol.strip().upper()
        ticker = yf.Ticker(sym)
        kwargs: Dict[str, Any] = {"interval": interval, "auto_adjust": True, "actions": False}
        if period:
            kwargs["period"] = period
        else:
            if start:
                kwargs["start"] = start
            if end:
                kwargs["end"] = end
            if not start and not end:
                kwargs["period"] = "1y"
        df = ticker.history(**kwargs)
        return self._normalize_df(df, sym)

    def fetch_quote(self, symbol: str) -> Dict[str, Any]:
        sym = symbol.strip().upper()
        meta = resolve_ticker_region(sym)
        div = float(meta.get("sub_unit_divisor") or 1.0)
        ticker = yf.Ticker(sym)

        price = None
        prev_close = None
        day_high = None
        day_low = None
        open_px = None
        volume = None
        bid = None
        ask = None
        market_cap = None
        currency = meta.get("currency", "USD")

        try:
            fi = ticker.fast_info
            price = getattr(fi, "last_price", None)
            prev_close = getattr(fi, "previous_close", None)
            day_high = getattr(fi, "day_high", None)
            day_low = getattr(fi, "day_low", None)
            open_px = getattr(fi, "open", None)
            volume = getattr(fi, "last_volume", None)
            market_cap = getattr(fi, "market_cap", None)
            raw_ccy = getattr(fi, "currency", None)
            if raw_ccy:
                if raw_ccy in ("GBp", "GBX", "ZAc"):
                    currency = "GBP" if raw_ccy.startswith("GB") else "ZAR"
                else:
                    currency = raw_ccy
        except Exception:
            pass

        # Pull recent intraday/daily bar if fast_info lacked fields
        if price is None or prev_close is None:
            hist = ticker.history(period="5d", interval="1d", auto_adjust=False)
            if hist is not None and not hist.empty:
                last_row = hist.iloc[-1]
                price = price if price is not None else float(last_row["Close"])
                day_high = day_high if day_high is not None else float(last_row["High"])
                day_low = day_low if day_low is not None else float(last_row["Low"])
                open_px = open_px if open_px is not None else float(last_row["Open"])
                volume = volume if volume is not None else float(last_row["Volume"])
                if len(hist) >= 2:
                    prev_close = prev_close if prev_close is not None else float(hist.iloc[-2]["Close"])
                else:
                    prev_close = price

        # Normalize sub-unit currency (GBp -> GBP, ZAc -> ZAR)
        def _scale(v: Any) -> Optional[float]:
            if v is None:
                return None
            try:
                f = float(v)
                if pd.isna(f):
                    return None
                return f / div if div > 1.0 else f
            except Exception:
                return None

        price_s = _scale(price)
        prev_s = _scale(prev_close)
        change = (price_s - prev_s) if (price_s is not None and prev_s is not None) else None
        change_pct = (change / prev_s * 100.0) if (change is not None and prev_s) else None

        return {
            "symbol": sym,
            "name": meta.get("name", sym),
            "region": meta.get("region"),
            "exchange": meta.get("exchange"),
            "flag": meta.get("flag"),
            "locale": meta.get("locale"),
            "currency": currency,
            "price": round(price_s, 4) if price_s is not None else None,
            "previous_close": round(prev_s, 4) if prev_s is not None else None,
            "open": round(_scale(open_px), 4) if _scale(open_px) is not None else None,
            "day_high": round(_scale(day_high), 4) if _scale(day_high) is not None else None,
            "day_low": round(_scale(day_low), 4) if _scale(day_low) is not None else None,
            "volume": int(volume) if volume is not None and not pd.isna(volume) else None,
            "bid": bid,
            "ask": ask,
            "change": round(change, 4) if change is not None else None,
            "change_pct": round(change_pct, 4) if change_pct is not None else None,
            "market_cap": float(market_cap) if market_cap else None,
            "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "source": "yfinance",
        }

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        try:
            s = yf.Search(query, max_results=limit)
            quotes = getattr(s, "quotes", None) or []
            results = []
            for q in quotes[:limit]:
                sym = q.get("symbol")
                if not sym:
                    continue
                meta = resolve_ticker_region(sym)
                results.append(
                    {
                        "symbol": sym,
                        "name": q.get("longname") or q.get("shortname") or meta.get("name", sym),
                        "region": meta.get("region"),
                        "exchange": q.get("exchDisp") or meta.get("exchange"),
                        "currency": meta.get("currency"),
                        "flag": meta.get("flag"),
                        "locale": meta.get("locale"),
                        "sector": q.get("sector") or q.get("quoteType") or "Equity",
                        "source": "yfinance",
                    }
                )
            return results
        except Exception:
            return []

    def fetch_fundamentals(self, symbol: str) -> Dict[str, Any]:
        sym = symbol.strip().upper()
        info: Dict[str, Any] = {}
        try:
            t = yf.Ticker(sym)
            info = t.info or {}
        except Exception:
            info = {}

        def _pct(val: Any) -> Optional[float]:
            if val is None or isinstance(val, bool):
                return None
            try:
                f = float(val)
                return round(f * 100.0, 2) if abs(f) < 5 else round(f, 2)
            except Exception:
                return None

        def _num(val: Any, dec: int = 2) -> Optional[float]:
            if val is None or isinstance(val, bool):
                return None
            try:
                f = float(val)
                return None if pd.isna(f) else round(f, dec)
            except Exception:
                return None

        return {
            "symbol": sym,
            "name": info.get("longName") or info.get("shortName") or sym,
            "pb": _num(info.get("priceToBook")),
            "pe": _num(info.get("trailingPE") or info.get("forwardPE")),
            "roe": _pct(info.get("returnOnEquity")),
            "roa": _pct(info.get("returnOnAssets")),
            "dividend_yield": _pct(info.get("dividendYield")),
            "market_cap": _num(info.get("marketCap"), 0),
            "book_value": _num(info.get("bookValue")),
            "beta": _num(info.get("beta")),
            # Banking-specific fields rarely exposed by Yahoo; left None ("N/A") unless entered/uploaded
            "nim": None,
            "gnpa": None,
            "nnpa": None,
            "casa": None,
            "car": None,
            "cet1": None,
            "npl": None,
            "nco": None,
            "efficiency_ratio": None,
            "tbv_per_share": _num(info.get("bookValue")),
            "source": "yfinance",
        }
