"""Production SQLAlchemy adapters for the AI ingestion pipeline (course-scoped)."""

from __future__ import annotations

from inspect import isawaitable
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.ingestion.repository import DocumentForIngestion
from app.ai.ingestion.types import DocumentStatus, EmbeddedChunk
from app.models.content import EMBEDDING_DIM
from app.repositories import chunks as chunk_repo
from app.repositories import documents as doc_repo
from app.services.storage import upload_root


def _resolve_storage_path(storage_path: str, course_id: UUID) -> str:
    raw = Path(storage_path)
    if raw.is_absolute() or raw.exists():
        return str(raw)
    root = upload_root()
    for candidate in (root / raw, root / str(course_id) / raw):
        if candidate.exists():
            return str(candidate)
    return str(root / raw)


class SQLAlchemyDocumentRepository:
    """SQLAlchemy adapter implementing ``app.ai.ingestion.repository.DocumentRepository``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_document_for_ingestion(self, document_id: str) -> DocumentForIngestion:
        doc_uuid = UUID(document_id)
        doc = await doc_repo.get_document(self._session, doc_uuid)
        if doc is None:
            raise ValueError(f"Document {document_id} not found")
        resolved_path = _resolve_storage_path(doc.storage_path, doc.course_id)
        return DocumentForIngestion(
            document_id=str(doc.id),
            org_id=str(doc.course_id),
            course_id=str(doc.course_id),
            file_path=resolved_path,
        )

    async def set_document_status(
        self, document_id: str, status: DocumentStatus, *, error_message: str | None = None
    ) -> None:
        doc_uuid = UUID(document_id)
        if status == DocumentStatus.FAILED:
            # Undo a half-finished delete/insert and clear a broken transaction first.
            pending = self._session.rollback()
            if isawaitable(pending):  # the unit tests use a mock session
                await pending
        doc = await doc_repo.get_document(self._session, doc_uuid)
        if doc is None:
            raise ValueError(f"Document {document_id} not found")
        doc.status = status.value
        doc.error_message = error_message if status == DocumentStatus.FAILED else None
        await self._session.commit()


class SQLAlchemyChunkRepository:
    """Course-scoped SQLAlchemy adapter implementing ``app.ai.ingestion.repository.ChunkRepository``."""

    def __init__(self, session: AsyncSession, course_id: UUID) -> None:
        self._session = session
        self._course_id = course_id

    async def delete_chunks_for_document(self, document_id: str) -> None:
        doc_uuid = UUID(document_id)
        await chunk_repo.delete_by_document(self._session, self._course_id, doc_uuid)
        await self._session.flush()

    async def insert_chunks(self, chunks: list[EmbeddedChunk]) -> None:
        if not chunks:
            return
        rows: list[dict[str, object]] = []
        doc_uuid = UUID(chunks[0].document_id)
        for chunk in chunks:
            if len(chunk.embedding) != EMBEDDING_DIM:
                raise ValueError(
                    f"Chunk {chunk.chunk_index} embedding has {len(chunk.embedding)} dimensions; "
                    f"expected {EMBEDDING_DIM}."
                )
            rows.append(
                {
                    "chunk_index": chunk.chunk_index,
                    "page_number": chunk.page_number,
                    "content": chunk.text,
                    "token_count": chunk.token_count,
                    "embedding": chunk.embedding,
                }
            )
        await chunk_repo.insert_chunks(self._session, self._course_id, doc_uuid, rows)
        await self._session.flush()
