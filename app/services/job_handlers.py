"""Maps job types (ingest, quiz_generation, assignment_generation, grading, evaluation) to the AI
team's entry points in app.ai.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.ingestion.pipeline import ingest_document
from app.ai.ingestion.types import DocumentStatus
from app.ai.llm.config import settings as llm_settings
from app.core.database import SessionFactory
from app.repositories.ai_ingestion import SQLAlchemyChunkRepository, SQLAlchemyDocumentRepository


async def handle_ingest_job(
    *,
    payload: dict[str, Any],
    session_factory: async_sessionmaker[AsyncSession] = SessionFactory,
) -> dict[str, Any]:
    """Run the AI ingestion pipeline for a single document."""
    raw_doc_id = payload.get("document_id")
    if not raw_doc_id:
        raise ValueError("Ingest job payload is missing 'document_id'")
    document_id = str(UUID(str(raw_doc_id)))

    async with session_factory() as session:
        doc_repo = SQLAlchemyDocumentRepository(session)
        doc_info = await doc_repo.get_document_for_ingestion(document_id)
        chunk_repo = SQLAlchemyChunkRepository(session, UUID(doc_info.course_id))

        result = await ingest_document(
            document_id,
            doc_repo=doc_repo,
            chunk_repo=chunk_repo,
            chunk_tokens=llm_settings.chunk_tokens,
            chunk_overlap=llm_settings.chunk_overlap,
        )

    if result.status == DocumentStatus.FAILED:
        raise RuntimeError(result.error_message or f"Document {document_id} ingestion failed")

    return {
        "document_id": result.document_id,
        "course_id": doc_info.course_id,
        "status": result.status.value,
        "chunk_count": result.chunk_count,
        "flagged_chunk_count": result.flagged_chunk_count,
        "warnings": result.warnings,
    }


async def dispatch_job(
    *,
    job_type: str,
    payload: dict[str, Any],
    org_id: UUID | None = None,
    session_factory: async_sessionmaker[AsyncSession] = SessionFactory,
) -> dict[str, Any]:
    """Dispatch a claimed worker job to its corresponding AI pipeline."""
    del org_id
    if job_type == "ingest":
        return await handle_ingest_job(payload=payload, session_factory=session_factory)
    raise NotImplementedError(f"Unsupported or unwired job type: {job_type!r}")
