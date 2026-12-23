"""Documents: business rules and ownership checks aligned to ``01_schema.sql`` v2."""

from pathlib import PurePosixPath
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.core.errors import Conflict, LLMUnavailable, NotFound
from app.models.content import Document
from app.models.platform import AiJob
from app.repositories import chunks as chunk_repo
from app.repositories import documents as repo
from app.repositories.courses import paginate
from app.schemas.common import Page, PageParams
from app.schemas.documents import ChunkOut, DocumentOut, DocumentUploadOut, SearchHit, SearchRequest
from app.services import storage
from app.services.courses import require_course, require_topics


async def _out(session: AsyncSession, docs: list[Document]) -> list[DocumentOut]:
    counts = await repo.chunk_counts(session, [d.id for d in docs])
    return [
        DocumentOut.model_validate(d).model_copy(
            update={"chunk_count": counts.get(d.id, d.chunk_count or 0)}
        )
        for d in docs
    ]


async def _require(session: AsyncSession, user: CurrentUser, document_id: UUID, lock: bool = False) -> Document:
    doc = await repo.get_document(session, document_id, lock)
    if doc is None:
        raise NotFound("Document not found")
    await require_course(session, user, doc.course_id)
    return doc


async def upload(
    session: AsyncSession, user: CurrentUser, course_id: UUID, file: UploadFile, topic_id: UUID | None
) -> DocumentUploadOut:
    await require_course(session, user, course_id)
    if topic_id:
        await require_topics(session, course_id, [topic_id])
    path, mime, size, content_hash = await storage.save(file, course_id)
    try:
        existing = await repo.get_by_content_hash(session, course_id, content_hash)
        if existing is not None:
            storage.delete(path)
            raise Conflict("This file has already been uploaded to this course")
        name = PurePosixPath((file.filename or "file").replace("\\", "/")).name[-255:]
        doc = Document(
            course_id=course_id,
            topic_id=topic_id,
            filename=name,
            mime_type=mime,
            size_bytes=size,
            storage_path=path,
            content_hash=content_hash,
            uploaded_by=user.user_id,
        )
        session.add(doc)
        await session.flush()
        await session.refresh(doc)
        job = await repo.enqueue(
            session,
            user.user_id,
            "ingest",
            {"document_id": str(doc.id), "course_id": str(course_id)},
            course_id=course_id,
        )
        await session.commit()
    except Conflict:
        raise
    except Exception:
        storage.delete(path)
        raise
    return DocumentUploadOut(document=DocumentOut.model_validate(doc), job_id=job.id)


async def list_documents(
    session: AsyncSession, user: CurrentUser, course_id: UUID, status: str | None, p: PageParams
) -> Page[DocumentOut]:
    await require_course(session, user, course_id)
    stmt = repo.documents_query(course_id, status)
    rows, total = await paginate(session, stmt, p.offset, p.page_size)
    return Page(items=await _out(session, rows), total=total, page=p.page, page_size=p.page_size)


async def get_document(session: AsyncSession, user: CurrentUser, document_id: UUID) -> DocumentOut:
    doc = await _require(session, user, document_id)
    return (await _out(session, [doc]))[0]


async def retry(session: AsyncSession, user: CurrentUser, document_id: UUID) -> AiJob:
    doc = await _require(session, user, document_id, lock=True)
    if doc.status != "failed":
        raise Conflict("Only a failed document can be retried")
    await chunk_repo.delete_by_document(session, doc.course_id, doc.id)
    doc.status = "uploaded"
    doc.error_message = None
    doc.chunk_count = 0
    job = await repo.enqueue(
        session,
        user.user_id,
        "ingest",
        {"document_id": str(doc.id), "course_id": str(doc.course_id)},
        course_id=doc.course_id,
    )
    await session.commit()
    return job


async def delete_document(session: AsyncSession, user: CurrentUser, document_id: UUID) -> None:
    doc = await _require(session, user, document_id)
    path = doc.storage_path
    await session.delete(doc)  # chunks and embeddings cascade
    await session.commit()
    storage.delete(path)


async def list_chunks(session: AsyncSession, user: CurrentUser, document_id: UUID, p: PageParams) -> Page[ChunkOut]:
    doc = await _require(session, user, document_id)
    stmt = chunk_repo.by_document_query(doc.course_id, doc.id)
    rows, total = await paginate(session, stmt, p.offset, p.page_size)
    items = [ChunkOut.model_validate(r) for r in rows]
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


async def search(
    session: AsyncSession, user: CurrentUser, course_id: UUID, body: SearchRequest
) -> list[SearchHit]:
    """Debug endpoint backed by the canonical shared ``HybridRetriever``."""
    await require_course(session, user, course_id)
    try:
        from app.ai.llm import embed
        from app.ai.retrieval.adapters import LLMModuleEmbeddingAdapter
        from app.ai.retrieval.repository import ChunkRepository as RetrievalChunkRepository
        from app.ai.retrieval.service import HybridRetriever
    except (ImportError, AttributeError) as exc:
        raise LLMUnavailable("The AI retrieval pipeline is not available") from exc

    mode_map = {
        "vector": "dense",
        "keyword": "keyword",
        "hybrid": "hybrid",
    }
    search_mode = mode_map.get(body.mode, "hybrid")

    retriever = HybridRetriever(
        chunk_repo=RetrievalChunkRepository(session),
        embedding_client=LLMModuleEmbeddingAdapter(embed, caller="retrieval"),
    )
    try:
        results = await retriever.retrieve(
            course_id=course_id,
            query=body.query,
            mode=search_mode,  # type: ignore[arg-type]
            top_k=body.top_k,
            user_id=user.user_id,
        )
    except Exception as exc:
        raise LLMUnavailable("Retrieval failed; verify embedding provider configuration") from exc

    return [
        SearchHit(
            chunk_id=r.chunk_id,
            document_id=r.document_id,
            content=r.content,
            page_number=r.page,
            score=float(r.score),
        )
        for r in results
    ]
