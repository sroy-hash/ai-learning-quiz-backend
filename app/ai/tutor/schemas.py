"""Data shapes for the tutor (AI2).

The tutor never imports the retrieval package. It only needs a function that
returns ContextChunk objects (see Retriever below). An adapter connects the
real retrieval code to it at integration time.
"""
from typing import Any, Callable, Dict, List, Literal, Optional, Union

from pydantic import BaseModel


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


# A retriever takes (query, org_id, course_id) and returns the best chunks.
Retriever = Callable[[str, str, str], List[ContextChunk]]


class TokenEvent(BaseModel):
    """A piece of the answer text, streamed as it is written."""

    type: Literal["token"] = "token"
    text: str


class CitationsEvent(BaseModel):
    """The sources used, sent once after all tokens."""

    type: Literal["citations"] = "citations"
    citations: List[Citation]


class DoneEvent(BaseModel):
    """The end of the stream."""

    type: Literal["done"] = "done"


TutorEvent = Union[TokenEvent, CitationsEvent, DoneEvent]


def citations_as_json(citations: List[Citation]) -> List[Dict[str, Any]]:
    """Citations as plain dicts, ready for the jsonb column."""
    return [c.model_dump() for c in citations]