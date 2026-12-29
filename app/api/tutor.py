"""Tutor conversations (private to their owner, admins included) and streamed, checked answers (``/api/v1``)."""

import asyncio
import json
import logging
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
    LLMUnavailableError,
    make_grounding_checker,
    make_llm,
    run_tutor,
)
from app.ai.tutor.nodes import number_in_order
from app.ai.tutor.prompts import NOT_FOUND_MESSAGE
from app.core.database import get_session
from app.core.dependencies import CurrentUser, get_current_user
from app.core.errors import Forbidden, NotFound
from app.core.rate_limit import rate_limit
from app.repositories import tutor as repo
from app.repositories.courses import paginate
from app.schemas.common import Page, PageParams, pagination
from app.services.courses import require_course

router = APIRouter(prefix="", tags=["tutor"])
router.dependencies.append(Depends(rate_limit()))
logger = logging.getLogger(__name__)
HISTORY_MESSAGES = 30
KEEP_ALIVE_SECONDS = 10
REFUSED_FLAGS = {"prompt_injection", "abusive_input", "input_too_long", "empty_question"}


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", max_length=200)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


def _reply_kind(content: str, flags: list[str]) -> str:
    """Lets the website tell an answer from "not in the material" and from a refused question."""
    if REFUSED_FLAGS & set(flags):
        return "refused"
    return "not_found" if content == NOT_FOUND_MESSAGE else "answer"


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
    p: PageParams = Depends(pagination),
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Page[dict]:
    await require_course(session, user, course_id)
    rows, total = await paginate(session, repo.conversations_query(course_id, user.user_id), p.offset, p.page_size)
    items = [
        {
            "id": str(r.id),
            "course_id": str(r.course_id),
            "title": r.title,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


@router.get("/tutor/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    convo = await repo.get_conversation(session, conversation_id)
    if convo is None:
        raise NotFound("Conversation not found")
    if convo.user_id != user.user_id:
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
                "kind": _reply_kind(m.content, m.guardrail_flags or []) if m.role == "assistant" else None,
                "guardrail_flags": m.guardrail_flags or [],
                "citations": cits.get(m.id, []),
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
    if convo.user_id != user.user_id:
        raise Forbidden("Not allowed to delete this conversation")
    await require_course(session, user, convo.course_id)
    await session.delete(convo)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/tutor/conversations/{conversation_id}/messages", dependencies=[Depends(rate_limit("ai"))])
async def send_message(
    conversation_id: UUID,
    body: MessageCreate,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """Server-sent events: ``status`` right away, then ``token``, ``citations`` and ``done`` once the answer is checked.

    The answer is sent only after its citations and grounding pass, so a learner never reads an unchecked one.
    If the AI fails, one ``error`` event is sent and nothing is saved.
    """
    convo = await repo.get_conversation(session, conversation_id)
    if convo is None:
        raise NotFound("Conversation not found")
    if convo.user_id != user.user_id:
        raise Forbidden("Not allowed to post to this conversation")
    await require_course(session, user, convo.course_id)
    course_id = str(convo.course_id)

    prior = (await repo.list_messages(session, conversation_id))[-HISTORY_MESSAGES:]
    history: list[ChatMessage] = []
    for m in prior:
        if REFUSED_FLAGS & set(m.guardrail_flags or []):
            continue  # a refused question (and its reply) must not reach the model through the history either
        history.append(ChatMessage(role="assistant" if m.role == "assistant" else "user", content=m.content))
    question = mask_pii(sanitize_user_input(body.content))

    async def answer() -> list[str]:
        from app.ai.llm import embed
        from app.ai.llm.config import settings as ai_settings

        hybrid = HybridRetriever(ChunkRepository(session), LLMModuleEmbeddingAdapter(embed, caller="retrieval"))
        result = await run_tutor(
            course_id=course_id,
            question=body.content,
            history=history,
            retriever=HybridTutorRetrieverAdapter(hybrid),
            llm=make_llm(course_id, caller="tutor"),
            grounding_checker=make_grounding_checker(course_id, caller="tutor_grounding"),
            require_grounding=True,
            summarize_overflow=ai_settings.tutor_summarize_history,
        )
        texts = dict(zip(result.retrieved_chunk_ids, result.contexts, strict=True))
        citations = [{**c.model_dump(), "snippet": texts.get(c.chunk_id, "")[:500]} for c in result.citations]
        kind = _reply_kind(result.answer, result.guardrail_flags)
        grounded = bool(result.grounding_ok and not result.refused and kind == "answer")
        text = number_in_order(result.answer)
        await repo.save_turn(
            session,
            conversation_id=conversation_id,
            user_content=question,
            assistant_content=text,
            citations=citations,
            grounded=grounded,
            guardrail_flags=list(result.guardrail_flags),
        )
        await session.commit()
        return [
            _format_sse("token", {"text": text}),
            _format_sse("citations", {"citations": citations}),
            _format_sse("done", {"grounded": grounded, "kind": kind}),
        ]

    async def event_stream() -> AsyncIterator[str]:
        yield _format_sse("status", {"state": "thinking"})
        task = asyncio.create_task(answer())
        try:
            while not (await asyncio.wait({task}, timeout=KEEP_ALIVE_SECONDS))[0]:
                yield ": still working\n\n"  # keeps proxies from closing a quiet connection
            events = task.result()
        except Exception as exc:
            logger.exception("tutor_answer_failed")
            unavailable = isinstance(exc, LLMUnavailableError)
            code = "llm_unavailable" if unavailable else "internal_error"
            yield _format_sse("error", {"code": code, "message": "The tutor could not answer. Please try again."})
            return
        finally:
            if not task.done():  # the learner closed the page
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        for event in events:
            yield event

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(event_stream(), media_type="text/event-stream", headers=headers)
