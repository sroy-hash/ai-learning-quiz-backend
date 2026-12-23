"""Opt-in live large-scale quiz benchmark (default: 20 MCQs + 10 fill-in-the-blank).

Run manually when evaluating a live provider (do NOT run in CI):
    python -m tests.ai.integration.live_30_question_benchmark --batch-size 3 --judge-batch-size 3 --timeout 5400

Uses a diverse multi-topic corpus so the model has enough distinct facts to
generate 30+ conceptually unique, source-grounded questions.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import time
from pathlib import Path
from uuid import uuid4

from app.ai.quiz import (
    QuizLLMAdapter,
    SourceChunk,
    generate_quiz,
)
from app.ai.quiz.quality import (
    DEFAULT_JUDGE_BATCH_SIZE,
    check_mcq_balance,
    detect_conceptual_duplicates,
    validate_code_keyword_casing,
    validate_question_quality,
    validate_question_sources,
)
from tests.ai.quiz.fakes import FakeQuizRepository


def _build_diverse_corpus() -> tuple[list[SourceChunk], list]:
    """Return 10 rich, distinct chunks across 4 topics (35+ distinct facts)."""
    t_py, t_rag, t_db, t_api = uuid4(), uuid4(), uuid4(), uuid4()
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
                "The lambda keyword creates small anonymous functions with a single expression. "
                "Decorators wrap functions to extend behavior without modifying their source code. "
                "List comprehensions build lists concisely from iterables using bracket syntax."
            ),
        ),
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_py,
            document_name="python_core.md",
            page_number=3,
            content=(
                "The try and except keywords handle runtime exceptions safely. "
                "The finally block always executes regardless of whether an exception occurred. "
                "The import keyword loads external modules into the current namespace. "
                "The yield keyword turns a function into a lazy generator that produces values one at a time. "
                "The async and await keywords enable cooperative concurrency on an event loop."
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
            topic_id=t_rag,
            document_name="rag_architecture.md",
            page_number=3,
            content=(
                "RAGAS evaluates tutor quality across faithfulness, answer relevancy, context precision, and context recall. "
                "The documented faithfulness acceptance target is at least 0.85. "
                "The documented context precision target is at least 0.70. "
                "Conversational memory retains the latest six messages and can summarize older turns."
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
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_api,
            document_name="backend_api.md",
            page_number=1,
            content=(
                "FastAPI validates HTTP request and response payloads automatically using Pydantic v2 schemas. "
                "JWT access tokens carry the authenticated user identity, role, issued-at, and expiry claims. "
                "Server-Sent Events stream validated tutor responses as token, citations, and done events. "
                "Refresh tokens rotate within a family_id chain and store only SHA-256 token hashes in PostgreSQL."
            ),
        ),
        SourceChunk(
            chunk_id=uuid4(),
            topic_id=t_api,
            document_name="backend_api.md",
            page_number=2,
            content=(
                "HTTP status 202 Accepted indicates an asynchronous background AI job has been queued. "
                "HTTP status 409 Conflict rejects duplicate file uploads or invalid state transitions. "
                "HTTP status 403 Forbidden denies access when an authenticated user lacks the required role. "
                "HTTP status 401 Unauthorized rejects requests with missing or invalid bearer tokens."
            ),
        ),
    ]
    return chunks, [t_py, t_rag, t_db, t_api]


class _StaticCorpusRetriever:
    def __init__(self, chunks: list[SourceChunk]) -> None:
        self._chunks = chunks

    async def get_topic_chunks(self, course_id, topic_ids):
        topic_set = set(topic_ids)
        return [c for c in self._chunks if c.topic_id in topic_set]


async def run_benchmark(
    *,
    mcq_count: int,
    fill_blank_count: int,
    batch_size: int,
    judge_batch_size: int,
    timeout: int,
    output_path: str | None = None,
) -> int:
    course_id = uuid4()
    trainer_id = uuid4()
    chunks, topic_ids = _build_diverse_corpus()
    retriever = _StaticCorpusRetriever(chunks)
    llm = QuizLLMAdapter(course_id)
    repo = FakeQuizRepository()
    source_text = "\n".join(c.content for c in chunks)

    print(
        f"Starting live quiz benchmark: mcq={mcq_count}, fill_blank={fill_blank_count}, "
        f"batch_size={batch_size}, judge_batch_size={judge_batch_size}, timeout={timeout}s, "
        f"corpus_chunks={len(chunks)}, topics={len(topic_ids)}",
        flush=True,
    )
    started = time.perf_counter()
    quiz_id = await asyncio.wait_for(
        generate_quiz(
            course_id=course_id,
            created_by=trainer_id,
            topic_ids=topic_ids,
            mcq_count=mcq_count,
            fill_blank_count=fill_blank_count,
            difficulty="medium",
            retriever=retriever,
            llm=llm,
            repository=repo,
            split_mixed_batches=True,
            generation_batch_size=batch_size,
            judge_batch_size=judge_batch_size,
        ),
        timeout=timeout,
    )
    elapsed = time.perf_counter() - started
    quiz = repo.quizzes[quiz_id]["quiz"]
    embs = repo.quizzes[quiz_id]["embeddings"]

    actual_mcq = sum(1 for q in quiz.questions if q.type == "mcq")
    actual_fb = sum(1 for q in quiz.questions if q.type == "fill_blank")
    quality_issues = {
        i: validate_question_quality(q) + validate_code_keyword_casing(q, source_text=source_text)
        for i, q in enumerate(quiz.questions)
        if validate_question_quality(q) or validate_code_keyword_casing(q, source_text=source_text)
    }
    source_issues = {
        i: validate_question_sources(q, chunks)
        for i, q in enumerate(quiz.questions)
        if validate_question_sources(q, chunks)
    }
    dups = detect_conceptual_duplicates(
        questions=list(quiz.questions),
        text_embeddings=embs,
        existing_embeddings=[],
    )
    balance = check_mcq_balance(quiz)
    questions_dump = [q.model_dump(mode="json") for q in quiz.questions]

    report = {
        "elapsed_seconds": round(elapsed, 2),
        "requested": {"mcq": mcq_count, "fill_blank": fill_blank_count},
        "generated": {"total": len(quiz.questions), "mcq": actual_mcq, "fill_blank": actual_fb},
        "batch_size": batch_size,
        "judge_batch_size": judge_batch_size,
        "quality_issues": quality_issues,
        "source_issues": source_issues,
        "conceptual_duplicates": dups,
        "mcq_balance": balance,
        "questions": questions_dump,
    }
    text = json.dumps(report, indent=2)
    print(text, flush=True)
    if output_path:
        Path(output_path).write_text(text, encoding="utf-8")
        print(f"Saved full benchmark report to {output_path}", flush=True)

    ok = (
        actual_mcq == mcq_count
        and actual_fb == fill_blank_count
        and not quality_issues
        and not source_issues
        and not dups
    )
    return 0 if ok else 1


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(description="Opt-in live large-scale quiz benchmark")
    parser.add_argument("--mcq-count", type=int, default=20)
    parser.add_argument("--fill-blank-count", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=3)
    parser.add_argument("--judge-batch-size", type=int, default=DEFAULT_JUDGE_BATCH_SIZE)
    parser.add_argument("--timeout", type=int, default=5400)
    parser.add_argument("--output", type=str, default=None)
    args = parser.parse_args()
    raise SystemExit(
        asyncio.run(
            run_benchmark(
                mcq_count=args.mcq_count,
                fill_blank_count=args.fill_blank_count,
                batch_size=args.batch_size,
                judge_batch_size=args.judge_batch_size,
                timeout=args.timeout,
                output_path=args.output,
            )
        )
    )


if __name__ == "__main__":
    main()
