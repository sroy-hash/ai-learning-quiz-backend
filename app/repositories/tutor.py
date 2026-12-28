"""Tutor persistence repository matching ``01_schema.sql`` v2."""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Document, DocumentChunk
from app.models.tutor import TutorConversation, TutorMessage, TutorMessageCitation


async def create_conversation(
    session: AsyncSession,
    *,
    course_id: UUID,
    user_id: UUID,
    title: str = "New conversation",
) -> TutorConversation:
    convo = TutorConversation(course_id=course_id, user_id=user_id, title=title[:200] or "New conversation")
    session.add(convo)
    await session.flush()
    await session.refresh(convo)
    return convo


def conversations_query(course_id: UUID, user_id: UUID) -> Select:
    return (
        select(TutorConversation)
        .where(TutorConversation.course_id == course_id, TutorConversation.user_id == user_id)
        .order_by(TutorConversation.updated_at.desc(), TutorConversation.id)
    )


async def get_conversation(session: AsyncSession, conversation_id: UUID) -> TutorConversation | None:
    return (
        await session.execute(select(TutorConversation).where(TutorConversation.id == conversation_id))
    ).scalar_one_or_none()


async def list_messages(session: AsyncSession, conversation_id: UUID) -> list[TutorMessage]:
    stmt = (
        select(TutorMessage)
        .where(TutorMessage.conversation_id == conversation_id)
        .order_by(TutorMessage.created_at.asc(), TutorMessage.role.desc())  # one turn shares a timestamp: user first
    )
    return list((await session.execute(stmt)).scalars().all())


async def list_citations_for_messages(session: AsyncSession, message_ids: list[UUID]) -> dict[UUID, list[dict]]:
    """Document and page come from the live chunk; both are None once the document is deleted."""
    if not message_ids:
        return {}
    stmt = (
        select(TutorMessageCitation, Document.filename, DocumentChunk.page_number)
        .outerjoin(DocumentChunk, DocumentChunk.id == TutorMessageCitation.chunk_id)
        .outerjoin(Document, Document.id == DocumentChunk.document_id)
        .where(TutorMessageCitation.message_id.in_(message_ids))
        .order_by(TutorMessageCitation.rank.asc())
    )
    grouped: dict[UUID, list[dict]] = {}
    for row, filename, page in (await session.execute(stmt)).all():
        grouped.setdefault(row.message_id, []).append(
            {
                "rank": row.rank,
                "chunk_id": str(row.chunk_id) if row.chunk_id else None,
                "document": filename,
                "page": page,
                "snippet": row.snippet,
            }
        )
    return grouped


async def save_turn(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_content: str,
    assistant_content: str,
    citations: list[dict[str, Any]],
    grounded: bool,
    guardrail_flags: list[str] | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
) -> tuple[TutorMessage, TutorMessage]:
    user_msg = TutorMessage(
        conversation_id=conversation_id,
        role="user",
        content=user_content,
        guardrail_flags=guardrail_flags or None,
    )
    assistant_msg = TutorMessage(
        conversation_id=conversation_id,
        role="assistant",
        content=assistant_content,
        grounded=grounded,
        guardrail_flags=guardrail_flags or None,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )
    session.add_all([user_msg, assistant_msg])
    await session.flush()

    for rank, cit in enumerate(citations, start=1):
        chunk_id_raw = cit.get("chunk_id")
        chunk_uuid = UUID(str(chunk_id_raw)) if chunk_id_raw else None
        snippet = str(cit.get("snippet") or cit.get("document") or "")[:500]
        session.add(
            TutorMessageCitation(
                message_id=assistant_msg.id,
                rank=rank,
                chunk_id=chunk_uuid,
                snippet=snippet,
            )
        )
    await session.execute(
        update(TutorConversation).where(TutorConversation.id == conversation_id).values(updated_at=func.now())
    )
    await session.flush()
    return user_msg, assistant_msg
