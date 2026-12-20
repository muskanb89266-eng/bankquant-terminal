"""Async background job manager for heavy multi-scenario & multi-horizon runs."""
from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional


class JobManager:
    def __init__(self, max_workers: int = 3) -> None:
        self._pool = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = threading.RLock()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def create_and_submit(
        self,
        title: str,
        fn: Callable[[Callable[[int, str], None]], Dict[str, Any]],
    ) -> str:
        job_id = str(uuid.uuid4())[:12]
        now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        with self._lock:
            self._jobs[job_id] = {
                "job_id": job_id,
                "title": title,
                "status": "queued",
                "progress": 0,
                "message": "Queued",
                "created_at": now,
                "updated_at": now,
                "result": None,
                "error": None,
            }

        def progress_cb(pct: int, msg: str) -> None:
            with self._lock:
                if job_id in self._jobs:
                    self._jobs[job_id]["progress"] = max(0, min(100, int(pct)))
                    self._jobs[job_id]["message"] = msg
                    self._jobs[job_id]["updated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

        def runner() -> None:
            with self._lock:
                self._jobs[job_id]["status"] = "running"
            t0 = time.perf_counter()
            try:
                result = fn(progress_cb)
                with self._lock:
                    self._jobs[job_id]["status"] = "completed"
                    self._jobs[job_id]["progress"] = 100
                    self._jobs[job_id]["message"] = f"Completed in {time.perf_counter() - t0:.1f}s"
                    self._jobs[job_id]["result"] = result
                    self._jobs[job_id]["updated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            except Exception as exc:
                with self._lock:
                    self._jobs[job_id]["status"] = "failed"
                    self._jobs[job_id]["error"] = str(exc)
                    self._jobs[job_id]["message"] = f"Failed: {exc}"
                    self._jobs[job_id]["updated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

        self._pool.submit(runner)
        return job_id

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            j = self._jobs.get(job_id)
            return dict(j) if j else None

    def list_jobs(self) -> List[Dict[str, Any]]:
        with self._lock:
            out = []
            for j in sorted(self._jobs.values(), key=lambda x: x["created_at"], reverse=True)[:25]:
                copy = {k: v for k, v in j.items() if k != "result"}
                copy["has_result"] = j.get("result") is not None
                out.append(copy)
            return out


job_manager = JobManager()
