import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from backend.app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Lightweight per-IP sliding-window rate limiter for public portal endpoints."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def __call__(self, request: Request) -> None:
        if get_settings().app_env == "test":
            return
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = self._hits[client_ip]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
            )
        bucket.append(now)


public_apply_rate_limit = SlidingWindowRateLimiter(max_requests=15, window_seconds=60)
public_booking_rate_limit = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
