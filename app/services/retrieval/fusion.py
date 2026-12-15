"""Reciprocal Rank Fusion (RRF): merge keyword and semantic results.

Pure Python: no database, no LLM. Uses only the rank (position) of each
chunk in each list, so the two searches do not need comparable scores.
"""
from typing import Dict, List

from app.services.retrieval.schemas import RetrievedChunk

# Default from the AI Team Guide (RRF_K). Config will override it later.
DEFAULT_RRF_K = 60


def reciprocal_rank_fusion(
    keyword_results: List[RetrievedChunk],
    semantic_results: List[RetrievedChunk],
    k: int = DEFAULT_RRF_K,
) -> List[RetrievedChunk]:
    """Merge two ranked lists (best first) into one list, best first.

    Each chunk scores the sum of 1 / (k + rank) over the lists it appears in.
    The returned chunks carry the fused score and their rank in each list.
    """
    if k < 0:
        raise ValueError("k must be 0 or greater")

    merged: Dict[str, RetrievedChunk] = {}
    scores: Dict[str, float] = {}

    # Keyword list: rank 1 is the first item.
    for rank, chunk in enumerate(keyword_results, start=1):
        existing = merged.get(chunk.chunk_id)
        if existing is not None and existing.keyword_rank is not None:
            continue  # duplicate inside the same list: count it once
        base = existing if existing is not None else chunk
        merged[chunk.chunk_id] = base.model_copy(update={"keyword_rank": rank})
        scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1.0 / (k + rank)

    # Semantic list: same idea.
    for rank, chunk in enumerate(semantic_results, start=1):
        existing = merged.get(chunk.chunk_id)
        if existing is not None and existing.semantic_rank is not None:
            continue
        base = existing if existing is not None else chunk
        merged[chunk.chunk_id] = base.model_copy(update={"semantic_rank": rank})
        scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1.0 / (k + rank)

    fused = [
        chunk.model_copy(update={"score": scores[chunk_id]})
        for chunk_id, chunk in merged.items()
    ]

    def sort_key(chunk: RetrievedChunk):
        ranks = [r for r in (chunk.keyword_rank, chunk.semantic_rank) if r is not None]
        # Highest score first; ties: better best-rank first, then chunk_id.
        return (-chunk.score, min(ranks), chunk.chunk_id)

    fused.sort(key=sort_key)
    return fused