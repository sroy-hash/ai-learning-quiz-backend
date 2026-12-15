"""Keyword search over course chunks (AI2).

Sandbox version: searches a Python list with BM25. In the real system the
same job is done by PostgreSQL full-text search on document_chunks.tsv.
No database, no LLM, no network.
"""
import re
from typing import List

from rank_bm25 import BM25Okapi

from app.services.retrieval.schemas import Chunk, RetrievedChunk

# RETRIEVE_TOP_K in the AI Team Guide: candidates from each search.
DEFAULT_TOP_K = 20

# Filler words that say nothing about the topic.
STOPWORDS = frozenset(
    {
        "a", "an", "the", "is", "are", "was", "were", "be", "of", "to", "in",
        "on", "at", "for", "and", "or", "but", "it", "its", "this", "that",
        "these", "those", "with", "as", "by", "from", "what", "which", "who",
        "how", "why", "when", "where", "do", "does", "did", "can", "i", "you",
        "me", "my", "about", "between", "so", "not", "if", "then", "than",
    }
)

# \w+ keeps names like create_task together and splits asyncio.gather in two.
_WORD = re.compile(r"\w+")


def tokenize(text: str) -> List[str]:
    """Lowercase the text and split it into words, without filler words."""
    return [w for w in _WORD.findall(text.lower()) if w not in STOPWORDS]


def keyword_search(
    query: str,
    chunks: List[Chunk],
    org_id: str,
    course_id: str,
    top_k: int = DEFAULT_TOP_K,
) -> List[RetrievedChunk]:
    """Return the chunks that best match the query's words, best first.

    Only chunks of this organisation AND this course are searched.
    Chunks that share no word with the query are not returned.
    """
    if top_k < 1:
        raise ValueError("top_k must be 1 or greater")

    # Step 1: filter first. Other organisations' chunks never reach BM25.
    candidates = [
        c for c in chunks if c.org_id == org_id and c.course_id == course_id
    ]
    query_tokens = tokenize(query)
    if not candidates or not query_tokens:
        return []

    # Step 2: tokenize the candidate chunks.
    corpus = [tokenize(c.content) for c in candidates]
    if not any(corpus):
        return []

    # Step 3: score. BM25 is built only from this course's chunks.
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(query_tokens)

    # A chunk matches only if it shares at least one word with the query.
    query_words = set(query_tokens)
    matches = [
        (float(score), chunk)
        for score, chunk, tokens in zip(scores, candidates, corpus)
        if query_words.intersection(tokens)
    ]

    # Step 4: best first; ties broken by id so results are repeatable.
    matches.sort(key=lambda pair: (-pair[0], pair[1].id))

    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_name=chunk.document_name,
            page_number=chunk.page_number,
            content=chunk.content,
            score=score,
            keyword_rank=rank,
        )
        for rank, (score, chunk) in enumerate(matches[:top_k], start=1)
    ]