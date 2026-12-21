import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import DocumentChunk
from app.models.tutor import TutorConversation, TutorMessage, TutorMessageCitation


async def list_user_conversations(
    db: AsyncSession,
    course_id: uuid.UUID,
    user_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[TutorConversation], int]:
    total = (
        await db.execute(
            select(func.count(TutorConversation.id)).where(
                TutorConversation.course_id == course_id,
                TutorConversation.user_id == user_id,
            )
        )
    ).scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        select(TutorConversation)
        .where(
            TutorConversation.course_id == course_id,
            TutorConversation.user_id == user_id,
        )
        .order_by(TutorConversation.updated_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return list(result.scalars().all()), total


async def get_conversation_by_id(
    db: AsyncSession,
    conversation_id: uuid.UUID,
) -> TutorConversation | None:
    result = await db.execute(
        select(TutorConversation).where(TutorConversation.id == conversation_id)
    )
    return result.scalar_one_or_none()


async def list_messages_for_conversation(
    db: AsyncSession,
    conversation_id: uuid.UUID,
) -> list[TutorMessage]:
    result = await db.execute(
        select(TutorMessage)
        .where(TutorMessage.conversation_id == conversation_id)
        .order_by(TutorMessage.created_at.asc())
    )
    return list(result.scalars().all())


async def list_citations_for_messages(
    db: AsyncSession,
    message_ids: list[uuid.UUID],
) -> list[TutorMessageCitation]:
    if not message_ids:
        return []
    result = await db.execute(
        select(TutorMessageCitation)
        .where(TutorMessageCitation.message_id.in_(message_ids))
        .order_by(TutorMessageCitation.rank.asc())
    )
    return list(result.scalars().all())


async def list_course_chunks_for_tutor(
    db: AsyncSession,
    course_id: uuid.UUID,
    limit: int = 50,
) -> list[dict]:
    result = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.course_id == course_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(limit)
    )
    return [
        {"id": c.id, "content": c.content, "heading": c.heading}
        for c in result.scalars().all()
    ]
