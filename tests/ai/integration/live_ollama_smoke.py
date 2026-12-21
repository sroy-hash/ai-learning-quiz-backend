"""Opt-in live Ollama smoke tests for all integrated AI workflows.

Run explicitly inside Docker (never executed automatically by pytest):

    docker exec -e LLM_PROVIDER=ollama \
                -e OLLAMA_HOST=http://ai-ollama:11434 \
                -e CHAT_MODEL=qwen2.5:1.5b \
                -e EMBEDDING_MODEL=nomic-embed-text \
                ai-dev python -u -m tests.ai.integration.live_ollama_smoke
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.ai.assignments import (
    AssignmentLLMAdapter,
    RubricCriterion,
    evaluate_assignment_submission,
    generate_assignment,
)
from app.ai.ingestion.pipeline import ingest_document
from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeChunkRepository,
    FakeDocumentRepository,
)
from app.ai.ingestion.types import DocumentStatus
from app.ai.llm import ChatMessage as LLMChatMessage
from app.ai.llm import chat_stream, embed
from app.ai.quiz.llm_adapter import QuizLLMAdapter
from app.ai.quiz.pipeline import generate_quiz
from app.ai.retrieval import (
    HybridRetriever,
    HybridTutorRetrieverAdapter,
    LLMModuleEmbeddingAdapter,
    RetrievalSettings,
    TopicRetrieverAdapter,
)
from app.ai.tutor import (
    ChatMessage,
    make_grounding_checker,
    make_llm,
    run_tutor,
)
from tests.ai.integration.repositories import (
    InMemoryChunkRepository,
    InMemoryTopicChunkRepository,
)
from tests.ai.quiz.fakes import FakeQuizRepository

CASE_TIMEOUT_SECONDS = int(os.getenv("LIVE_CASE_TIMEOUT_SECONDS", "120"))

SYNTHETIC_DOC = """Python Basics Study Notes

