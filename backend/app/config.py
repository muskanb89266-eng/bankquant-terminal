"""Runtime configuration and persistent API key management."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
APP_DIR = Path(__file__).resolve().parent
CONFIG_DIR = APP_DIR / "config"
DATA_DIR = APP_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"
RUNTIME_KEYS_FILE = CACHE_DIR / "runtime_settings.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")

MANAGED_KEY_NAMES = [
    "ALPHA_VANTAGE_API_KEY",
    "TWELVE_DATA_API_KEY",
    "FINNHUB_API_KEY",
    "POLYGON_API_KEY",
    "ANGEL_ONE_API_KEY",
    "ANGEL_ONE_CLIENT_CODE",
    "ZERODHA_API_KEY",
    "ZERODHA_ACCESS_TOKEN",
    "NEWS_API_KEY",
    "OPENAI_API_KEY",
]


class Settings:
    """Application settings with optional runtime override support."""

    def __init__(self) -> None:
        self.app_name: str = "BankQuant Terminal"
        self.version: str = "1.0.0"
        self.cache_db_path: Path = CACHE_DIR / "bankquant_cache.sqlite"
        self.sessions_file: Path = CACHE_DIR / "sessions.json"
        self.alerts_file: Path = CACHE_DIR / "alerts.json"
        self.paper_file: Path = CACHE_DIR / "paper_portfolio.json"
        self.manual_fundamentals_file: Path = CACHE_DIR / "manual_fundamentals.json"
        self.demo_snapshot_file: Path = DATA_DIR / "demo_snapshot.json"

        self.cache_ttl_price: int = int(os.getenv("CACHE_TTL_PRICE_SECONDS", "300"))
        self.cache_ttl_history: int = int(os.getenv("CACHE_TTL_HISTORY_SECONDS", "21600"))
        self.cache_ttl_fundamentals: int = int(os.getenv("CACHE_TTL_FUNDAMENTALS_SECONDS", "86400"))
        self.cache_ttl_fx: int = int(os.getenv("CACHE_TTL_FX_SECONDS", "14400"))
        self.cache_ttl_news: int = int(os.getenv("CACHE_TTL_NEWS_SECONDS", "1800"))

        raw_cors = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        )
        self.cors_origins = [o.strip() for o in raw_cors.split(",") if o.strip()]
        self._runtime_keys: Dict[str, str] = self._load_runtime_keys()

    def _load_runtime_keys(self) -> Dict[str, str]:
        if RUNTIME_KEYS_FILE.exists():
            try:
                return json.loads(RUNTIME_KEYS_FILE.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def save_runtime_keys(self, updates: Dict[str, Optional[str]]) -> None:
        for k, v in updates.items():
            if k not in MANAGED_KEY_NAMES:
                continue
            if v is None or v == "":
                self._runtime_keys.pop(k, None)
            else:
                self._runtime_keys[k] = v.strip()
        RUNTIME_KEYS_FILE.write_text(
            json.dumps(self._runtime_keys, indent=2), encoding="utf-8"
        )

    def get_key(self, name: str) -> Optional[str]:
        val = self._runtime_keys.get(name) or os.getenv(name)
        return val.strip() if val else None

    def get_masked_keys(self) -> Dict[str, Dict[str, Any]]:
        result: Dict[str, Dict[str, Any]] = {}
        for name in MANAGED_KEY_NAMES:
            val = self.get_key(name)
            source = (
                "runtime"
                if self._runtime_keys.get(name)
                else ("env" if os.getenv(name) else "none")
            )
            masked = ""
            if val:
                if len(val) <= 6:
                    masked = "*" * len(val)
                else:
                    masked = f"{val[:3]}{'*' * (len(val) - 5)}{val[-2:]}"
            result[name] = {
                "configured": bool(val),
                "masked": masked,
                "source": source,
            }
        return result


settings = Settings()
