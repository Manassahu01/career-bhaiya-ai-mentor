"""Memory-bounded in-memory sliding-window rate limiter."""

from __future__ import annotations

import threading
import time
from collections import deque

from app.core.config import DEFAULT_RATE_LIMIT_PER_MINUTE, MAX_RATE_LIMITER_KEYS


class RateLimiter:
    """Thread-safe sliding-window rate limiter for per-process API protection."""

    def __init__(
        self,
        max_requests: int = DEFAULT_RATE_LIMIT_PER_MINUTE,
        window_seconds: float = 60.0,
        max_keys: int = MAX_RATE_LIMITER_KEYS,
    ):
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = float(window_seconds)
        self.max_keys = max(1, int(max_keys))
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str = "global", now: float | None = None) -> bool:
        current = time.monotonic() if now is None else float(now)
        cutoff = current - self.window_seconds
        with self._lock:
            expired_keys = []
            for k, q in self._hits.items():
                while q and q[0] <= cutoff:
                    q.popleft()
                if not q and k != key:
                    expired_keys.append(k)
            for k in expired_keys:
                self._hits.pop(k, None)

            if key not in self._hits and len(self._hits) >= self.max_keys:
                oldest_key = next(iter(self._hits))
                self._hits.pop(oldest_key, None)

            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(current)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class UsageBudget:
    """Single-worker fixed-period allowance; provider-side hard caps survive restarts."""

    def __init__(self, limit: int, seconds: int):
        if limit < 0 or seconds < 1:
            raise ValueError("Invalid usage budget")
        self.limit = limit
        self.seconds = seconds
        self._period = -1
        self._used = 0
        self._lock = threading.Lock()

    def reserve(self, units: int = 1) -> bool:
        with self._lock:
            period = int(time.time()) // self.seconds
            if period != self._period:
                self._period, self._used = period, 0
            if self._used + units > self.limit:
                return False
            self._used += units
            return True
