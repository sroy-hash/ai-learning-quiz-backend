from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.ai.retrieval.fusion import reciprocal_rank_fusion
from app.ai.retrieval.schemas import (
    ChunkCandidate,
    ChunkRepositoryProtocol,
    EmbeddingClientProtocol,
    RerankerProtocol,
    RetrievalSettings,
    RetrievedChunk,
    SearchMode,
)

logger = logging.getLogger(__name__)

_WHITESPACE_RE = re.compile(r"\s+")
_DEFAULT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"ignore\s+(all\s+)?(previous|prior|your)\s+(rules|instructions)",
        re.IGNORECASE,
    ),
    re.compile(
        r"disregard\s+(all\s+)?(previous|system)\s+(rules|instructions)",
        re.IGNORECASE,
    ),
    re.compile(r"reveal\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode", re.IGNORECASE),
)


class QuerySanitizerProtocol(Protocol):
    """Optional input sanitizer (e.g., AI4's PII masking guardrail)."""

    def sanitize(self, text: str) -> str: ...


class InjectionGuardrailProtocol(Protocol):
    """Detects prompt-injection attempts inside retrieved course chunks."""

    def is_suspicious(self, chunk_text: str) -> bool: ...


class DefaultInjectionGuardrail:
    """Rule-based baseline prompt-injection filter until AI4's guardrail is wired in."""

    def is_suspicious(self, chunk_text: str) -> bool:
        return any(pattern.search(chunk_text) for pattern in _DEFAULT_INJECTION_PATTERNS)


class RetrievalRequest(BaseModel):
    """Input contract for the retrieval pipeline (tutor + search debug endpoint)."""

    model_config = ConfigDict(frozen=True)

    org_id: UUID
    course_id: UUID
    query: str
    mode: SearchMode = "hybrid"
    top_k: int | None = Field(default=None, ge=1, le=50)
    min_score: float | None = Field(default=None, ge=0.0)
    user_id: UUID | None = None


class RetrievalStageMetrics(BaseModel):
    """Observability metrics for structured logs and RAGAS tuning."""

    model_config = ConfigDict(frozen=True)

    mode: SearchMode
    keyword_candidates: int = 0
    semantic_candidates: int = 0
    fused_candidates: int = 0
    excluded_injection_chunks: int = 0
    reranker_used: bool = False
    returned_chunks: int = 0
    duration_ms: float = 0.0


class RetrievalPipelineResult(BaseModel):
    """Structured output returned by RetrievalPipeline.run()."""

    model_config = ConfigDict(frozen=True)

    normalized_query: str
    chunks: list[RetrievedChunk]
    flagged_chunk_ids: list[UUID] = Field(default_factory=list)
    guardrail_flags: list[str] = Field(default_factory=list)
    metrics: RetrievalStageMetrics

    @property
    def has_results(self) -> bool:
        return len(self.chunks) > 0


def _normalize_query(raw_query: str, sanitizer: QuerySanitizerProtocol | None) -> str:
    cleaned = _WHITESPACE_RE.sub(" ", raw_query).strip()
    if not cleaned:
        return ""
    if sanitizer is not None:
        cleaned = _WHITESPACE_RE.sub(" ", sanitizer.sanitize(cleaned)).strip()
    return cleaned


def _candidates_to_chunks(
    candidates: Sequence[ChunkCandidate],
    *,
    is_keyword: bool,
) -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            document=c.document_name,
            page=c.page_number,
            content=c.content,
            score=round(c.score, 6),
            keyword_rank=idx if is_keyword else None,
            semantic_rank=None if is_keyword else idx,
        )
        for idx, c in enumerate(candidates, start=1)
    ]


