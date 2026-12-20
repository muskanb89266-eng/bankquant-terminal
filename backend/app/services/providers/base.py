"""Pluggable market data provider adapter interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pandas as pd


class MarketDataProvider(ABC):
    """Abstract base class for all market data providers."""

    name: str = "base"
    requires_api_key: bool = False

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if this provider has the credentials needed to run."""

    @abstractmethod
    def fetch_history(
        self,
        symbol: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        interval: str = "1d",
        period: Optional[str] = None,
    ) -> pd.DataFrame:
        """Return OHLCV DataFrame indexed by datetime with columns Open,High,Low,Close,Volume."""

    @abstractmethod
    def fetch_quote(self, symbol: str) -> Dict[str, Any]:
        """Return latest quote snapshot dict."""

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Optional provider-backed symbol search."""
        return []

    def fetch_fundamentals(self, symbol: str) -> Dict[str, Any]:
        """Optional fundamentals lookup."""
        return {}
