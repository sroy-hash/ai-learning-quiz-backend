import math
import threading
import time
from collections import defaultdict, deque
from typing import Callable

from fastapi import Request, status
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.errors import build_error_payload


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter (zero external deps)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        if max_requests <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                retry_after = max(1, math.ceil(window_seconds - (now - bucket[0])))
                return False, retry_after

            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def get_client_key(request: Request) -> str:
    """Build a rate-limit client key from forwarded IP or socket host."""
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_dependency(
    bucket_name: str,
    limit_getter: Callable[[], int],
    window_seconds: int = 60,
):
    """Create a FastAPI dependency enforcing a configurable per-client rate limit."""

    async def _enforce(request: Request):
        if not settings.RATE_LIMIT_ENABLED:
            return
        max_requests = limit_getter()
        client_key = get_client_key(request)
        allowed, retry_after = rate_limiter.check(
            f"{bucket_name}:{client_key}",
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
        if not allowed:
            from fastapi import HTTPException

            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=build_error_payload(
                    "rate_limited",
                    f"Too many requests. Please retry in {retry_after} seconds.",
                ),
                headers={"Retry-After": str(retry_after)},
            )

    return _enforce


def reset_rate_limiter() -> None:
    """Clear rate-limit counters (intended for automated tests)."""
    rate_limiter.reset()


def rate_limited_response(retry_after: int = 60) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content=build_error_payload(
            "rate_limited",
            f"Too many requests. Please retry in {retry_after} seconds.",
        ),
        headers={"Retry-After": str(retry_after)},
    )