Python is a high-level programming language created by Guido van Rossum.
The def keyword defines a function in Python.
The return keyword sends a value back from a function to the caller.
The class keyword defines a new class.
The import keyword loads an external module into the current file.
Python lists are mutable sequences enclosed in square brackets.
Python tuples are immutable sequences enclosed in parentheses.
Python dictionaries store key-value pairs enclosed in curly braces.
A for loop iterates over each item in a sequence such as a list or tuple.
The try and except keywords handle runtime exceptions safely.
"""


def _print_result(name: str, status: str, elapsed: float, detail: str = "") -> None:
    print(f"\n[{status}] {name} ({elapsed:.1f}s)", flush=True)
    if detail:
        print(detail, flush=True)


async def _run_timed(coro):
    start = time.perf_counter()
    try:
        value = await asyncio.wait_for(coro, timeout=CASE_TIMEOUT_SECONDS)
        return value, time.perf_counter() - start, None
    except Exception as exc:
        return None, time.perf_counter() - start, exc


async def main() -> None:
    org_id = uuid4()
    course_id = uuid4()
    topic_id = uuid4()
    trainer_id = uuid4()
    doc_id = str(uuid4())
    results: dict[str, str] = {}

    print(
        f"Starting live Ollama smoke tests "
        f"(provider={os.getenv('LLM_PROVIDER')}, host={os.getenv('OLLAMA_HOST')}, "
        f"chat={os.getenv('CHAT_MODEL')}, embed={os.getenv('EMBEDDING_MODEL')}, "
        f"case_timeout={CASE_TIMEOUT_SECONDS}s)",
        flush=True,
    )

    with TemporaryDirectory() as tmpdir:
        doc_path = Path(tmpdir) / "python_basics.txt"
        doc_path.write_text(SYNTHETIC_DOC, encoding="utf-8")

        doc_repo = FakeDocumentRepository()
        chunk_repo = FakeChunkRepository()
        doc_repo.add(
            DocumentForIngestion(
                document_id=doc_id,
                org_id=str(org_id),
                course_id=str(course_id),
                file_path=str(doc_path),
            )
        )

        # 1. Ingestion with real embeddings
        ing, elapsed, err = await _run_timed(
            ingest_document(
                doc_id,
                doc_repo=doc_repo,
                chunk_repo=chunk_repo,
                chunk_tokens=150,
                chunk_overlap=20,
            )
        )
        if err or ing is None or ing.status != DocumentStatus.READY:
            msg = str(err) if err else getattr(ing, "error_message", "unknown")
            results["1_ingestion"] = f"FAIL: {msg}"
            _print_result("1. Ingestion with real embeddings", "FAIL", elapsed, msg)
            return
        dim = len(chunk_repo.chunks_by_document[doc_id][0].embedding)
        results["1_ingestion"] = f"PASS (dim={dim}, chunks={ing.chunk_count})"
        _print_result(
            "1. Ingestion with real embeddings",
            "PASS",
            elapsed,
            f"status={ing.status.value}, chunks={ing.chunk_count}, embedding_dim={dim}",
        )

        # Setup shared retrieval consumers
        retrieval_repo = InMemoryChunkRepository(doc_repo, chunk_repo)
        hybrid = HybridRetriever(
            retrieval_repo,
            LLMModuleEmbeddingAdapter(embed, caller="live_smoke_retrieval"),
            settings=RetrievalSettings(
                min_rrf_score=0.0,
                min_dense_score=0.2,
                min_keyword_score=0.01,
            ),
        )
        tutor_retriever = HybridTutorRetrieverAdapter(hybrid, mode="hybrid", top_k=3)
        topic_repo = InMemoryTopicChunkRepository(
            doc_repo, chunk_repo, {doc_id: topic_id}
        )
        quiz_retriever = TopicRetrieverAdapter(topic_repo)

        # 2. Retrieval using real embeddings
        hits, elapsed, err = await _run_timed(
            hybrid.retrieve(
                org_id=org_id,
                course_id=course_id,
                query="Which keyword defines a function in Python?",
                mode="hybrid",
                top_k=3,
            )
        )
        if err or not hits:
            results["2_retrieval"] = f"FAIL: {err or 'no hits'}"
            _print_result("2. Retrieval using real embeddings", "FAIL", elapsed, str(err or "no hits"))
        else:
            results["2_retrieval"] = f"PASS (hits={len(hits)})"
            _print_result(
                "2. Retrieval using real embeddings",
                "PASS",
                elapsed,
                f"hits={len(hits)}, top_score={hits[0].score}, doc={hits[0].document}",
            )

        # 3. True provider token streaming check
        async def _stream_once() -> str:
            parts: list[str] = []
            async for chunk in chat_stream(
                [LLMChatMessage(role="user", content="Reply with exactly: pong")],
                caller="live_smoke_stream",
                org_id=str(org_id),
            ):
                parts.append(chunk)
            return "".join(parts)

        stream_text, elapsed, err = await _run_timed(_stream_once())
        if err or not stream_text:
            results["3_chat_stream"] = f"FAIL: {err or 'empty'}"
            _print_result("3. Shared LLM chat_stream", "FAIL", elapsed, str(err or "empty"))
        else:
            results["3_chat_stream"] = "PASS"
            _print_result("3. Shared LLM chat_stream", "PASS", elapsed, repr(stream_text))

        quiz_llm = QuizLLMAdapter(org_id)

        async def _run_quiz_case(
            key: str,
            label: str,
            mcq: int,
            fb: int,
            *,
            split_mixed: bool = False,
        ) -> None:
            repo = FakeQuizRepository()
            qid, elapsed, err = await _run_timed(
                generate_quiz(
                    org_id=org_id,
                    course_id=course_id,
                    created_by=trainer_id,
                    topic_ids=[topic_id],
                    mcq_count=mcq,
                    fill_blank_count=fb,
                    difficulty="easy",
                    retriever=quiz_retriever,
                    llm=quiz_llm,
                    repository=repo,
                    split_mixed_batches=split_mixed,
                )
            )
            if err or qid is None:
                results[key] = f"FAIL: {type(err).__name__}: {err}"
                _print_result(label, "FAIL", elapsed, f"{type(err).__name__}: {err}")
                return
            quiz = repo.quizzes[qid]["quiz"]
            results[key] = f"PASS (count={len(quiz.questions)})"
            _print_result(label, "PASS", elapsed, quiz.model_dump_json(indent=2))

        # 4-7. Quiz cases
        await _run_quiz_case("4_one_mcq", "4. Generate 1 MCQ", 1, 0)
        await _run_quiz_case("5_three_mcqs", "5. Generate 3 MCQs", 3, 0)
        await _run_quiz_case(
            "6_three_fill_blanks", "6. Generate 3 fill-in-the-blank questions", 0, 3
        )
        await _run_quiz_case(
            "7_mixed_quiz_split_batches",
            "7. Generate mixed quiz (2 MCQ + 1 fill_blank, split_mixed_batches=True)",
            2,
            1,
            split_mixed=True,
        )

        # 8-10. Tutor cases
        tutor_llm = make_llm(str(org_id), caller="live_smoke_tutor")
        grounding = make_grounding_checker(str(org_id), caller="live_smoke_grounding")

        r8, elapsed, err = await _run_timed(
            run_tutor(
                org_id=str(org_id),
                course_id=str(course_id),
                question="What is the difference between Python lists and tuples?",
                retriever=tutor_retriever,
                llm=tutor_llm,
                grounding_checker=grounding,
            )
        )
        if err or r8 is None:
            results["8_tutor_grounded"] = f"FAIL: {type(err).__name__}: {err}"
            _print_result("8. Grounded tutor question", "FAIL", elapsed, str(err))
        else:
            status = "PASS" if (not r8.refused and r8.citations) else "WARN"
            results["8_tutor_grounded"] = status
            _print_result(
                "8. Grounded tutor question",
                status,
                elapsed,
                json.dumps(
                    {
                        "answer": r8.answer,
                        "citations": [c.model_dump() for c in r8.citations],
                        "grounding_ok": r8.grounding_ok,
                        "regeneration_attempts": r8.regeneration_attempts,
                        "refused": r8.refused,
                        "event_types": [e.type for e in r8.events],
                    },
                    indent=2,
                ),
            )

        history = [
            ChatMessage(role="user", content="What keyword defines a function in Python?"),
            ChatMessage(role="assistant", content="The def keyword defines a function [1]."),
        ]
        r9, elapsed, err = await _run_timed(
            run_tutor(
                org_id=str(org_id),
                course_id=str(course_id),
                question="And which keyword sends a value back from it?",
                history=history,
                retriever=tutor_retriever,
                llm=tutor_llm,
                grounding_checker=grounding,
            )
        )
        if err or r9 is None:
            results["9_tutor_followup"] = f"FAIL: {type(err).__name__}: {err}"
            _print_result("9. Tutor follow-up question", "FAIL", elapsed, str(err))
        else:
            status = "PASS" if not r9.refused else "WARN"
            results["9_tutor_followup"] = status
            _print_result(
                "9. Tutor follow-up question",
                status,
                elapsed,
                json.dumps(
                    {
                        "rewritten_query": r9.rewritten_query,
                        "answer": r9.answer,
                        "citations": [c.model_dump() for c in r9.citations],
                        "grounding_ok": r9.grounding_ok,
                        "regeneration_attempts": r9.regeneration_attempts,
                        "refused": r9.refused,
                    },
                    indent=2,
                ),
            )

        r10, elapsed, err = await _run_timed(
            run_tutor(
                org_id=str(org_id),
                course_id=str(course_id),
                question="Who won the 2022 FIFA World Cup?",
                retriever=tutor_retriever,
                llm=tutor_llm,
                grounding_checker=grounding,
            )
        )
        if err or r10 is None:
            results["10_tutor_unsupported"] = f"FAIL: {type(err).__name__}: {err}"
            _print_result("10. Reject unsupported question", "FAIL", elapsed, str(err))
        else:
            status = "PASS" if r10.refused or "could not find" in r10.answer.lower() else "WARN"
            results["10_tutor_unsupported"] = status
            _print_result(
                "10. Reject unsupported question",
                status,
                elapsed,
                json.dumps(
                    {
                        "answer": r10.answer,
                        "citations": [c.model_dump() for c in r10.citations],
                        "refused": r10.refused,
                        "blocked_reason": r10.blocked_reason,
                        "regeneration_attempts": r10.regeneration_attempts,
                    },
                    indent=2,
                ),
            )

        # 11. Assignment generation + rubric evaluation
        assign_llm = AssignmentLLMAdapter(org_id)
        rubric = [
            RubricCriterion(name="Accuracy", description="Correct Python concepts.", max_points=10),
        ]
        assign_res, elapsed, err = await _run_timed(
            generate_assignment(
                org_id=org_id,
                course_id=course_id,
                created_by=trainer_id,
                topic_ids=[topic_id],
                task_count=1,
                difficulty="easy",
                learning_objectives=["Explain Python functions and sequences."],
                retriever=quiz_retriever,
                llm=assign_llm,
                rubric=rubric,
            )
        )
        if err or assign_res is None:
            results["11_assignment_generation"] = f"FAIL: {type(err).__name__}: {err}"
            _print_result("11. Assignment generation", "FAIL", elapsed, f"{type(err).__name__}: {err}")
        else:
            assignment, _ = assign_res
            results["11_assignment_generation"] = "PASS"
            _print_result("11. Assignment generation", "PASS", elapsed, assignment.model_dump_json(indent=2))

            eval_res, elapsed2, err2 = await _run_timed(
                evaluate_assignment_submission(
                    org_id=org_id,
                    course_id=course_id,
                    assignment_id=uuid4(),
                    submission_id=uuid4(),
                    assignment=assignment,
                    submission_text="In Python, def defines a function, lists are mutable, and tuples are immutable.",
                    llm=assign_llm,
                )
            )
            if err2 or eval_res is None:
                results["12_assignment_evaluation"] = f"FAIL: {type(err2).__name__}: {err2}"
                _print_result("12. Assignment evaluation", "FAIL", elapsed2, f"{type(err2).__name__}: {err2}")
            else:
                evaluation, _ = eval_res
                results["12_assignment_evaluation"] = "PASS"
                _print_result("12. Assignment evaluation", "PASS", elapsed2, evaluation.model_dump_json(indent=2))

    print("\n=== SUMMARY ===", flush=True)
    for k, v in results.items():
        print(f"  {k}: {v}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
