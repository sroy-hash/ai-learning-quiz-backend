"""Tutor conversation endpoints & buffered-validated SSE streaming (``/api/v1``)."""

import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.guardrails.text import mask_pii, sanitize_user_input
from app.ai.retrieval import HybridRetriever, HybridTutorRetrieverAdapter
from app.ai.retrieval.adapters import LLMModuleEmbeddingAdapter
from app.ai.retrieval.repository import ChunkRepository
from app.ai.tutor import (
    ChatMessage,
    make_grounding_checker,
    make_llm,
    run_tutor,
)
from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user
from app.core.errors import Forbidden, NotFound
from app.repositories import tutor as repo
from app.services.courses import require_course

router = APIRouter(prefix="", tags=["tutor"])


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", max_length=200)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


def _format_sse(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


@router.post("/courses/{course_id}/tutor/conversations", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    course_id: UUID,
    body: ConversationCreate = ConversationCreate(),
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await require_course(session, user, course_id)
    convo = await repo.create_conversation(
        session,
        course_id=course_id,
        user_id=user.user_id,
        title=body.title,
    )
    await session.commit()
    return {
        "id": str(convo.id),
        "course_id": str(convo.course_id),
        "title": convo.title,
        "created_at": convo.created_at.isoformat() if convo.created_at else None,
    }


@router.get("/courses/{course_id}/tutor/conversations")
async def list_conversations(
    course_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await require_course(session, user, course_id)
    rows = await repo.list_conversations(session, course_id=course_id, user_id=user.user_id)
    return [
        {
            "id": str(r.id),
            "course_id": str(r.course_id),
            "title": r.title,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/tutor/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    convo = await repo.get_conversation(session, conversation_id)
    if convo is None:
        raise NotFound("Conversation not found")
    if convo.user_id != user.user_id and not user.is_admin:
        raise Forbidden("Not allowed to access this conversation")
    await require_course(session, user, convo.course_id)
    messages = await repo.list_messages(session, conversation_id)
    cits = await repo.list_citations_for_messages(session, [m.id for m in messages])
    return {
        "id": str(convo.id),
        "course_id": str(convo.course_id),
        "title": convo.title,
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "grounded": m.grounded,
                "guardrail_flags": m.guardrail_flags or [],
                "citations": [
                    {"rank": c.rank, "chunk_id": str(c.chunk_id) if c.chunk_id else None, "snippet": c.snippet}
                    for c in cits.get(m.id, [])
                ],
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in messages
        ],
    }


@router.delete("/tutor/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    convo = await repo.get_conversation(session, conversation_id)
    if convo is None:
        raise NotFound("Conversation not found")
    if convo.user_id != user.user_id and not user.is_admin:
        raise Forbidden("Not allowed to delete this conversation")
    await require_course(session, user, convo.course_id)
    await session.delete(convo)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/tutor/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: UUID,
    body: MessageCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """Stream validated ``token``, ``citations``, and ``done`` SSE events and persist real verdicts."""
    convo = await repo.get_conversation(session, conversation_id)
    if convo is None:
        raise NotFound("Conversation not found")
    if convo.user_id != user.user_id and not user.is_admin:
        raise Forbidden("Not allowed to post to this conversation")
    await require_course(session, user, convo.course_id)

    prior_msgs = await repo.list_messages(session, conversation_id)
    history = [ChatMessage(role=m.role, content=m.content) for m in prior_msgs]

    from app.ai.llm import embed

    hybrid = HybridRetriever(
        ChunkRepository(session),
        LLMModuleEmbeddingAdapter(embed, caller="retrieval"),
    )
    tutor_retriever = HybridTutorRetrieverAdapter(hybrid)

    sanitized_user_content = mask_pii(sanitize_user_input(body.content))

    result = await run_tutor(
        course_id=str(convo.course_id),
        question=body.content,
        history=history,
        retriever=tutor_retriever,
        llm=make_llm(str(convo.course_id), caller="tutor"),
        grounding_checker=make_grounding_checker(str(convo.course_id), caller="tutor_grounding"),
        require_grounding=True,
    )

    citations_payload = [c.model_dump() for c in result.citations]
    await repo.save_turn(
        session,
        conversation_id=conversation_id,
        user_content=sanitized_user_content,
        assistant_content=result.answer,
        citations=citations_payload,
        grounded=bool(result.grounding_ok and not result.refused),
        guardrail_flags=list(result.guardrail_flags),
    )
    await session.commit()

    async def event_stream() -> AsyncIterator[str]:
        for ev in result.events:
            if ev.type == "token":
                yield _format_sse("token", {"text": ev.text})
            elif ev.type == "citations":
                yield _format_sse("citations", {"citations": citations_payload})
            elif ev.type == "done":
                yield _format_sse("done", {})

    return StreamingResponse(event_stream(), media_type="text/event-stream")
