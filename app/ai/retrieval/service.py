from __future__ import annotations

from uuid import UUID

from app.ai.retrieval.pipeline import (
    InjectionGuardrailProtocol,
    QuerySanitizerProtocol,
    RetrievalPipeline,
    RetrievalRequest,
)
from app.ai.retrieval.schemas import (
    ChunkRepositoryProtocol,
    EmbeddingClientProtocol,
    RerankerProtocol,
    RetrievalSettings,
    RetrievedChunk,
    SearchMode,
)


class HybridRetriever:
    """Org- and course-scoped hybrid retriever for the tutor and search debug API."""

    def __init__(
        self,
        chunk_repo: ChunkRepositoryProtocol,
        embedding_client: EmbeddingClientProtocol,
        *,
        reranker: RerankerProtocol | None = None,
        settings: RetrievalSettings | None = None,
        query_sanitizer: QuerySanitizerProtocol | None = None,
        injection_guardrail: InjectionGuardrailProtocol | None = None,
    ) -> None:
        self._pipeline = RetrievalPipeline(
            chunk_repo=chunk_repo,
            embedding_client=embedding_client,
            settings=settings,
            reranker=reranker,
            query_sanitizer=query_sanitizer,
            injection_guardrail=injection_guardrail,
        )

    async def retrieve(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query: str,
        mode: SearchMode = "hybrid",
        top_k: int | None = None,
        min_score: float | None = None,
        user_id: UUID | None = None,
    ) -> list[RetrievedChunk]:
        result = await self._pipeline.run(
            RetrievalRequest(
                org_id=org_id,
                course_id=course_id,
                query=query,
                mode=mode,
                top_k=top_k,
                min_score=min_score,
                user_id=user_id,
            )
        )
        return result.chunks
