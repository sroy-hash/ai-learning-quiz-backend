"""Opt-in live 30-question quiz benchmark (20 MCQs + 10 fill-in-the-blank).

Run manually when evaluating a live provider (do NOT run in CI):
    python -m tests.ai.integration.live_30_question_benchmark --timeout 1800

Uses a diverse multi-topic corpus so the model has enough distinct facts to
generate 30 conceptually unique, source-grounded questions.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from uuid import uuid4

from app.ai.quiz import (
    QuizLLMAdapter,
    SourceChunk,
    check_mcq_balance,
    detect_conceptual_duplicates,
    generate_quiz,
    validate_question_quality,
    validate_question_sources,
)
from tests.ai.quiz.fakes import FakeQuizRepository


def _build_diverse_corpus() -> tuple[list[SourceChunk], list]:
    """Return 6 rich, distinct chunks across 3 topics."""
    t_py, t_rag, t_db = uuid4(), uuid4(), uuid4()
    chunks = [
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_py,
            document_name="python_core.md",
            page_number=1,
            content=(
                "Python lists are mutable ordered sequences enclosed in square brackets. "
                "Python tuples are immutable ordered sequences enclosed in parentheses. "
                "Dictionaries map unique hashable keys to values using curly braces. "
                "Sets store unordered collections of unique elements."
            ),
        ),
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_py,
            document_name="python_core.md",
            page_number=2,
            content=(
                "The def keyword defines a named function in Python. "
                "The return keyword sends a value back to the caller. "
                "Lambda expressions create small anonymous functions with a single expression. "
                "Decorators wrap functions to extend behavior without modifying their source code. "
                "List comprehensions build lists concisely from iterables using bracket syntax."
            ),
        ),
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_rag,
            document_name="rag_architecture.md",
            page_number=1,
            content=(
                "Retrieval-Augmented Generation grounds language model answers in retrieved course passages. "
                "Chunking splits documents into overlapping windows, commonly 800 tokens with 120-token overlap. "
                "Dense retrieval encodes queries and chunks into vector embeddings and ranks by cosine similarity. "
                "Keyword retrieval uses inverted indexes and full-text ranking such as ts_rank_cd in PostgreSQL."
            ),
        ),
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_rag,
            document_name="rag_architecture.md",
            page_number=2,
            content=(
                "Reciprocal Rank Fusion combines keyword and dense result lists using score 1/(k + rank) with k=60. "
                "Optional reranking scores the top candidate chunks with a judge model before selecting the final context. "
                "Grounding verification checks whether every factual sentence in an answer is supported by cited chunks. "
                "Prompt-injection guardrails treat retrieved documents strictly as untrusted data, never instructions."
            ),
        ),
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_db,
            document_name="postgres_pgvector.md",
            page_number=1,
            content=(
                "PostgreSQL with pgvector stores fixed-dimension vector embeddings in vector(1536) columns. "
                "HNSW indexes accelerate approximate nearest-neighbor vector search using cosine distance. "
                "GIN indexes accelerate full-text searches over generated tsvector columns. "
                "Foreign key constraints enforce referential integrity between courses, topics, documents, and chunks."
            ),
        ),
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_db,
            document_name="postgres_pgvector.md",
            page_number=2,
            content=(
                "Background AI jobs use PostgreSQL SELECT ... FOR UPDATE SKIP LOCKED for safe concurrent claiming. "
                "Row-Level Security (RLS) restricts unauthorized direct table access when enabled on public tables. "
                "Content hashing with SHA-256 prevents uploading duplicate files inside the same course. "
                "Argon2 is used for password hashing before storing user credentials."
            ),
        ),
    ]
    return chunks, [t_py, t_rag, t_db]


class _StaticCorpusRetriever:
    def __init__(self, chunks: list[SourceChunk]) -> None:
        self._chunks = chunks

    async def get_topic_chunks(self, course_id, topic_ids):
        topic_set = set(topic_ids)
        return [c for c in self._chunks if c.topic_id in topic_set]


async def run_benchmark(*, batch_size: int, timeout: int) -> int:
    course_id = uuid4()
    trainer_id = uuid4()
    chunks, topic_ids = _build_diverse_corpus()
    retriever = _StaticCorpusRetriever(chunks)
    llm = QuizLLMAdapter(course_id)
    repo = FakeQuizRepository()

    started = time.perf_counter()
    quiz_id = await asyncio.wait_for(
        generate_quiz(
            course_id=course_id,
            created_by=trainer_id,
            topic_ids=topic_ids,
            mcq_count=20,
            fill_blank_count=10,
            difficulty="medium",
            retriever=retriever,
            llm=llm,
            repository=repo,
            split_mixed_batches=True,
            generation_batch_size=batch_size,
        ),
        timeout=timeout,
    )
    elapsed = time.perf_counter() - started
    quiz = repo.quizzes[quiz_id]["quiz"]
    embs = repo.quizzes[quiz_id]["embeddings"]

    mcq_count = sum(1 for q in quiz.questions if q.type == "mcq")
    fb_count = sum(1 for q in quiz.questions if q.type == "fill_blank")
    quality_issues = {
        i: validate_question_quality(q) + validate_question_sources(q, chunks)
        for i, q in enumerate(quiz.questions)
        if validate_question_quality(q) or validate_question_sources(q, chunks)
    }
    dups = detect_conceptual_duplicates(
        questions=list(quiz.questions),
        text_embeddings=embs,
        existing_embeddings=[],
    )
    balance = check_mcq_balance(quiz)

    report = {
        "elapsed_seconds": round(elapsed, 2),
        "batch_size": batch_size,
        "total_questions": len(quiz.questions),
        "mcq_count": mcq_count,
        "fill_blank_count": fb_count,
        "quality_issues": quality_issues,
        "conceptual_duplicates": dups,
        "mcq_balance": balance,
    }
    print(json.dumps(report, indent=2))
    ok = (
        mcq_count == 20
        and fb_count == 10
        and not quality_issues
        and not dups
    )
    return 0 if ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Opt-in live 30-question quiz benchmark")
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run_benchmark(batch_size=args.batch_size, timeout=args.timeout)))


if __name__ == "__main__":
    main()
