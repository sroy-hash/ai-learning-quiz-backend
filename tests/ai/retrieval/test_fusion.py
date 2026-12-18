from __future__ import annotations

from uuid import uuid4

from app.ai.retrieval import reciprocal_rank_fusion
from tests.ai.retrieval.fakes import make_candidate


def test_rrf_boosts_chunk_present_in_both_lists() -> None:
    shared_id = uuid4()
    kw_only = make_candidate(0.9)
    shared = make_candidate(0.8, chunk_id=shared_id)
    sem_only = make_candidate(0.95)

    fused = reciprocal_rank_fusion(
        keyword_results=[kw_only, shared],
        semantic_results=[sem_only, shared],
        rrf_k=60,
    )

    assert fused[0].chunk_id == shared_id
    assert fused[0].keyword_rank == 2
    assert fused[0].semantic_rank == 2
    assert fused[0].score == round(2.0 / (60 + 2), 6)
