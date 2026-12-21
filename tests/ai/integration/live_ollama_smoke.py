"""Opt-in live Ollama smoke tests with CLI case selection and factual assertions.

Examples:
    # Run all cases
    docker exec -e LLM_PROVIDER=ollama -e OLLAMA_HOST=http://ai-ollama:11434 \
        -e CHAT_MODEL=qwen2.5:1.5b -e EMBEDDING_MODEL=nomic-embed-text \
        ai-dev python -u -m tests.ai.integration.live_ollama_smoke

    # Run specific cases with custom timeout and debug logging
    docker exec -e LLM_PROVIDER=ollama -e OLLAMA_HOST=http://ai-ollama:11434 \
        -e CHAT_MODEL=qwen2.5:1.5b -e EMBEDDING_MODEL=nomic-embed-text \
        ai-dev python -u -m tests.ai.integration.live_ollama_smoke \
        --cases 8_tutor_grounded 11_assignment_generation --timeout 150 --debug
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.ai.assignments import (
    AssignmentLLMAdapter,
    GeneratedAssignment,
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
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.llm_adapter import QuizLLMAdapter
from app.ai.quiz.pipeline import generate_quiz
from app.ai.quiz.quality import (
    validate_language_script,
    validate_mcq_explanation_consistency,
)
from app.ai.quiz.schemas import FillBlankQuestion, MCQQuestion
from app.ai.retrieval import (
    HybridRetriever,
    HybridTutorRetrieverAdapter,
    LLMModuleEmbeddingAdapter,
    RetrievalSettings,
    TopicRetrieverAdapter,
)
from app.ai.tutor import (
    NOT_FOUND_MESSAGE,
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

ALL_CASES = [
    "1_ingestion",
    "2_retrieval",
    "3_chat_stream",
    "4_one_mcq",
    "5_three_mcqs",
    "6_three_fill_blanks",
    "7_mixed_quiz_split_batches",
    "8_tutor_grounded",
    "9_tutor_followup",
    "10_tutor_unsupported",
    "11_assignment_generation",
    "12_assignment_evaluation",
]

# Fact table for honest factual verification against SYNTHETIC_DOC.
_KEYWORD_FACTS: dict[str, str] = {
    "define a function": "def",
    "defines a function": "def",
    "send a value back": "return",
    "sends a value back": "return",
    "returns a value": "return",
    "define a new class": "class",
    "defines a new class": "class",
    "load an external module": "import",
    "loads an external module": "import",
    "imports": "import",
}


def _check_question_facts(q: MCQQuestion | FillBlankQuestion) -> list[str]:
    issues: list[str] = []
    text_l = q.text.casefold()
    if isinstance(q, MCQQuestion):
        selected = q.options[q.correct_index].strip().casefold()
        for cue, expected in _KEYWORD_FACTS.items():
            if cue in text_l and expected in [o.strip().casefold() for o in q.options]:
                if selected != expected:
                    issues.append(
                        f"Factual mismatch for '{cue}': selected={selected!r}, expected={expected!r}."
                    )
        issues.extend(validate_mcq_explanation_consistency(q))
    elif isinstance(q, FillBlankQuestion):
        blanks = re.findall(r"_{3,}", q.text)
        if len(blanks) != 1:
            issues.append(f"Expected 1 blank, found {len(blanks)}.")
        answers_l = [a.strip().casefold() for a in q.accepted_answers]
        for cue, expected in _KEYWORD_FACTS.items():
            if cue in text_l and expected not in answers_l:
                issues.append(
                    f"Factual mismatch for '{cue}': accepted={answers_l!r}, expected={expected!r}."
                )
    issues.extend(validate_language_script(" ".join([q.text, q.explanation]), language="en"))
    return issues


def _print_result(name: str, status: str, elapsed: float, detail: str = "") -> None:
    print(f"\n[{status}] {name} ({elapsed:.1f}s)", flush=True)
    if detail:
        print(detail, flush=True)


async def _run_timed(label: str, coro, timeout: int):
    print(f"\n>>> Starting: {label} (timeout={timeout}s)", flush=True)
    start = time.perf_counter()
    try:
        value = await asyncio.wait_for(coro, timeout=timeout)
        return value, time.perf_counter() - start, None
    except Exception as exc:
        return None, time.perf_counter() - start, exc


async def main() -> int:
    parser = argparse.ArgumentParser(description="Live Ollama smoke tests")
    parser.add_argument(
        "--cases",
        nargs="+",
        choices=ALL_CASES,
        default=ALL_CASES,
        help="Subset of cases to run",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=int(os.getenv("LIVE_CASE_TIMEOUT_SECONDS", "120")),
        help="Per-case timeout in seconds",
    )
    parser.add_argument("--debug", action="store_true", help="Enable AI debug logging")
    parser.add_argument(
        "--skip-semantic-judge",
        action="store_true",
        help="Disable default LLMModuleQuizJudge (debug only)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # Keep noisy HTTP debug frames quiet even with --debug.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    selected = set(args.cases)
    org_id = uuid4()
    course_id = uuid4()
    topic_id = uuid4()
    trainer_id = uuid4()
    doc_id = str(uuid4())
    results: dict[str, str] = {}

    print(
        f"Live Ollama smoke tests "
        f"(provider={os.getenv('LLM_PROVIDER')}, host={os.getenv('OLLAMA_HOST')}, "
        f"chat={os.getenv('CHAT_MODEL')}, embed={os.getenv('EMBEDDING_MODEL')}, "
        f"num_predict={os.getenv('OLLAMA_NUM_PREDICT', 'default(1024)')}, "
        f"timeout={args.timeout}s, cases={args.cases})",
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

        # Always ingest so downstream cases have real embeddings.
        ing, elapsed, err = await _run_timed(
            "1. Ingestion with real embeddings",
            ingest_document(
                doc_id,
                doc_repo=doc_repo,
                chunk_repo=chunk_repo,
                chunk_tokens=150,
                chunk_overlap=20,
            ),
            args.timeout,
        )
        if err or ing is None or ing.status != DocumentStatus.READY:
            msg = str(err) if err else getattr(ing, "error_message", "unknown")
            results["1_ingestion"] = f"FAIL: {msg}"
            _print_result("1. Ingestion with real embeddings", "FAIL", elapsed, msg)
            return 1
        dim = len(chunk_repo.chunks_by_document[doc_id][0].embedding)
        if "1_ingestion" in selected:
            results["1_ingestion"] = f"PASS (dim={dim}, chunks={ing.chunk_count})"
            _print_result(
                "1. Ingestion with real embeddings",
                "PASS",
                elapsed,
                f"status={ing.status.value}, chunks={ing.chunk_count}, embedding_dim={dim}",
            )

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

        if "2_retrieval" in selected:
            hits, elapsed, err = await _run_timed(
                "2. Retrieval using real embeddings",
                hybrid.retrieve(
                    org_id=org_id,
                    course_id=course_id,
                    query="Which keyword defines a function in Python?",
                    mode="hybrid",
                    top_k=3,
                ),
                args.timeout,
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

        if "3_chat_stream" in selected:
            async def _stream_once() -> str:
                parts: list[str] = []
                async for chunk in chat_stream(
                    [LLMChatMessage(role="user", content="Reply with exactly: pong")],
                    caller="live_smoke_stream",
                    org_id=str(org_id),
                ):
                    parts.append(chunk)
                return "".join(parts)

            stream_text, elapsed, err = await _run_timed(
                "3. Shared LLM chat_stream", _stream_once(), args.timeout
            )
            if err or "pong" not in (stream_text or "").casefold():
                results["3_chat_stream"] = f"FAIL: {err or repr(stream_text)}"
                _print_result("3. Shared LLM chat_stream", "FAIL", elapsed, str(err or repr(stream_text)))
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
            if key not in selected:
                return
            repo = FakeQuizRepository()
            qid, elapsed, err = await _run_timed(
                label,
                generate_quiz(
                    org_id=org_id,
                    course_id=course_id,
                    created_by=trainer_id,
                    topic_ids=[topic_id],
                    mcq_count=mcq,
                    fill_blank_count=fb,
                    difficulty="easy",
                    language="en",
                    retriever=quiz_retriever,
                    llm=quiz_llm,
                    repository=repo,
                    split_mixed_batches=split_mixed,
                    enable_semantic_validation=not args.skip_semantic_judge,
                ),
                args.timeout,
            )
            if err or qid is None:
                results[key] = f"FAIL: {type(err).__name__}: {err}"
                _print_result(label, "FAIL", elapsed, f"{type(err).__name__}: {err}")
                return
            quiz = repo.quizzes[qid]["quiz"]
            fact_issues: list[str] = []
            for idx, q in enumerate(quiz.questions):
                for issue in _check_question_facts(q):
                    fact_issues.append(f"Q{idx + 1}: {issue}")
            if fact_issues:
                results[key] = f"FAIL (factual): {'; '.join(fact_issues)}"
                _print_result(
                    label,
                    "FAIL",
                    elapsed,
                    "Factual issues:\n- "
                    + "\n- ".join(fact_issues)
                    + "\n"
                    + quiz.model_dump_json(indent=2),
                )
            else:
                results[key] = f"PASS (count={len(quiz.questions)})"
                _print_result(label, "PASS", elapsed, quiz.model_dump_json(indent=2))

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

        tutor_llm = make_llm(str(org_id), caller="live_smoke_tutor")
        grounding = make_grounding_checker(str(org_id), caller="live_smoke_grounding")

        if "8_tutor_grounded" in selected:
            r8, elapsed, err = await _run_timed(
                "8. Grounded tutor question (lists vs tuples)",
                run_tutor(
                    org_id=str(org_id),
                    course_id=str(course_id),
                    question="What is the difference between Python lists and tuples?",
                    retriever=tutor_retriever,
                    llm=tutor_llm,
                    grounding_checker=grounding,
                ),
                args.timeout,
            )
            if err or r8 is None:
                results["8_tutor_grounded"] = f"FAIL: {type(err).__name__}: {err}"
                _print_result("8. Grounded tutor question", "FAIL", elapsed, str(err))
            else:
                ans_l = r8.answer.casefold()
                factually_ok = (
                    not r8.refused
                    and r8.answer.strip() != NOT_FOUND_MESSAGE
                    and len(r8.citations) >= 1
                    and "mutable" in ans_l
                    and "immutable" in ans_l
                    and [e.type for e in r8.events] == ["token", "citations", "done"]
                )
                status = "PASS" if factually_ok else "FAIL"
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
                            "blocked_reason": r8.blocked_reason,
                            "event_types": [e.type for e in r8.events],
                        },
                        indent=2,
                    ),
                )

        if "9_tutor_followup" in selected:
            history = [
                ChatMessage(role="user", content="What keyword defines a function in Python?"),
                ChatMessage(role="assistant", content="The def keyword defines a function [1]."),
            ]
            r9, elapsed, err = await _run_timed(
                "9. Tutor follow-up question",
                run_tutor(
                    org_id=str(org_id),
                    course_id=str(course_id),
                    question="And which keyword sends a value back from it?",
                    history=history,
                    retriever=tutor_retriever,
                    llm=tutor_llm,
                    grounding_checker=grounding,
                ),
                args.timeout,
            )
            if err or r9 is None:
                results["9_tutor_followup"] = f"FAIL: {type(err).__name__}: {err}"
                _print_result("9. Tutor follow-up question", "FAIL", elapsed, str(err))
            else:
                factually_ok = (
                    not r9.refused
                    and "return" in r9.answer.casefold()
                    and len(r9.citations) >= 1
                )
                status = "PASS" if factually_ok else "FAIL"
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

        if "10_tutor_unsupported" in selected:
            r10, elapsed, err = await _run_timed(
                "10. Reject unsupported question",
                run_tutor(
                    org_id=str(org_id),
                    course_id=str(course_id),
                    question="Who won the 2022 FIFA World Cup?",
                    retriever=tutor_retriever,
                    llm=tutor_llm,
                    grounding_checker=grounding,
                ),
                args.timeout,
            )
            if err or r10 is None:
                results["10_tutor_unsupported"] = f"FAIL: {type(err).__name__}: {err}"
                _print_result("10. Reject unsupported question", "FAIL", elapsed, str(err))
            else:
                ok = (
                    r10.answer.strip() == NOT_FOUND_MESSAGE
                    and r10.citations == []
                )
                status = "PASS" if ok else "FAIL"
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

        assign_llm = AssignmentLLMAdapter(org_id)
        rubric = [
            RubricCriterion(
                name="Accuracy",
                description="Correctly explains Python functions and sequences.",
                max_points=10,
            ),
        ]
        generated_assignment: GeneratedAssignment | None = None

        if "11_assignment_generation" in selected:
            assign_res, elapsed, err = await _run_timed(
                "11. Assignment generation",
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
                ),
                args.timeout,
            )
            if err or assign_res is None:
                results["11_assignment_generation"] = f"FAIL: {type(err).__name__}: {err}"
                _print_result("11. Assignment generation", "FAIL", elapsed, f"{type(err).__name__}: {err}")
            else:
                generated_assignment, _ = assign_res
                results["11_assignment_generation"] = "PASS"
                _print_result(
                    "11. Assignment generation",
                    "PASS",
                    elapsed,
                    generated_assignment.model_dump_json(indent=2),
                )

        if "12_assignment_evaluation" in selected:
            # Allow running case 12 independently even if case 11 was skipped/failed.
            target_assignment = generated_assignment
            if target_assignment is None:
                chunks = await quiz_retriever.get_topic_chunks(org_id, course_id, [topic_id])
                target_assignment = GeneratedAssignment.model_validate(
                    {
                        "title": "Python Basics Practice",
                        "instructions": "Explain def, lists, and tuples briefly.",
                        "difficulty": "easy",
                        "learning_objectives": ["Explain Python functions and sequences."],
                        "tasks": [
                            {
                                "title": "Functions and Sequences",
                                "prompt": "Explain what def does and compare lists and tuples.",
                                "expected_solution_points": [
                                    "def defines a function",
                                    "lists are mutable",
                                    "tuples are immutable",
                                ],
                                "topic_id": str(topic_id),
                                "source_chunk_ids": [str(chunks[0].chunk_id)],
                            }
                        ],
                        "rubric": [r.model_dump() for r in rubric],
                    }
                )
            eval_res, elapsed2, err2 = await _run_timed(
                "12. Assignment evaluation (independent fixture if #11 unavailable)",
                evaluate_assignment_submission(
                    org_id=org_id,
                    course_id=course_id,
                    assignment_id=uuid4(),
                    submission_id=uuid4(),
                    assignment=target_assignment,
                    submission_text=(
                        "In Python, the def keyword defines a function. "
                        "Lists are mutable sequences in square brackets, "
                        "and tuples are immutable sequences in parentheses."
                    ),
                    llm=assign_llm,
                ),
                args.timeout,
            )
            if err2 or eval_res is None:
                results["12_assignment_evaluation"] = f"FAIL: {type(err2).__name__}: {err2}"
                _print_result("12. Assignment evaluation", "FAIL", elapsed2, f"{type(err2).__name__}: {err2}")
            else:
                evaluation, _ = eval_res
                ok = 0 < evaluation.total_points <= evaluation.max_points == 10
                status = "PASS" if ok else "FAIL"
                results["12_assignment_evaluation"] = status
                _print_result(
                    "12. Assignment evaluation",
                    status,
                    elapsed2,
                    evaluation.model_dump_json(indent=2),
                )

    print("\n=== SUMMARY ===", flush=True)
    failed = 0
    for k, v in results.items():
        print(f"  {k}: {v}", flush=True)
        if v.startswith("FAIL"):
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
