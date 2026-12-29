"""How many AI requests may run at the same time."""

import asyncio
from collections.abc import Coroutine, Sequence
from typing import Any

from app.ai.llm.config import settings


def parallel_calls() -> int:
    """AI_PARALLEL_CALLS, or 4 for a hosted model and 1 for Ollama, where requests share one computer."""
    return settings.ai_parallel_calls or (1 if settings.llm_provider == "ollama" else 4)


async def run_limited(work: Sequence[Coroutine[Any, Any, None]]) -> None:
    """Run all of it, at most ``parallel_calls()`` at once. The first error stops the rest."""
    limit = asyncio.Semaphore(parallel_calls())

    async def one(item: Coroutine[Any, Any, None]) -> None:
        async with limit:
            await item

    try:
        async with asyncio.TaskGroup() as group:
            for item in work:
                group.create_task(one(item))
    except* Exception as errors:
        raise errors.exceptions[0] from None
    finally:
        for item in work:
            item.close()  # never started, because an earlier one failed
