"""Usage event repository and AI caller -> ``usage_events.kind`` mapper."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm.schemas import UsageRecord
from app.models.platform import UsageEvent

_CALLER_TO_KIND: dict[str, str] = {
    "ingestion": "embedding",
    "retrieval": "embedding",
    "retrieval_reranker": "rerank",
    "quiz_generation": "quiz_generation",
    "quiz_judge": "quiz_generation",
    "assignment_generation": "assignment_generation",
    "assignment_evaluation": "grading",
    "tutor": "tutor",
    "tutor_grounding": "tutor",
    "tutor_stream": "tutor",
    "evaluation": "evaluation",
}


def map_caller_to_kind(caller: str | None, call_type: str = "chat") -> str:
    """Map internal AI ``caller`` names strictly onto the 7 DB ``usage_events.kind`` values."""
    if call_type == "embedding":
        return "embedding"
    if caller and caller in _CALLER_TO_KIND:
        return _CALLER_TO_KIND[caller]
    return "tutor"


async def tokens_used_since(session: AsyncSession, user_id: UUID, since: datetime) -> int:
    stmt = select(func.coalesce(func.sum(UsageEvent.input_tokens + UsageEvent.output_tokens), 0)).where(
        UsageEvent.user_id == user_id, UsageEvent.created_at >= since
    )
    return int(await session.scalar(stmt) or 0)


async def record_usage_event(
    session: AsyncSession,
    record: UsageRecord,
    *,
    user_id: UUID | None = None,
    course_id: UUID | None = None,
    job_id: UUID | None = None,
    cost_usd: Decimal = Decimal("0"),
) -> UsageEvent:
    """Persist one ``UsageRecord`` row (cost defaults to 0 — never fabricates provider pricing)."""
    event = UsageEvent(
        user_id=user_id,
        course_id=course_id,
        job_id=job_id,
        kind=map_caller_to_kind(record.caller, record.call_type),
        model=record.model,
        input_tokens=record.prompt_tokens,
        output_tokens=record.completion_tokens,
        cost_usd=cost_usd,
        latency_ms=record.duration_ms,
    )
    session.add(event)
    await session.flush()
    return event
