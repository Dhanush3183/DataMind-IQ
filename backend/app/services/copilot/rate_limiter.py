"""Lightweight in-memory per-IP rate limiter and active-request guard.

NOTE: Single-process in-memory protection only. Counters reset when the process restarts
and do not coordinate across multiple worker instances.
"""

from __future__ import annotations

import threading
import time
from collections import deque


class InMemoryRateLimiter:
    """Sliding-window 60-second per-IP rate limiter with concurrency tracking."""

    def __init__(self, window_seconds: float = 60.0) -> None:
        self._window_seconds = window_seconds
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}
        self._active_requests = 0

    def try_acquire(
        self,
        client_key: str,
        max_per_minute: int,
        max_active: int,
    ) -> tuple[bool, str | None, int]:
        """Attempt to reserve a Copilot request slot.

        Returns ``(allowed, reason_code, remaining_in_window)``.
        """
        now = time.monotonic()
        cutoff = now - self._window_seconds
        key = (client_key or "unknown").strip()[:128]

        with self._lock:
            if self._active_requests >= max_active:
                return False, "concurrency_limit", 0

            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_per_minute:
                return False, "rate_limit", 0

            # Periodically prune idle keys so memory stays bounded.
            if len(self._hits) > 512:
                stale = [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]
                for k in stale:
                    del self._hits[k]

            bucket.append(now)
            self._active_requests += 1
            remaining = max(0, max_per_minute - len(bucket))
            return True, None, remaining

    def release(self) -> None:
        with self._lock:
            self._active_requests = max(0, self._active_requests - 1)


copilot_rate_limiter = InMemoryRateLimiter()
