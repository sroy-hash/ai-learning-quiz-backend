"""Data shapes and contracts for the tutor (AI2).

The tutor never imports the retrieval package. It only needs an async callable
that returns ``ContextChunk`` objects (see ``Retriever`` below). An adapter in
``app.ai.retrieval.adapters`` connects the real retrieval pipeline to it.
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict, List, Literal, Optional, Protocol, Union

from pydantic import BaseModel, Field


class ContextChunk(BaseModel):
    """One piece of course material the tutor may use to answer."""

    chunk_id: str
    document_name: str
    page_number: Optional[int] = None  # TXT/MD files may have no page
    content: str
    score: float = 0.0

    def to_citation(self) -> "Citation":
        return Citation(
            chunk_id=self.chunk_id,
            document=self.document_name,
            page=self.page_number,
        )


class Citation(BaseModel):
    """A source reference, as stored in tutor_messages.citations."""

    chunk_id: str
    document: str
    page: Optional[int] = None


class ChatMessage(BaseModel):
    """One message of a conversation (tutor_messages.role and content)."""

    role: Literal["user", "assistant"]
    content: str


# Async retriever: takes (query, course_id) and returns best chunks.
Retriever = Callable[[str, str], Awaitable[List[ContextChunk]]]


class TokenEvent(BaseModel):
    """A piece of the answer text (currently validated, buffered delivery)."""

    type: Literal["token"] = "token"
    text: str


class CitationsEvent(BaseModel):
    """The sources used, sent once after all token events."""

    type: Literal["citations"] = "citations"
    citations: List[Citation]


class DoneEvent(BaseModel):
    """The end of the response event stream."""

    type: Literal["done"] = "done"


TutorEvent = Union[TokenEvent, CitationsEvent, DoneEvent]


def citations_as_json(citations: List[Citation]) -> List[Dict[str, Any]]:
    """Citations as plain dicts, ready for the jsonb column."""
    return [c.model_dump() for c in citations]


class GroundingVerdict(BaseModel):
    """Structured result of checking whether an answer is supported by sources."""

    supported: bool
    reason: str = ""


class ConversationRepository(Protocol):
    """Backend persistence contract for tutor conversations and memory summaries.

    No database columns are assumed here; the backend owns storage layout and
    authorization.
    """

    async def get_history(
        self,
        *,
        course_id: str,
        conversation_id: str,
    ) -> List[ChatMessage]: ...

    async def get_summary(
        self,
        *,
        course_id: str,
        conversation_id: str,
    ) -> Optional[str]: ...

    async def save_turn(
        self,
        *,
        course_id: str,
        conversation_id: str,
        user_message: str,
        assistant_message: str,
        citations: List[Dict[str, Any]],
        grounded: bool = True,
        guardrail_flags: Optional[List[str]] = None,
        summary: Optional[str] = None,
    ) -> None: ...


class TutorResult(BaseModel):
    """Complete validated output from ``run_tutor()``."""

    answer: str
    citations: List[Citation] = Field(default_factory=list)
    events: List[TutorEvent] = Field(default_factory=list)
    rewritten_query: str = ""
    retrieved_chunk_ids: List[str] = Field(default_factory=list)
    contexts: List[str] = Field(default_factory=list)  # the text the answer was written from
    summary: Optional[str] = None
    refused: bool = False
    blocked_reason: Optional[str] = None
    guardrail_flags: List[str] = Field(default_factory=list)
    grounding_ok: bool = True
    regeneration_attempts: int = 0
    delivery_mode: Literal["buffered_validated"] = "buffered_validated"
