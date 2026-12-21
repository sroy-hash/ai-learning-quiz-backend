from __future__ import annotations

from collections.abc import Sequence
from types import SimpleNamespace
from uuid import UUID, uuid4

from app.ai.retrieval import (
    ChunkCandidate,
    ChunkRelevanceScore,
    RerankScoresOutput,
)


class FakeEmbeddingClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, UUID]] = []

    async def embed_query(
        self,
        text: str,
        *,
        org_id: UUID,
        user_id: UUID | None = None,
    ) -> list[float]:
        self.calls.append((text, org_id))
        return [0.1] * 1536


class FakeChunkRepository:
    def __init__(
        self,
        kw_results: list[ChunkCandidate],
        sem_results: list[ChunkCandidate],
    ) -> None:
        self._kw = kw_results
        self._sem = sem_results
        self.seen_scopes: list[tuple[UUID, UUID]] = []

    async def keyword_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query: str,
        limit: int,
    ) -> Sequence[ChunkCandidate]:
        self.seen_scopes.append((org_id, course_id))
        return self._kw[:limit]

    async def semantic_search(
        self,
        *,
        org_id: UUID,
        course_id: UUID,
        query_embedding: Sequence[float],
        limit: int,
    ) -> Sequence[ChunkCandidate]:
        self.seen_scopes.append((org_id, course_id))
        return self._sem[:limit]


class FakeJudgeClient:
    def __init__(
        self,
        scores: list[ChunkRelevanceScore] | None = None,
        *,
        should_fail: bool = False,
    ) -> None:
        self._scores = scores or []
        self._should_fail = should_fail

    async def structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[RerankScoresOutput],
        org_id: UUID,
        user_id: UUID | None = None,
    ) -> RerankScoresOutput:
        if self._should_fail:
            raise RuntimeError("judge unavailable")
        return response_model(scores=self._scores)


class _FakeResult:
    def __init__(self, rows: list[SimpleNamespace]) -> None:
        self._rows = rows

    def mappings(self) -> list[SimpleNamespace]:
        return self._rows


class FakeAsyncSession:
    def __init__(self, rows: list[SimpleNamespace]) -> None:
        self._rows = rows
        self.executed: list[tuple[str, dict[str, object]]] = []

    async def execute(
        self,
        statement: object,
        params: dict[str, object],
    ) -> _FakeResult:
        self.executed.append((str(statement), params))
        return _FakeResult(self._rows)


def make_candidate(
    score: float,
    *,
    chunk_id: UUID | None = None,
    content: str = "Tuples are immutable.",
) -> ChunkCandidate:
    return ChunkCandidate(
        chunk_id=chunk_id or uuid4(),
        document_id=uuid4(),
        document_name="python_notes.pdf",
        page_number=1,
        content=content,
        score=score,
    )
