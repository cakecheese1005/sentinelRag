"""In-memory sliding-window rate limiter (single process only)."""

import math
import time
from collections import deque
from threading import Lock

from app.core.errors import AppError

WINDOW_SECONDS = 60
MAX_TRACKED_KEYS = 10_000


class RateLimiter:
    def __init__(self) -> None:
        self._requests: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str, limit: int) -> None:
        """Record one request for `key`, or raise 429 if it is over the limit."""
        now = time.monotonic()
        with self._lock:
            if len(self._requests) >= MAX_TRACKED_KEYS:
                self._drop_idle_keys(now)
            timestamps = self._requests.setdefault(key, deque())
            while timestamps and now - timestamps[0] >= WINDOW_SECONDS:
                timestamps.popleft()
            if len(timestamps) >= limit:
                retry_after = math.ceil(WINDOW_SECONDS - (now - timestamps[0]))
                raise AppError(
                    429,
                    "rate_limited",
                    "Too many requests, try again later",
                    headers={"Retry-After": str(retry_after)},
                )
            timestamps.append(now)

    def reset(self) -> None:
        with self._lock:
            self._requests.clear()

    def _drop_idle_keys(self, now: float) -> None:
        self._requests = {
            key: timestamps
            for key, timestamps in self._requests.items()
            if timestamps and now - timestamps[-1] < WINDOW_SECONDS
        }


rate_limiter = RateLimiter()
