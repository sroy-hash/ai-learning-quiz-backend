from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable

from .schemas import UsageRecord

logger = logging.getLogger("ai.llm.usage")

# The backend (B3) will eventually hand us a repository function that writes
# to a usage_events table. Until that's wired up, every usage record is
# logged as structured JSON so nothing is lost. Swap the sink in one place —
# nobody else should need to change how they call record_usage().
_sink: Callable[[UsageRecord], None] | None = None


def set_usage_sink(sink: Callable[[UsageRecord], None]) -> None:
    """
    Call this once at API/worker startup to redirect usage records to the
    real database-backed repository instead of the default logger.
    """
    global _sink
    _sink = sink


def record_usage(
    *,
    call_type: str,
    model: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    duration_ms: int,
    caller: str | None = None,
    course_id: str | None = None,
    success: bool = True,
    error: str | None = None,
) -> UsageRecord:
    record = UsageRecord(
        timestamp=datetime.now(timezone.utc),
        call_type=call_type,  # type: ignore[arg-type]
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        duration_ms=duration_ms,
        caller=caller,
        course_id=course_id,
        success=success,
        error=error,
    )
    if _sink is not None:
        _sink(record)
    else:
        logger.info(record.model_dump_json())
    return record
