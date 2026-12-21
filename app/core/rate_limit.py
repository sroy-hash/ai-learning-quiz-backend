
"""Per-user sliding-window rate limiter.

Limits:
- General API: 60 requests/minute per user.
- AI API: 10 requests/minute per user.

Suitable for single-process development. Production deployments with
multiple workers should use shared storage such as Redis.
"""

import asyncio
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Literal
from uuid import UUID

from fastapi import Depends

from app.core.config import settings
from app.core.dependencies import CurrentUser, get_current_user
from app.core.errors import RateLimited

LimitType = Literal["general", "ai"]

WINDOW_SECONDS = 60

_requests: dict[tuple[UUID, LimitType], deque[float]] = defaultdict(deque)
_lock = asyncio.Lock()


async def check_rate_limit(
    user: CurrentUser,
    limit_type: LimitType = "general",
) -> None:
    """Check and record a request within the user's sliding window."""

    limit = (
        settings.ai_rate_limit_per_minute
        if limit_type == "ai"
        else settings.rate_limit_per_minute
    )

    now = time.monotonic()
    key = (user.user_id, limit_type)

    async with _lock:
        requests = _requests[key]

        while requests and now - requests[0] >= WINDOW_SECONDS:
            requests.popleft()

        if len(requests) >= limit:
            retry_after = max(
                1,
                int(WINDOW_SECONDS - (now - requests[0])) + 1,
            )
            raise RateLimited(
                "Too many requests. Please try again later.",
                details=[{"retry_after": retry_after}],
            )

        requests.append(now)


def rate_limit(
    limit_type: LimitType = "general",
) -> Callable:
    """Return a FastAPI dependency enforcing the selected limit."""

    async def dependency(
        user: CurrentUser = Depends(get_current_user),
    ) -> None:
        await check_rate_limit(user, limit_type)

    return dependency
