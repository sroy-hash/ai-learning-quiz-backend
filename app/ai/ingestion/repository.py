from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .types import DocumentStatus, EmbeddedChunk


@dataclass
class DocumentForIngestion:
    """What the pipeline needs to know about a document to ingest it.
    The real version of this will come from B1/B2's repository layer —
    this is just the shape we're asking them for."""

    document_id: str
    org_id: str
    course_id: str
    file_path: str


class DocumentRepository(Protocol):
    """
    The contract we need from the backend for documents. AI1 never writes
    SQL directly — whoever implements this (B1/B2, most likely) owns the
    actual database access; we only call these two methods.
    """

    async def get_document_for_ingestion(self, document_id: str) -> DocumentForIngestion:
        ...

    async def set_document_status(
        self, document_id: str, status: DocumentStatus, *, error_message: str | None = None
    ) -> None:
        ...


class ChunkRepository(Protocol):
    """The contract we need from the backend for chunk storage."""

    async def delete_chunks_for_document(self, document_id: str) -> None:
        """Called before inserting new chunks, so re-running ingestion on
        the same document never creates duplicates (see the guide's
        acceptance criterion on idempotent re-ingestion)."""
        ...

    async def insert_chunks(self, chunks: list[EmbeddedChunk]) -> None:
        ...


# --- Fake implementations, for local testing only -------------------------
# These are NOT for production use. They exist so the pipeline can be run
# and smoke-tested before B1/B2's real repository functions exist. Delete
# or move these to a tests/ folder once the real ones are wired in.


@dataclass
class FakeDocumentRepository:
    documents: dict[str, DocumentForIngestion] = field(default_factory=dict)
    statuses: dict[str, DocumentStatus] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)

    def add(self, doc: DocumentForIngestion) -> None:
        self.documents[doc.document_id] = doc

    async def get_document_for_ingestion(self, document_id: str) -> DocumentForIngestion:
        return self.documents[document_id]

    async def set_document_status(
        self, document_id: str, status: DocumentStatus, *, error_message: str | None = None
    ) -> None:
        self.statuses[document_id] = status
        if error_message:
            self.errors[document_id] = error_message


@dataclass
class FakeChunkRepository:
    chunks_by_document: dict[str, list[EmbeddedChunk]] = field(default_factory=dict)

    async def delete_chunks_for_document(self, document_id: str) -> None:
        self.chunks_by_document.pop(document_id, None)

    async def insert_chunks(self, chunks: list[EmbeddedChunk]) -> None:
        for chunk in chunks:
            self.chunks_by_document.setdefault(chunk.document_id, []).append(chunk)
