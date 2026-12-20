"""Persistent SQLite cache with TTL for OHLCV, FX, fundamentals, quotes, and news."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Optional, Tuple

import pandas as pd

from app.config import settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class SQLiteCache:
    """Thread-safe SQLite key-value cache with per-entry TTL and stale fallback."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path or settings.cache_db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cache_entries (
                    key TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    cached_at_ts REAL NOT NULL,
                    cached_at_iso TEXT NOT NULL,
                    expires_at_ts REAL NOT NULL,
                    source TEXT DEFAULT 'yfinance'
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_cache_cat ON cache_entries(category)"
            )
            conn.commit()

    def get(
        self, key: str, allow_stale: bool = False
    ) -> Optional[Tuple[Any, Dict[str, Any]]]:
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT payload, cached_at_iso, expires_at_ts, source, category "
                "FROM cache_entries WHERE key = ?",
                (key,),
            ).fetchone()
        if not row:
            self._misses += 1
            return None
        is_stale = now > float(row["expires_at_ts"])
        if is_stale and not allow_stale:
            self._misses += 1
            return None
        self._hits += 1
        meta = {
            "cached_at": row["cached_at_iso"],
            "source": row["source"],
            "category": row["category"],
            "is_stale": is_stale,
            "from_cache": True,
        }
        try:
            payload = json.loads(row["payload"])
        except json.JSONDecodeError:
            return None
        return payload, meta

    def set(
        self,
        key: str,
        category: str,
        payload: Any,
        ttl_seconds: int,
        source: str = "yfinance",
    ) -> str:
        now = time.time()
        iso = utc_now_iso()
        serialized = json.dumps(payload, default=str)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cache_entries
                    (key, category, payload, cached_at_ts, cached_at_iso, expires_at_ts, source)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    category = excluded.category,
                    payload = excluded.payload,
                    cached_at_ts = excluded.cached_at_ts,
                    cached_at_iso = excluded.cached_at_iso,
                    expires_at_ts = excluded.expires_at_ts,
                    source = excluded.source
                """,
                (key, category, serialized, now, iso, now + ttl_seconds, source),
            )
            conn.commit()
        return iso

    def set_dataframe(
        self,
        key: str,
        category: str,
        df: pd.DataFrame,
        ttl_seconds: int,
        source: str = "yfinance",
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> str:
        out = df.copy()
        out.index = pd.to_datetime(out.index).strftime("%Y-%m-%dT%H:%M:%S")
        records = {
            "columns": list(out.columns),
            "index": list(out.index),
            "data": out.where(pd.notna(out), None).values.tolist(),
            "meta": extra_meta or {},
        }
        return self.set(key, category, records, ttl_seconds, source=source)

    def get_dataframe(
        self, key: str, allow_stale: bool = False
    ) -> Optional[Tuple[pd.DataFrame, Dict[str, Any]]]:
        res = self.get(key, allow_stale=allow_stale)
        if not res:
            return None
        payload, meta = res
        try:
            df = pd.DataFrame(
                payload["data"],
                index=pd.to_datetime(payload["index"]),
                columns=payload["columns"],
            )
            df.index.name = "Date"
            for col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            meta.update(payload.get("meta") or {})
            return df, meta
        except Exception:
            return None

    def clear(self, category: Optional[str] = None) -> int:
        with self._lock, self._connect() as conn:
            if category:
                cur = conn.execute(
                    "DELETE FROM cache_entries WHERE category = ?", (category,)
                )
            else:
                cur = conn.execute("DELETE FROM cache_entries")
            conn.commit()
            return cur.rowcount

    def stats(self) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
            by_cat_rows = conn.execute(
                "SELECT category, COUNT(*) as cnt, MAX(cached_at_iso) as latest "
                "FROM cache_entries GROUP BY category"
            ).fetchall()
        size_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0
        return {
            "db_path": str(self.db_path),
            "total_entries": total,
            "size_kb": round(size_bytes / 1024, 2),
            "hits": self._hits,
            "misses": self._misses,
            "categories": [
                {"category": r["category"], "count": r["cnt"], "latest": r["latest"]}
                for r in by_cat_rows
            ],
        }


cache = SQLiteCache()
