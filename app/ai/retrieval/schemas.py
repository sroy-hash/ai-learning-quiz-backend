from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

SearchMode = Literal["hybrid", "dense", "keyword"]


class RetrievalSettings(BaseModel):
    """Shared retrieval parameters loaded from environment variables."""

    retrieve_top_k: int = Field(
        default_factory=lambda: int(os.getenv("RETRIEVE_TOP_K", "20")), ge=1
    )
    context_top_n: int = Field(
        default_factory=lambda: int(os.getenv("CONTEXT_TOP_N", "5")), ge=1
    )
    rrf_k: int = Field(default_factory=lambda: int(os.getenv("RRF_K", "60")), ge=1)
    # RRF scores max out at 2/(60+1) ~= 0.0328, so thresholds are mode-specific
    min_rrf_score: float = Field(default=0.01, ge=0.0)
    min_dense_score: float = Field(default=0.25, ge=0.0, le=1.0)
    min_keyword_score: float = Field(default=0.01, ge=0.0)
    rerank_top_n: int = Field(default=10, ge=1)


class ChunkCandidate(BaseModel):
    """Raw search hit returned by keyword or semantic search."""

    model_config = ConfigDict(frozen=True)

    chunk_id: UUID
    document_id: UUID
    document_name: str
    page_number: int | None = None
    chunk_index: int | None = None
    content: str
    score: float


class RetrievedChunk(BaseModel):
    """Final ranked chunk returned to the AI tutor and search debug endpoint."""

    model_config = ConfigDict(frozen=True)

    chunk_id: UUID
    document_id: UUID
    document: str
    page: int | None = None
    chunk_index: int | None = None
    content: str
    score: float
    keyword_rank: int | None = None
    semantic_rank: int | None = None


class EmbeddingClientProtocol(Protocol):
    """Adapter contract for AI1's shared LLM/embedding module."""

    async def embed_query(
        self,
        text: str,
        *,
        org_id: UUID,
        user_id: UUID | None = None,
    ) -> list[float]: ...


class ChunkRepositoryProtocol(Protocol):
    """Database search contract. org_id and course_id are always required."""

    async def keyword_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query: str,
        limit: int,
    ) -> Sequence[ChunkCandidate]: ...

    async def semantic_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query_embedding: Sequence[float],
        limit: int,
    ) -> Sequence[ChunkCandidate]: ...


class RerankerProtocol(Protocol):
    """Optional reranker (enable only if RAGAS shows improvement)."""

    async def rerank(
        self,
        query: str,
        candidates: Sequence[RetrievedChunk],
        *,
        top_n: int,
    ) -> list[RetrievedChunk]: ...
