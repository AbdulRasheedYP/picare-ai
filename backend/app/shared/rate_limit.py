"""Simple sliding-window rate limiter primitive for API endpoints."""

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import status

from app.shared.errors import AppError


class InMemoryRateLimiter:
    """Thread-safe per-key sliding-window rate limiter for MVP single-instance use."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        """Raise AppError(429) when key exceeds max_requests within window_seconds."""
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                raise AppError(
                    code="RATE_LIMITED",
                    message="Too many requests. Please try again shortly.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            bucket.append(now)

    def clear(self) -> None:
        """Reset all tracked rate-limit buckets (useful in tests)."""
        with self._lock:
            self._buckets.clear()


rate_limiter = InMemoryRateLimiter()