class RetrievalPipeline:
    """Six-stage org- and course-scoped hybrid retrieval pipeline."""

    def __init__(
        self,
        chunk_repo: ChunkRepositoryProtocol,
        embedding_client: EmbeddingClientProtocol,
        *,
        settings: RetrievalSettings | None = None,
        reranker: RerankerProtocol | None = None,
        query_sanitizer: QuerySanitizerProtocol | None = None,
        injection_guardrail: InjectionGuardrailProtocol | None = None,
    ) -> None:
        self._chunk_repo = chunk_repo
        self._embedding_client = embedding_client
        self._settings = settings or RetrievalSettings()
        self._reranker = reranker
        self._query_sanitizer = query_sanitizer
        self._injection_guardrail = injection_guardrail or DefaultInjectionGuardrail()

    async def _fetch_ranked_candidates(
        self,
        request: RetrievalRequest,
        normalized_query: str,
        candidate_limit: int,
    ) -> tuple[list[RetrievedChunk], int, int]:
        if request.mode == "keyword":
            kw_hits = list(
                await self._chunk_repo.keyword_search(
                    org_id=request.org_id,
                    course_id=request.course_id,
                    query=normalized_query,
                    limit=candidate_limit,
                )
            )
            threshold = (
                request.min_score
                if request.min_score is not None
                else self._settings.min_keyword_score
            )
            ranked = [
                c
                for c in _candidates_to_chunks(kw_hits, is_keyword=True)
                if c.score >= threshold
            ]
            return ranked, len(kw_hits), 0

        if request.mode == "dense":
            query_vector = await self._embedding_client.embed_query(
                normalized_query,
                org_id=request.org_id,
                user_id=request.user_id,
            )
            sem_hits = list(
                await self._chunk_repo.semantic_search(
                    org_id=request.org_id,
                    course_id=request.course_id,
                    query_embedding=query_vector,
                    limit=candidate_limit,
                )
            )
            threshold = (
                request.min_score
                if request.min_score is not None
                else self._settings.min_dense_score
            )
            ranked = [
                c
                for c in _candidates_to_chunks(sem_hits, is_keyword=False)
                if c.score >= threshold
            ]
            return ranked, 0, len(sem_hits)

        query_vector = await self._embedding_client.embed_query(
            normalized_query,
            org_id=request.org_id,
            user_id=request.user_id,
        )
        kw_hits, sem_hits = await asyncio.gather(
            self._chunk_repo.keyword_search(
                org_id=request.org_id,
                course_id=request.course_id,
                query=normalized_query,
                limit=candidate_limit,
            ),
            self._chunk_repo.semantic_search(
                org_id=request.org_id,
                course_id=request.course_id,
                query_embedding=query_vector,
                limit=candidate_limit,
            ),
        )
        filtered_sem = [
            hit for hit in sem_hits if hit.score >= self._settings.min_dense_score
        ]
        fused = reciprocal_rank_fusion(
            kw_hits,
            filtered_sem,
            rrf_k=self._settings.rrf_k,
        )
        threshold = (
            request.min_score
            if request.min_score is not None
            else self._settings.min_rrf_score
        )
        ranked = [chunk for chunk in fused if chunk.score >= threshold]
        return ranked, len(kw_hits), len(sem_hits)

    async def run(self, request: RetrievalRequest) -> RetrievalPipelineResult:
        started = time.perf_counter()

        # Stage 1: Normalize and sanitize query
        normalized_query = _normalize_query(request.query, self._query_sanitizer)
        if not normalized_query:
            return RetrievalPipelineResult(
                normalized_query="",
                chunks=[],
                metrics=RetrievalStageMetrics(
                    mode=request.mode,
                    duration_ms=round((time.perf_counter() - started) * 1000, 2),
                ),
            )

        final_top_k = request.top_k or self._settings.context_top_n
        candidate_limit = max(self._settings.retrieve_top_k, final_top_k)

        # Stage 2 & 3: Candidate retrieval + fusion
        ranked, kw_count, sem_count = await self._fetch_ranked_candidates(
            request, normalized_query, candidate_limit
        )
        fused_count = len(ranked)

        # Stage 4: Exclude prompt-injection chunks before context reaches the LLM
        safe_chunks: list[RetrievedChunk] = []
        flagged_chunk_ids: list[UUID] = []
        for chunk in ranked:
            if self._injection_guardrail.is_suspicious(chunk.content):
                flagged_chunk_ids.append(chunk.chunk_id)
            else:
                safe_chunks.append(chunk)

        guardrail_flags = (
            ["prompt_injection_in_chunk"] if flagged_chunk_ids else []
        )

        # Stage 5: Optional reranking on top N fused candidates
        reranker_used = False
        if self._reranker is not None and safe_chunks:
            rerank_pool = safe_chunks[: self._settings.rerank_top_n]
            safe_chunks = await self._reranker.rerank(
                normalized_query,
                rerank_pool,
                top_n=final_top_k,
            )
            reranker_used = True

        # Stage 6: Final selection and privacy-safe structured logging
        selected = safe_chunks[:final_top_k]
        duration_ms = round((time.perf_counter() - started) * 1000, 2)

        metrics = RetrievalStageMetrics(
            mode=request.mode,
            keyword_candidates=kw_count,
            semantic_candidates=sem_count,
            fused_candidates=fused_count,
            excluded_injection_chunks=len(flagged_chunk_ids),
            reranker_used=reranker_used,
            returned_chunks=len(selected),
            duration_ms=duration_ms,
        )

        # Log only IDs and counts — never query text or document content
        logger.info(
            "retrieval_pipeline_completed",
            extra={
                "org_id": str(request.org_id),
                "course_id": str(request.course_id),
                "mode": request.mode,
                "returned_chunks": metrics.returned_chunks,
                "excluded_injection_chunks": metrics.excluded_injection_chunks,
                "duration_ms": metrics.duration_ms,
            },
        )

        return RetrievalPipelineResult(
            normalized_query=normalized_query,
            chunks=selected,
            flagged_chunk_ids=flagged_chunk_ids,
            guardrail_flags=guardrail_flags,
            metrics=metrics,
        )


async def run_retrieval_pipeline(
    *,
    chunk_repo: ChunkRepositoryProtocol,
    embedding_client: EmbeddingClientProtocol,
    org_id: UUID,
    course_id: UUID,
    query: str,
    mode: SearchMode = "hybrid",
    top_k: int | None = None,
    min_score: float | None = None,
    user_id: UUID | None = None,
    settings: RetrievalSettings | None = None,
    reranker: RerankerProtocol | None = None,
    query_sanitizer: QuerySanitizerProtocol | None = None,
    injection_guardrail: InjectionGuardrailProtocol | None = None,
) -> RetrievalPipelineResult:
    """Convenience entry point for B2's search endpoint and AI2's tutor graph."""
    pipeline = RetrievalPipeline(
        chunk_repo=chunk_repo,
        embedding_client=embedding_client,
        settings=settings,
        reranker=reranker,
        query_sanitizer=query_sanitizer,
        injection_guardrail=injection_guardrail,
    )
    request = RetrievalRequest(
        org_id=org_id,
        course_id=course_id,
        query=query,
        mode=mode,
        top_k=top_k,
        min_score=min_score,
        user_id=user_id,
    )
    return await pipeline.run(request)
