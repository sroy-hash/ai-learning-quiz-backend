from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from app.ai.retrieval.schemas import ChunkCandidate, RetrievedChunk


def reciprocal_rank_fusion(
    keyword_results: Sequence[ChunkCandidate],
    semantic_results: Sequence[ChunkCandidate],
    *,
    rrf_k: int = 60,
) -> list[RetrievedChunk]:
    """Fuse ranked keyword and semantic candidate lists via Reciprocal Rank Fusion."""
    scores: dict[UUID, float] = {}
    candidates_by_id: dict[UUID, ChunkCandidate] = {}
    keyword_ranks: dict[UUID, int] = {}
    semantic_ranks: dict[UUID, int] = {}

    for rank, candidate in enumerate(keyword_results, start=1):
        cid = candidate.chunk_id
        candidates_by_id[cid] = candidate
        keyword_ranks[cid] = rank
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

    for rank, candidate in enumerate(semantic_results, start=1):
        cid = candidate.chunk_id
        candidates_by_id.setdefault(cid, candidate)
        semantic_ranks[cid] = rank
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

    fused = [
        RetrievedChunk(
            chunk_id=candidate.chunk_id,
            document_id=candidate.document_id,
            document=candidate.document_name,
            page=candidate.page_number,
            chunk_index=candidate.chunk_index,
            content=candidate.content,
            score=round(scores[cid], 6),
            keyword_rank=keyword_ranks.get(cid),
            semantic_rank=semantic_ranks.get(cid),
        )
        for cid, candidate in candidates_by_id.items()
    ]

    fused.sort(
        key=lambda item: (
            -item.score,
            item.semantic_rank if item.semantic_rank is not None else float("inf"),
            str(item.chunk_id),
        )
    )
    return fused
