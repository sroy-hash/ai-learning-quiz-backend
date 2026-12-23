"""AI package public entry points for backend services and worker."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm.client import embed
from app.ai.retrieval.adapters import LLMModuleEmbeddingAdapter
from app.ai.retrieval.repository import ChunkRepository
from app.ai.retrieval.schemas import SearchMode
from app.ai.retrieval.service import HybridRetriever
from app.core.database import SessionFactory


@asynccontextmanager
async def _resolve_session(session: AsyncSession | None):
    if session is not None:
        yield session
        return
    async with SessionFactory() as new_session:
        yield new_session


async def retrieve(
    *,
    course_id: UUID,
    query: str,
    org_id: UUID | None = None,
    top_k: int = 5,
    mode: str = "hybrid",
    min_score: float | None = None,
    user_id: UUID | None = None,
    session: AsyncSession | None = None,
) -> list[dict[str, Any]]:
    """Retrieve ranked chunks for a course using vector, keyword, or hybrid RRF search."""
    normalized_mode: SearchMode = "dense" if mode == "vector" else mode  # type: ignore[assignment]
    effective_org_id = org_id or course_id
    async with _resolve_session(session) as db_session:
        retriever = HybridRetriever(
            chunk_repo=ChunkRepository(db_session),
            embedding_client=LLMModuleEmbeddingAdapter(embed, caller="retrieval"),
        )
        chunks = await retriever.retrieve(
            org_id=effective_org_id,
            course_id=course_id,
            query=query,
            mode=normalized_mode,
            top_k=top_k,
            min_score=min_score,
            user_id=user_id,
        )
    return [
        {
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "content": chunk.content,
            "page_number": chunk.page,
            "chunk_index": chunk.chunk_index,
            "score": chunk.score,
        }
        for chunk in chunks
    ]


__all__ = ["retrieve"]
