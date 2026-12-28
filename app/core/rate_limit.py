"""Request limits: a sliding window per user, wrong-password limits, and a daily AI budget per user.

The windows live in memory, so they count per API process. Running several API processes
needs shared storage such as Redis. The daily budget is counted in the database.
"""

import asyncio
import time
from collections import deque
from collections.abc import Callable, Hashable
from datetime import UTC, datetime
from typing import Literal

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user
from app.core.errors import RateLimited
from app.repositories.usage import tokens_used_since

LimitType = Literal["general", "ai", "jobs"]

WINDOW_SECONDS = 60
GUESS_WINDOW_SECONDS = 15 * 60
WRONG_PASSWORDS_PER_ACCOUNT_AND_IP = 5
WRONG_PASSWORDS_PER_ACCOUNT = 50  # an attacker using many addresses
WRONG_PASSWORDS_PER_IP = 100  # one address trying many accounts; high because an office shares one
MAX_KEYS = 10_000

_requests: dict[Hashable, deque[float]] = {}
_lock = asyncio.Lock()


def _window(key: Hashable, seconds: float, now: float) -> deque[float]:
    """The still-counting timestamps for this key."""
    if len(_requests) > MAX_KEYS:  # forget idle keys so made-up emails cannot fill the memory
        for old in [k for k, v in _requests.items() if not v or now - v[-1] >= GUESS_WINDOW_SECONDS]:
            del _requests[old]
    hits = _requests.setdefault(key, deque())
    while hits and now - hits[0] >= seconds:
        hits.popleft()
    return hits


def _too_many(message: str, hits: deque[float], seconds: float, now: float) -> RateLimited:
    return RateLimited(message, details=[{"retry_after": max(1, int(seconds - (now - hits[0])) + 1)}])


async def check_rate_limit(user: CurrentUser, limit_type: LimitType = "general") -> None:
    """Check and record a request within the user's sliding window."""
    limit = settings.ai_rate_limit_per_minute if limit_type == "ai" else settings.rate_limit_per_minute
    now = time.monotonic()
    async with _lock:
        hits = _window((user.user_id, limit_type), WINDOW_SECONDS, now)
        if len(hits) >= limit:
            raise _too_many("Too many requests. Please try again later.", hits, WINDOW_SECONDS, now)
        hits.append(now)


async def check_daily_ai_budget(db: AsyncSession, user: CurrentUser) -> None:
    """Counts the tokens the user's AI requests really used since midnight UTC, background jobs included."""
    limit = settings.ai_daily_tokens_per_user
    if not limit:
        return
    midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    if await tokens_used_since(db, user.user_id, midnight) >= limit:
        raise RateLimited("You have reached today's AI limit. It resets at midnight UTC.")


def rate_limit(limit_type: LimitType = "general") -> Callable:
    """Return a FastAPI dependency enforcing the selected limit."""

    async def dependency(user: CurrentUser = Depends(get_current_user)) -> None:
        await check_rate_limit(user, limit_type)

    async def ai_dependency(
        user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_session)
    ) -> None:
        await check_rate_limit(user, "ai")
        await check_daily_ai_budget(db, user)

    return ai_dependency if limit_type == "ai" else dependency


def _guess_limits(account: str, ip: str | None) -> list[tuple[Hashable, int]]:
    return [
        (("guess", account, ip), WRONG_PASSWORDS_PER_ACCOUNT_AND_IP),
        (("guess-account", account), WRONG_PASSWORDS_PER_ACCOUNT),
        (("guess-ip", ip), WRONG_PASSWORDS_PER_IP),
    ]


def check_password_guesses(account: str, ip: str | None) -> None:
    """Refuse before the password is even checked, so a correct guess is not revealed either."""
    now = time.monotonic()
    for key, limit in _guess_limits(account, ip):
        hits = _window(key, GUESS_WINDOW_SECONDS, now)
        if len(hits) >= limit:
            raise _too_many("Too many wrong passwords. Please try again later.", hits, GUESS_WINDOW_SECONDS, now)


def record_wrong_password(account: str, ip: str | None) -> None:
    now = time.monotonic()
    for key, _ in _guess_limits(account, ip):
        _window(key, GUESS_WINDOW_SECONDS, now).append(now)
