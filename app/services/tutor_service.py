import json
import uuid
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser
from app.core.errors import not_found
from app.core.rbac import ensure_course_access
from app.models.tutor import TutorConversation, TutorMessage, TutorMessageCitation
from app.repositories.attempt_repository import is_user_enrolled
from app.repositories.quiz_repository import course_exists
from app.repositories.tutor_repository import (
    get_conversation_by_id,
    list_citations_for_messages,
    list_course_chunks_for_tutor,
    list_messages_for_conversation,
    list_user_conversations,
)
from app.schemas.common import Page
from app.schemas.tutor import (
    CitationOut,
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    MessageOut,
)
from app.services.ai_provider import generate_tutor_answer
from app.services.usage_service import record_usage_event


def _format_sse(event_name: str, data: dict) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data)}\n\n"


async def create_conversation(
    db: AsyncSession,
    course_id: uuid.UUID,
    data: ConversationCreate | None,
    current_user: CurrentUser,
) -> TutorConversation:
    await ensure_course_access(db, course_id, current_user)

    raw_title = data.title.strip() if (data and data.title) else ""
    title = raw_title if raw_title else "New conversation"

    conv = TutorConversation(
        course_id=course_id,
        user_id=current_user.id,
        title=title,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


async def list_conversations(
    db: AsyncSession,
    course_id: uuid.UUID,
    current_user: CurrentUser,
    page: int,
    page_size: int,
) -> Page[ConversationOut]:
    await ensure_course_access(db, course_id, current_user)

    # Users see ONLY their own conversations
    rows, total = await list_user_conversations(
        db=db,
        course_id=course_id,
        user_id=current_user.id,
        page=page,
        page_size=page_size,
    )
    items = [ConversationOut.model_validate(c) for c in rows]
    return Page(items=items, total=total, page=page, page_size=page_size)


async def get_conversation_detail(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    current_user: CurrentUser,
) -> ConversationDetail:
    conv = await get_conversation_by_id(db, conversation_id)
    if conv is None or conv.user_id != current_user.id:
        raise not_found("Conversation not found.")

    messages = await list_messages_for_conversation(db, conversation_id)
    msg_ids = [m.id for m in messages]
    all_citations = await list_citations_for_messages(db, msg_ids)

    citations_by_msg: dict[uuid.UUID, list[CitationOut]] = {}
    for c in all_citations:
        citations_by_msg.setdefault(c.message_id, []).append(
            CitationOut.model_validate(c)
        )

    message_items = [
        MessageOut(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            grounded=m.grounded,
            guardrail_flags=m.guardrail_flags,
            input_tokens=m.input_tokens,
            output_tokens=m.output_tokens,
            created_at=m.created_at,
            citations=citations_by_msg.get(m.id, []),
        )
        for m in messages
    ]

    return ConversationDetail(
        id=conv.id,
        course_id=conv.course_id,
        user_id=conv.user_id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=message_items,
    )


async def delete_conversation(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    current_user: CurrentUser,
) -> None:
    conv = await get_conversation_by_id(db, conversation_id)
    if conv is None or conv.user_id != current_user.id:
        raise not_found("Conversation not found.")
    await db.delete(conv)
    await db.commit()


async def send_message_and_stream(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    content: str,
    current_user: CurrentUser,
) -> tuple[TutorConversation, AsyncGenerator[str, None]]:
    conv = await get_conversation_by_id(db, conversation_id)
    if conv is None or conv.user_id != current_user.id:
        raise not_found("Conversation not found.")

    cleaned_content = content.strip()
    user_msg = TutorMessage(
        conversation_id=conv.id,
        role="user",
        content=cleaned_content,
    )
    db.add(user_msg)

    # Use first prompt as conversation title when still set to default
    if conv.title == "New conversation":
        conv.title = cleaned_content[:80]

    await db.flush()

    chunks = await list_course_chunks_for_tutor(db, conv.course_id)
    ai_result = generate_tutor_answer(question=cleaned_content, chunks=chunks)

    assistant_msg = TutorMessage(
        conversation_id=conv.id,
        role="assistant",
        content=ai_result["answer"],
        grounded=ai_result["grounded"],
        guardrail_flags=ai_result["guardrail_flags"],
        input_tokens=ai_result["input_tokens"],
        output_tokens=ai_result["output_tokens"],
    )
    db.add(assistant_msg)
    await db.flush()

    saved_citations = []
    for cit in ai_result["citations"]:
        row = TutorMessageCitation(
            message_id=assistant_msg.id,
            rank=cit["rank"],
            chunk_id=cit["chunk_id"],
            snippet=cit["snippet"],
        )
        db.add(row)
        saved_citations.append(
            {
                "rank": cit["rank"],
                "chunk_id": str(cit["chunk_id"]),
                "snippet": cit["snippet"],
            }
        )

    await record_usage_event(
        db=db,
        kind="tutor",
        model=ai_result["model"],
        input_tokens=ai_result["input_tokens"],
        output_tokens=ai_result["output_tokens"],
        cost_usd=ai_result["cost_usd"],
        latency_ms=ai_result["latency_ms"],
        user_id=current_user.id,
        course_id=conv.course_id,
    )
    await db.commit()
    await db.refresh(assistant_msg)

    async def _event_stream() -> AsyncGenerator[str, None]:
        words = ai_result["answer"].split(" ")
        for idx, word in enumerate(words):
            token_text = word if idx == 0 else " " + word
            yield _format_sse("token", {"token": token_text})

        yield _format_sse("citations", {"citations": saved_citations})
        yield _format_sse(
            "done",
            {
                "message_id": str(assistant_msg.id),
                "grounded": ai_result["grounded"],
                "input_tokens": ai_result["input_tokens"],
                "output_tokens": ai_result["output_tokens"],
            },
        )

    return conv, _event_stream()
