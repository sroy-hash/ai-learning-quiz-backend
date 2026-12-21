import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usage import UsageEvent


VALID_USAGE_KINDS = (
    "embedding",
    "tutor",
    "quiz_generation",
    "assignment_generation",
    "grading",
    "evaluation",
    "rerank",
)


async def record_usage_event(
    db: AsyncSession,
    kind: str,
    model: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cost_usd: Decimal | float = Decimal("0"),
    latency_ms: int | None = None,
    user_id: uuid.UUID | None = None,
    course_id: uuid.UUID | None = None,
    job_id: uuid.UUID | None = None,
    commit: bool = False,
) -> UsageEvent:
    """Record token usage and cost for an AI operation."""
    if kind not in VALID_USAGE_KINDS:
        raise ValueError(f"Invalid usage kind: {kind}")

    safe_input = max(0, int(input_tokens))
    safe_output = max(0, int(output_tokens))
    safe_cost = max(Decimal("0"), Decimal(str(cost_usd)))
    safe_latency = None if latency_ms is None else max(0, int(latency_ms))

    event = UsageEvent(
        user_id=user_id,
        course_id=course_id,
        job_id=job_id,
        kind=kind,
        model=model or "stub-local",
        input_tokens=safe_input,
        output_tokens=safe_output,
        cost_usd=safe_cost,
        latency_ms=safe_latency,
    )
    db.add(event)
    if commit:
        await db.commit()
        await db.refresh(event)
    else:
        await db.flush()
    return event
