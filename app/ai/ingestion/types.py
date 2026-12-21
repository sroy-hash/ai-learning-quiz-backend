from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class DocumentStatus(str, Enum):
    """Matches the status field the guide describes: processing -> ready/failed."""

    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class RawPage(BaseModel):
    """One page of extracted text, straight out of the parser — not cleaned yet."""

    page_number: int
    text: str


class Chunk(BaseModel):
    """
    One chunk, ready to be embedded and stored. This does NOT include the
    embedding vector itself — that's attached separately once llm.embed()
    has run, so this type stays usable before and after embedding.
    """

    document_id: str
    page_number: int
    text: str
    token_count: int
    chunk_index: int  # position within the document, for stable ordering
    guardrail_flags: list[str] = []


class EmbeddedChunk(Chunk):
    """A Chunk plus its embedding vector — what actually gets inserted."""

    embedding: list[float]


class IngestResult(BaseModel):
    document_id: str
    status: DocumentStatus
    chunk_count: int = 0
    flagged_chunk_count: int = 0
    warnings: list[str] = []
    error_message: str | None = None
