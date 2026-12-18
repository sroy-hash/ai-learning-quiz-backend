from __future__ import annotations

from uuid import uuid4

import pytest

from app.ai.retrieval import HybridRetriever, RetrievalSettings
from tests.ai.retrieval.fakes import (
    FakeChunkRepository,
    FakeEmbeddingClient,
    make_candidate,
)


@pytest.mark.asyncio
async def test_hybrid_retriever_enforces_scope_and_threshold() -> None:
    org_id = uuid4()
    course_id = uuid4()
    shared_id = uuid4()
    low_dense_id = uuid4()

    repo = FakeChunkRepository(
        kw_results=[make_candidate(0.8, chunk_id=shared_id)],
        sem_results=[
            make_candidate(0.9, chunk_id=low_dense_id),
            make_candidate(0.85, chunk_id=shared_id),
        ],
    )
    emb = FakeEmbeddingClient()
    retriever = HybridRetriever(
        chunk_repo=repo,
        embedding_client=emb,
        settings=RetrievalSettings(context_top_n=5, min_dense_score=0.25),
    )

    results = await retriever.retrieve(
        org_id=org_id,
        course_id=course_id,
        query="difference between list and tuple",
    )

    assert len(results) == 2
    assert results[0].chunk_id == shared_id
    assert repo.seen_scopes == [(org_id, course_id), (org_id, course_id)]
    assert emb.calls == [("difference between list and tuple", org_id)]


@pytest.mark.asyncio
async def test_keyword_mode_skips_embedding_call() -> None:
    repo = FakeChunkRepository(kw_results=[make_candidate(0.5)], sem_results=[])
    emb = FakeEmbeddingClient()
    retriever = HybridRetriever(chunk_repo=repo, embedding_client=emb)

    results = await retriever.retrieve(
        org_id=uuid4(),
        course_id=uuid4(),
        query="tuples",
        mode="keyword",
    )

    assert len(results) == 1
    assert emb.calls == []


@pytest.mark.asyncio
async def test_dense_mode_filters_by_min_dense_score() -> None:
    repo = FakeChunkRepository(
        kw_results=[],
        sem_results=[make_candidate(0.8), make_candidate(0.1)],
    )
    emb = FakeEmbeddingClient()
    retriever = HybridRetriever(
        chunk_repo=repo,
        embedding_client=emb,
        settings=RetrievalSettings(min_dense_score=0.25),
    )

    results = await retriever.retrieve(
        org_id=uuid4(),
        course_id=uuid4(),
        query="tuples",
        mode="dense",
    )

    assert len(results) == 1
    assert results[0].score == 0.8
    assert results[0].semantic_rank == 1


@pytest.mark.asyncio
async def test_empty_query_returns_empty_without_calls() -> None:
    repo = FakeChunkRepository(kw_results=[make_candidate(0.9)], sem_results=[])
    emb = FakeEmbeddingClient()
    retriever = HybridRetriever(chunk_repo=repo, embedding_client=emb)

    results = await retriever.retrieve(
        org_id=uuid4(),
        course_id=uuid4(),
        query="   ",
    )

    assert results == []
    assert repo.seen_scopes == []
    assert emb.calls == []
