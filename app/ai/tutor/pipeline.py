"""Public entry points for the AI tutor pipeline.

NOTE: Delivery is currently **buffered and validated** — the complete answer
passes citation validation and grounding verification before ``TokenEvent``,
``CitationsEvent``, and ``DoneEvent`` are emitted. True provider token
streaming is NOT implemented yet because ``app.ai.llm`` does not expose a
streaming interface.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import List, Optional

from app.ai.contracts.common import to_uuid_str
from app.ai.tutor.dependencies import AnswerLLM, GroundingChecker
from app.ai.tutor.graph import build_tutor_graph
from app.ai.tutor.schemas import (
    ChatMessage,
    ConversationRepository,
    Retriever,
    TutorEvent,
    TutorResult,
)
from app.ai.tutor.state import TutorState


async def run_tutor(
    *,
    org_id: str,
    course_id: str,
    question: str,
    retriever: Retriever,
    llm: AnswerLLM,
    history: Optional[List[ChatMessage]] = None,
    memory_summary: Optional[str] = None,
    conversation_id: Optional[str] = None,
    conversation_repo: Optional[ConversationRepository] = None,
    grounding_checker: Optional[GroundingChecker] = None,
    require_grounding: bool = True,
    summarize_overflow: bool = False,
) -> TutorResult:
    """Execute the full validated AI tutor workflow and return ``TutorResult``."""
    validated_org_id = to_uuid_str(org_id, field_name="org_id")
    validated_course_id = to_uuid_str(course_id, field_name="course_id")

    graph = build_tutor_graph(
        llm=llm,
        retriever=retriever,
        grounding_checker=grounding_checker,
        require_grounding=require_grounding,
        conversation_repo=conversation_repo,
        summarize_overflow=summarize_overflow,
    )

    initial_state: TutorState = {
        "org_id": validated_org_id,
        "course_id": validated_course_id,
        "question": question,
        "conversation_id": conversation_id,
        "history": list(history or []),
        "memory_summary": memory_summary,
        "regeneration_attempts": 0,
    }

    final_state = await graph.ainvoke(initial_state)

    return TutorResult(
        answer=final_state.get("answer", ""),
        citations=final_state.get("citations", []),
        events=final_state.get("events", []),
        rewritten_query=final_state.get("rewritten_query", ""),
        retrieved_chunk_ids=[c.chunk_id for c in final_state.get("chunks", [])],
        summary=final_state.get("memory_summary"),
        refused=bool(final_state.get("refused", False)),
        blocked_reason=final_state.get("blocked_reason"),
        guardrail_flags=list(final_state.get("guardrail_flags", [])),
        grounding_ok=bool(final_state.get("grounding_ok", True)),
        regeneration_attempts=int(final_state.get("regeneration_attempts", 0)),
    )


async def stream_tutor(
    *,
    org_id: str,
    course_id: str,
    question: str,
    retriever: Retriever,
    llm: AnswerLLM,
    history: Optional[List[ChatMessage]] = None,
    memory_summary: Optional[str] = None,
    conversation_id: Optional[str] = None,
    conversation_repo: Optional[ConversationRepository] = None,
    grounding_checker: Optional[GroundingChecker] = None,
    require_grounding: bool = True,
    summarize_overflow: bool = False,
) -> AsyncIterator[TutorEvent]:
    """Yield buffered, validated tutor events: ``token``, ``citations``, ``done``."""
    result = await run_tutor(
        org_id=org_id,
        course_id=course_id,
        question=question,
        retriever=retriever,
        llm=llm,
        history=history,
        memory_summary=memory_summary,
        conversation_id=conversation_id,
        conversation_repo=conversation_repo,
        grounding_checker=grounding_checker,
        require_grounding=require_grounding,
        summarize_overflow=summarize_overflow,
    )
    for event in result.events:
        yield event
