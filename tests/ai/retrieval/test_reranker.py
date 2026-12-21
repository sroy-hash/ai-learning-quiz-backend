from __future__ import annotations

from uuid import uuid4

import pytest

from app.ai.retrieval import (
    ChunkRelevanceScore,
    LLMJudgeReranker,
    RerankScoresOutput,
    reciprocal_rank_fusion,
    run_retrieval_pipeline,
)
from tests.ai.retrieval.fakes import (
    FakeChunkRepository,
    FakeEmbeddingClient,
    FakeJudgeClient,
    make_candidate,
)


@pytest.mark.asyncio
async def test_llm_judge_reranker_reorders_and_falls_back() -> None:
    org_id = uuid4()
    first_id = uuid4()
    second_id = uuid4()
    repo = FakeChunkRepository(
        kw_results=[
            make_candidate(0.9, chunk_id=first_id),
            make_candidate(0.8, chunk_id=second_id),
        ],
        sem_results=[
            make_candidate(0.9, chunk_id=first_id),
            make_candidate(0.8, chunk_id=second_id),
        ],
    )
    emb = FakeEmbeddingClient()

    reranker = LLMJudgeReranker(
        FakeJudgeClient(
            scores=[
                ChunkRelevanceScore(index=0, relevance=0.2),
                ChunkRelevanceScore(index=1, relevance=0.95),
            ]
        ),
        org_id=org_id,
    )
    reranked = await run_retrieval_pipeline(
        chunk_repo=repo,
        embedding_client=emb,
        org_id=org_id,
        course_id=uuid4(),
        query="tuples",
        reranker=reranker,
    )
    assert [c.chunk_id for c in reranked.chunks] == [second_id, first_id]
    assert reranked.metrics.reranker_used is True

    failing_reranker = LLMJudgeReranker(
        FakeJudgeClient(should_fail=True),
        org_id=org_id,
    )
    fallback = await run_retrieval_pipeline(
        chunk_repo=repo,
        embedding_client=emb,
        org_id=org_id,
        course_id=uuid4(),
        query="tuples",
        reranker=failing_reranker,
    )
    assert [c.chunk_id for c in fallback.chunks] == [first_id, second_id]


@pytest.mark.asyncio
async def test_reranker_single_candidate_skips_judge_call() -> None:
    class _ExplodingJudge:
        async def structured_output(self, **kwargs: object) -> RerankScoresOutput:
            raise AssertionError("judge should not be called for <= 1 candidate")

    reranker = LLMJudgeReranker(_ExplodingJudge(), org_id=uuid4())
    candidates = reciprocal_rank_fusion([make_candidate(0.9)], [])
    result = await reranker.rerank("query", candidates, top_n=5)
    assert result == candidates
