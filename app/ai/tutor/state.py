"""LangGraph state definition for the AI tutor pipeline."""
from __future__ import annotations

from typing import List, NotRequired, Optional, TypedDict

from app.ai.tutor.schemas import ChatMessage, Citation, ContextChunk, TutorEvent


class TutorState(TypedDict):
    # Request context
    org_id: str
    course_id: str
    question: str
    conversation_id: NotRequired[Optional[str]]

    # Conversation memory
    history: NotRequired[List[ChatMessage]]
    memory_summary: NotRequired[Optional[str]]
    recent_history: NotRequired[List[ChatMessage]]

    # Guardrail + query stages
    sanitized_question: NotRequired[str]
    rewritten_query: NotRequired[str]
    refused: NotRequired[bool]
    blocked_reason: NotRequired[Optional[str]]
    guardrail_flags: NotRequired[List[str]]

    # Retrieval + generation
    chunks: NotRequired[List[ContextChunk]]
    answer: NotRequired[str]

    # Validation + grounding
    citations: NotRequired[List[Citation]]
    citation_errors: NotRequired[List[str]]
    grounding_ok: NotRequired[bool]
    grounding_reason: NotRequired[str]
    regeneration_attempts: int

    # Buffered validated delivery
    events: NotRequired[List[TutorEvent]]
