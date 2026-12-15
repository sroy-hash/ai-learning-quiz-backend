"""Semantic (meaning-based) search over course chunks (AI2).

Sandbox version: compares embeddings in Python with cosine similarity. In the
real system pgvector does this on document_chunks.embedding.

The function that turns the question into numbers is passed in
(embed_query), so this file never talks to an LLM. No database, no network.
"""
from typing import Callable, List

import numpy as np

from app.services.retrieval.schemas import Chunk, RetrievedChunk

# RETRIEVE_TOP_K in the AI Team Guide: candidates from each search.
DEFAULT_TOP_K = 20

# Turns one piece of text into a list of numbers (an embedding).
EmbedQueryFn = Callable[[str], List[float]]


def semantic_search(
    query: str,
    chunks: List[Chunk],
    org_id: str,
    course_id: str,
    embed_query: EmbedQueryFn,
    top_k: int = DEFAULT_TOP_K,
) -> List[RetrievedChunk]:
    """Return the chunks closest in meaning to the query, best first.

    Only chunks of this organisation AND this course are searched.
    The score is the cosine similarity (1 = same meaning, 0 = unrelated).
    """
    if top_k < 1:
        raise ValueError("top_k must be 1 or greater")

    # Step 1: filter first, and keep only chunks that have an embedding.
    candidates = [
        c
        for c in chunks
        if c.org_id == org_id
        and c.course_id == course_id
        and c.embedding is not None
    ]
    if not candidates or not query.strip():
        return []

    # Step 2: embed the question (one call).
    query_vec = np.array(embed_query(query), dtype=float)
    query_norm = float(np.linalg.norm(query_vec))
    if query_norm == 0:
        return []

    for chunk in candidates:
        if len(chunk.embedding) != query_vec.shape[0]:
            raise ValueError(
                "embedding dimension mismatch: query has %d numbers, chunk %s has %d. "
                "Chunks and queries must use the same embedding model."
                % (query_vec.shape[0], chunk.id, len(chunk.embedding))
            )

    # Step 3: cosine similarity = (a . b) / (|a| * |b|), for every chunk at once.
    matrix = np.array([c.embedding for c in candidates], dtype=float)
    norms = np.linalg.norm(matrix, axis=1)
    usable = norms > 0  # an all-zero vector has no direction: skip it
    sims = np.zeros(len(candidates))
    sims[usable] = (matrix[usable] @ query_vec) / (norms[usable] * query_norm)
    sims = np.clip(sims, -1.0, 1.0)

    pairs = [
        (float(sims[i]), candidates[i])
        for i in range(len(candidates))
        if usable[i]
    ]

    # Step 4: best first; ties broken by id so results are repeatable.
    pairs.sort(key=lambda pair: (-pair[0], pair[1].id))

    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_name=chunk.document_name,
            page_number=chunk.page_number,
            content=chunk.content,
            score=score,
            semantic_rank=rank,
        )
        for rank, (score, chunk) in enumerate(pairs[:top_k], start=1)
    ]