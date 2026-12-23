"""Regression tests for Gemma3:4b live-integration quality improvements (Tasks 1-6)."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.assignments.schemas import AssignmentTask, GeneratedAssignment, RubricCriterion
from app.ai.assignments.validation import validate_assignment, validate_objective_coverage
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import (
    IndexedQuestionSemanticVerdict,
    LLMModuleQuizJudge,
    QuizBatchSemanticVerdict,
    QuestionSemanticVerdict,
    build_question_concept_text,
    detect_conceptual_duplicates,
    validate_fill_blank_substitution,
    validate_question_quality,
)
from app.ai.quiz.schemas import FillBlankQuestion, MCQQuestion
from app.ai.tutor import ChatMessage, ContextChunk, GroundingVerdict, run_tutor


def _make_source(content: str = "Python lists are mutable sequences enclosed in square brackets.") -> SourceChunk:
    return SourceChunk(
        chunk_id=uuid4(),
        topic_id=uuid4(),
        document_name="python_basics.txt",
        page_number=1,
        content=content,
    )


# ── Task 1: Tutor follow-up grounding ──

@pytest.mark.asyncio
async def test_tutor_followup_passes_resolved_intent_to_grounding_checker() -> None:
    course_id = str(uuid4())
    seen_judge_questions: list[str] = []

    async def retriever(query, cid):
        return [
            ContextChunk(
                chunk_id="c1",
                document_name="python_basics.txt",
                page_number=1,
                content="The def keyword defines a function. The return keyword sends a value back from a function.",
            )
        ]

    async def llm(messages):
        if "Rewrite" in messages[0]["content"]:
            return "return keyword sends a value back from a Python function"
        return "It uses the return keyword to pass a value back to the caller [1]."

    async def judge(question, answer, chunks):
        seen_judge_questions.append(question)
        return GroundingVerdict(supported=True, reason="Faithful paraphrase.")

    res = await run_tutor(
        course_id=course_id,
        question="And which keyword sends a value back from it?",
        history=[
            ChatMessage(role="user", content="What keyword defines a function?"),
            ChatMessage(role="assistant", content="The def keyword defines a function [1]."),
        ],
        retriever=retriever,
        llm=llm,
        grounding_checker=judge,
    )
    assert res.refused is False
    assert res.grounding_ok is True
    assert len(seen_judge_questions) == 1
    assert "Standalone query:" in seen_judge_questions[0]
    assert "return keyword" in seen_judge_questions[0]


# ── Task 2: Fill-in-the-blank answer consistency ──

def test_fill_blank_rejects_symbol_before_brackets_and_redundant_words() -> None:
    tid, cid = uuid4(), uuid4()
    bad_symbol = FillBlankQuestion(
        type="fill_blank",
        text="Python lists are mutable sequences enclosed in _____ brackets.",
        accepted_answers=["[]"],
        explanation="Lists are enclosed in square brackets.",
        topic_id=tid,
        source_chunk_ids=[cid],
    )
    errs = validate_fill_blank_substitution(bad_symbol)
    assert errs and "square" in errs[0]
    assert validate_question_quality(bad_symbol)

    good = FillBlankQuestion(
        type="fill_blank",
        text="Python lists are mutable sequences enclosed in _____ brackets.",
        accepted_answers=["square"],
        explanation="Lists are enclosed in square brackets.",
        topic_id=tid,
        source_chunk_ids=[cid],
    )
    assert validate_question_quality(good) == []

    good_variants = FillBlankQuestion(
        type="fill_blank",
        text="Water freezes at _____ degrees Celsius.",
        accepted_answers=["0", "zero"],
        explanation="Water freezes at 0 degrees Celsius.",
        topic_id=tid,
        source_chunk_ids=[cid],
    )
    assert validate_question_quality(good_variants) == []

    redundant = FillBlankQuestion(
        type="fill_blank",
        text="The _____ keyword defines a function.",
        accepted_answers=["def keyword"],
        explanation="The def keyword defines a function.",
        topic_id=tid,
        source_chunk_ids=[cid],
    )
    assert any("repeats" in e for e in validate_fill_blank_substitution(redundant))


# ── Task 3: Conceptual duplicate detection ──

def test_conceptual_duplicate_detection_catches_mcq_vs_fill_blank() -> None:
    tid, cid = uuid4(), uuid4()
    mcq = MCQQuestion(
        type="mcq",
        text="What keyword is used to define a function in Python?",
        options=["def", "for", "if", "try"],
        correct_index=0,
        explanation="def defines a function.",
        topic_id=tid,
        source_chunk_ids=[cid],
    )
    fb_dup = FillBlankQuestion(
        type="fill_blank",
        text="A _____ defines a function in Python.",
        accepted_answers=["def"],
        explanation="def defines a function.",
        topic_id=tid,
        source_chunk_ids=[cid],
    )
    fb_distinct = FillBlankQuestion(
        type="fill_blank",
        text="Python tuples are _____ sequences enclosed in parentheses.",
        accepted_answers=["immutable"],
        explanation="Tuples cannot be modified.",
        topic_id=tid,
        source_chunk_ids=[cid],
    )

    # Deliberately orthogonal text embeddings so deterministic same-answer overlap proves itself.
    dups = detect_conceptual_duplicates(
        questions=[mcq, fb_dup, fb_distinct],
        text_embeddings=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        existing_embeddings=[],
    )
    assert 1 in dups, "MCQ and fill-blank testing 'def' must be flagged as conceptual duplicates"
    assert 2 not in dups, "Distinct question on tuples must not be rejected"
    assert "def" in build_question_concept_text(fb_dup)


# ── Task 4: Assignment objective-task alignment ──

def test_assignment_objective_coverage_flags_missing_concepts() -> None:
    src = _make_source("The def keyword defines a function. Lists and tuples are sequences.")
    rubric = [RubricCriterion(name="Accuracy", description="Correct answer.", max_points=10)]
    incomplete = GeneratedAssignment(
        title="Python Functions and Sequences",
        instructions="Answer the task below.",
        difficulty="easy",
        learning_objectives=["Understand Python functions and sequences."],
        tasks=[
            AssignmentTask(
                title="Function Definitions",
                prompt="Explain how def and return work.",
                expected_solution_points=["def defines functions", "return sends a value back"],
                topic_id=src.topic_id,
                source_chunk_ids=[src.chunk_id],
            )
        ],
        rubric=rubric,
    )
    cov_errors = validate_objective_coverage(incomplete)
    assert cov_errors and "sequences" in cov_errors[0]
    assert validate_assignment(
        incomplete,
        chunks=[src],
        expected_task_count=1,
        expected_difficulty="easy",
        supplied_rubric=rubric,
    )

    aligned = incomplete.model_copy(
        update={
            "tasks": [
                AssignmentTask(
                    title="Functions and Sequences",
                    prompt="Explain how def/return work and compare list and tuple sequences.",
                    expected_solution_points=[
                        "def defines functions and return sends a value back",
                        "lists are mutable sequences and tuples are immutable sequences",
                    ],
                    topic_id=src.topic_id,
                    source_chunk_ids=[src.chunk_id],
                )
            ]
        }
    )
    assert validate_objective_coverage(aligned) == []


# ── Task 5: Batched semantic judging with fallback ──

@pytest.mark.asyncio
async def test_judge_batch_reduces_calls_and_falls_back_for_missing_index(monkeypatch) -> None:
    src = _make_source()
    q0 = MCQQuestion(
        type="mcq",
        text="Which keyword defines a function?",
        options=["def", "for", "if", "try"],
        correct_index=0,
        explanation="def defines functions.",
        topic_id=src.topic_id,
        source_chunk_ids=[src.chunk_id],
    )
    q1 = FillBlankQuestion(
        type="fill_blank",
        text="Python lists are enclosed in _____ brackets.",
        accepted_answers=["square"],
        explanation="Lists use square brackets.",
        topic_id=src.topic_id,
        source_chunk_ids=[src.chunk_id],
    )

    calls: list[str] = []

    async def fake_chat(messages, *, response_model=None, **kwargs):
        calls.append(response_model.__name__)
        if response_model is QuizBatchSemanticVerdict:
            # Return verdict ONLY for local index 1 (orig 0) -> local index 2 (orig 1) falls back.
            return SimpleNamespace(
                parsed=QuizBatchSemanticVerdict(
                    verdicts=[
                        IndexedQuestionSemanticVerdict(
                            index=1,
                            supported_by_source=True,
                            answer_is_correct=True,
                            reason="Verified in batch.",
                        )
                    ]
                ),
                text="",
            )
        return SimpleNamespace(
            parsed=QuestionSemanticVerdict(
                supported_by_source=True,
                answer_is_correct=True,
                reason="Verified via fallback.",
            ),
            text="",
        )

    monkeypatch.setattr("app.ai.llm.chat", fake_chat)
    judge = LLMModuleQuizJudge(uuid4())
    verdicts = await judge.judge_batch([(0, q0, [src]), (1, q1, [src])])
    assert set(verdicts.keys()) == {0, 1}
    assert verdicts[0].reason == "Verified in batch."
    assert verdicts[1].reason == "Verified via fallback."
    assert calls == ["QuizBatchSemanticVerdict", "QuestionSemanticVerdict"]


# ── Task 1 (follow-up): Evidence-based citation repair across source positions ──

@pytest.mark.asyncio
@pytest.mark.parametrize("target_pos", [0, 1, 2])
async def test_citation_repair_selects_and_reverifies_matching_source(target_pos: int) -> None:
    course_id = str(uuid4())
    chunks = [
        ContextChunk(chunk_id="c-a", document_name="a.txt", page_number=1, content="Lists are mutable sequences in square brackets."),
        ContextChunk(chunk_id="c-b", document_name="b.txt", page_number=2, content="Tuples are immutable sequences in parentheses."),
        ContextChunk(chunk_id="c-c", document_name="c.txt", page_number=3, content="The return keyword sends a value back from a function."),
    ]
    # Rotate chunks so the matching evidence sits at target_pos (0, 1, or 2)
    evidence = chunks.pop(2)
    chunks.insert(target_pos, evidence)
    wrong_ref = 1 if target_pos != 0 else 2

    async def retriever(query, cid):
        return chunks

    async def llm(messages):
        return f"The return keyword sends a value back from a function [{wrong_ref}]."

    judge_calls: list[list[str]] = []

    async def judge(question, answer, cited):
        judge_calls.append([c.chunk_id for c in cited])
        supported = any(c.chunk_id == "c-c" for c in cited)
        return GroundingVerdict(supported=supported, reason="" if supported else "Wrong chunk.")

    res = await run_tutor(
        course_id=course_id,
        question="Which keyword sends a value back?",
        retriever=retriever,
        llm=llm,
        grounding_checker=judge,
    )
    assert res.refused is False
    assert res.grounding_ok is True
    assert [c.chunk_id for c in res.citations] == ["c-c"]
    assert f"[{target_pos + 1}]" in res.answer
    assert "citation_repaired" in res.guardrail_flags
    # First judge call rejected wrong chunk; second independently verified c-c!
    assert len(judge_calls) == 2
    assert judge_calls[1] == ["c-c"]


@pytest.mark.asyncio
async def test_citation_repair_still_refuses_unsupported_claim() -> None:
    course_id = str(uuid4())
    chunks = [
        ContextChunk(chunk_id="c-1", document_name="a.txt", content="Lists use square brackets."),
        ContextChunk(chunk_id="c-2", document_name="b.txt", content="Tuples use parentheses."),
    ]

    async def retriever(query, cid):
        return chunks

    async def llm(messages):
        return "Quantum computers solve NP-hard problems in linear time [1]."

    async def judge(question, answer, cited):
        return GroundingVerdict(supported=False, reason="Unsupported claim.")

    res = await run_tutor(
        course_id=course_id,
        question="How fast are quantum computers?",
        retriever=retriever,
        llm=llm,
        grounding_checker=judge,
    )
    assert res.refused is True
    assert res.citations == []
    assert "citation_repaired" not in res.guardrail_flags
