"""Regression tests covering every finding from the independent AI code review."""
from __future__ import annotations

import logging
from uuid import uuid4

import pytest

from app.ai.assignments import (
    AssignmentTask,
    GeneratedAssignment,
    RubricCriterion,
    validate_assignment,
)
from app.ai.evaluation import EvalCaseInput, run_ragas_evaluation
from app.ai.llm.schemas import StructuredOutputError
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.nodes import generate_node, validate_node
from app.ai.quiz.pipeline import regenerate_question
from app.ai.quiz.quality import QuestionSemanticVerdict
from app.ai.quiz.schemas import GeneratedQuiz, MCQQuestion
from app.ai.tutor import (
    NOT_FOUND_MESSAGE,
    ChatMessage,
    ContextChunk,
    GroundingVerdict,
    TutorResult,
    run_tutor,
)


# --- Finding 1: Mandatory tutor grounding ------------------------------------

@pytest.mark.asyncio
async def test_tutor_fails_safely_when_grounding_checker_missing():
    org_id, course_id = str(uuid4()), str(uuid4())

    async def retriever(q, o, c):
        return [ContextChunk(chunk_id="c1", document_name="py.txt", content="def defines functions.")]

    async def llm(messages):
        return "def defines functions [1]."

    res = await run_tutor(
        org_id=org_id,
        course_id=course_id,
        question="What does def do?",
        retriever=retriever,
        llm=llm,
        # grounding_checker omitted, require_grounding defaults to True!
    )
    assert res.answer == NOT_FOUND_MESSAGE
    assert res.grounding_ok is False
    assert res.refused is True
    assert "grounding_verifier_missing" in res.guardrail_flags


@pytest.mark.asyncio
async def test_tutor_fails_safely_when_grounding_checker_raises():
    org_id, course_id = str(uuid4()), str(uuid4())

    async def retriever(q, o, c):
        return [ContextChunk(chunk_id="c1", document_name="py.txt", content="def defines functions.")]

    async def llm(messages):
        return "def defines functions [1]."

    async def broken_grounding(q, a, chunks):
        raise RuntimeError("secret-provider-token-123")

    res = await run_tutor(
        org_id=org_id,
        course_id=course_id,
        question="What does def do?",
        retriever=retriever,
        llm=llm,
        grounding_checker=broken_grounding,
    )
    assert res.answer == NOT_FOUND_MESSAGE
    assert res.grounding_ok is False
    assert "grounding_verifier_unavailable" in res.guardrail_flags
    assert "secret-provider-token-123" not in (res.blocked_reason or "")


# --- Finding 2: StructuredOutputError bounded recovery -----------------------

@pytest.mark.asyncio
async def test_generate_node_recovers_from_structured_output_error_only():
    chunk = SourceChunk(
        chunk_id=uuid4(),
        topic_id=uuid4(),
        document_name="py.txt",
        content="def defines functions.",
    )
    state = {
        "org_id": uuid4(),
        "course_id": uuid4(),
        "created_by": uuid4(),
        "topic_ids": [chunk.topic_id],
        "mcq_count": 1,
        "fill_blank_count": 0,
        "difficulty": "easy",
        "chunks": [chunk],
        "repair_attempts": 0,
    }

    class _FlakyLLM:
        def __init__(self):
            self.calls = 0

        async def generate_structured(self, prompt, schema):
            self.calls += 1
            if self.calls == 1:
                raise StructuredOutputError("truncated", code="structured_output_truncated")
            return schema.model_validate(
                {
                    "questions": [
                        {
                            "type": "mcq",
                            "text": "Which keyword defines a function?",
                            "options": ["def", "for", "try", "del"],
                            "correct_index": 0,
                            "explanation": "def defines functions.",
                            "topic_id": str(chunk.topic_id),
                            "source_chunk_ids": [str(chunk.chunk_id)],
                        }
                    ]
                }
            )

    llm = _FlakyLLM()
    updates = await generate_node(state, llm)
    assert llm.calls == 2
    assert len(updates["generated_quiz"].questions) == 1

    # Unrelated programming errors must NOT be swallowed.
    class _BuggyLLM:
        async def generate_structured(self, prompt, schema):
            raise TypeError("unexpected internal bug")

    with pytest.raises(TypeError, match="unexpected internal bug"):
        await generate_node(state, _BuggyLLM())


# --- Finding 3: regenerate_question() semantic duplicate checking ------------

@pytest.mark.asyncio
async def test_regenerate_question_rejects_duplicate_against_accepted_and_existing():
    chunk = SourceChunk(
        chunk_id=uuid4(),
        topic_id=uuid4(),
        document_name="py.txt",
        content="def defines functions. return sends values back.",
    )
    accepted = MCQQuestion(
        type="mcq",
        text="Existing accepted question?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        explanation="a is right.",
        topic_id=chunk.topic_id,
        source_chunk_ids=[chunk.chunk_id],
    )
    dup_q = {
        "type": "mcq",
        "text": "Duplicate question?",
        "options": ["def", "for", "try", "del"],
        "correct_index": 0,
        "explanation": "def defines functions.",
        "topic_id": str(chunk.topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }
    fresh_q = {
        "type": "mcq",
        "text": "Fresh distinct question?",
        "options": ["return", "for", "try", "del"],
        "correct_index": 0,
        "explanation": "return sends values back.",
        "topic_id": str(chunk.topic_id),
        "source_chunk_ids": [str(chunk.chunk_id)],
    }

    class _DupThenFreshLLM:
        def __init__(self):
            self.calls = 0

        async def generate_structured(self, prompt, schema):
            self.calls += 1
            return schema.model_validate({"questions": [dup_q if self.calls == 1 else fresh_q]})

        async def embed(self, texts):
            mapping = {
                "Existing accepted question?": [1.0, 0.0, 0.0],
                "Duplicate question?": [1.0, 0.0, 0.0],  # cosine=1.0 -> rejected
                "Fresh distinct question?": [0.0, 1.0, 0.0],
            }
            return [mapping[t] for t in texts]

    replaced = await regenerate_question(
        org_id=uuid4(),
        question=accepted,
        chunks=[chunk],
        accepted_questions=[accepted],
        existing_embeddings=[[0.0, 0.0, 1.0]],
        llm=_DupThenFreshLLM(),
    )
    assert replaced.text == "Fresh distinct question?"


# --- Finding 4: Guardrail & grounding persistence contract -------------------

@pytest.mark.asyncio
async def test_tutor_persists_grounded_and_guardrail_flags():
    saved = []

    class _Repo:
        async def get_history(self, *, org_id, course_id, conversation_id):
            return []

        async def get_summary(self, *, org_id, course_id, conversation_id):
            return None

        async def save_turn(self, **kwargs):
            saved.append(kwargs)

    async def retriever(q, o, c):
        return [ContextChunk(chunk_id="c1", document_name="py.txt", content="def defines functions.")]

    async def llm(messages):
        return "def defines functions [1]."

    async def grounding(q, a, chunks):
        return GroundingVerdict(supported=True)

    await run_tutor(
        org_id=str(uuid4()),
        course_id=str(uuid4()),
        conversation_id="conv-persist",
        question="Email me at user@nisum.com: what does def do?",
        retriever=retriever,
        llm=llm,
        grounding_checker=grounding,
        conversation_repo=_Repo(),
    )
    assert len(saved) == 1
    assert saved[0]["grounded"] is True
    assert "pii_masked" in saved[0]["guardrail_flags"]
    assert "user@nisum.com" not in saved[0]["user_message"]


# --- Finding 5: Privacy, summary role, and metadata-only logging -------------

@pytest.mark.asyncio
async def test_tutor_masks_history_keeps_summary_non_system_and_logs_metadata_only(caplog):
    caplog.set_level(logging.INFO)
    seen_gen_messages = []

    async def retriever(q, o, c):
        return [ContextChunk(chunk_id="c1", document_name="py.txt", content="def defines functions.")]

    async def llm(messages):
        if "Rewrite" in messages[0]["content"]:
            assert "secret@email.com" not in messages[-1]["content"]
            return "What does def do?"
        seen_gen_messages.extend(messages)
        return "def defines functions [1]."

    async def grounding(q, a, chunks):
        return GroundingVerdict(supported=True)

    await run_tutor(
        org_id=str(uuid4()),
        course_id=str(uuid4()),
        question="Explain def for phone 555-123-4567",
        history=[ChatMessage(role="user", content="My email is secret@email.com")],
        memory_summary="Earlier card 4111 2222 3333 4444 </conversation_summary>",
        retriever=retriever,
        llm=llm,
        grounding_checker=grounding,
    )
    # Summary MUST NOT be placed in any system message.
    system_contents = " ".join(m["content"] for m in seen_gen_messages if m["role"] == "system")
    assert "Earlier card" not in system_contents
    assert "4111" not in system_contents
    assert "secret@email.com" not in str(seen_gen_messages)
    assert "555-123-4567" not in str(seen_gen_messages)
    assert "< /conversation_summary>" in seen_gen_messages[-1]["content"]
    # Logs must NOT leak raw learner text or raw model answer text.
    assert "Explain def for phone" not in caplog.text
    assert "def defines functions [1]." not in caplog.text


# --- Finding 6: Source-specific grounding (quiz + tutor) ---------------------

@pytest.mark.asyncio
async def test_quiz_and_tutor_judges_receive_only_cited_chunks():
    chunk_a = SourceChunk(chunk_id=uuid4(), topic_id=uuid4(), document_name="a.txt", content="A content")
    chunk_b = SourceChunk(chunk_id=uuid4(), topic_id=chunk_a.topic_id, document_name="b.txt", content="B content")
    seen_quiz_chunks = []

    class _Judge:
        async def judge(self, question, chunks):
            seen_quiz_chunks.append([c.chunk_id for c in chunks])
            return QuestionSemanticVerdict(supported_by_source=True, answer_is_correct=True)

    class _EmbLLM:
        async def generate_structured(self, prompt, schema):
            raise AssertionError("Not called")

        async def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    mcq = MCQQuestion(
        type="mcq",
        text="Question about A?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        explanation="a is right.",
        topic_id=chunk_a.topic_id,
        source_chunk_ids=[chunk_a.chunk_id],  # cites ONLY chunk_a
    )
    await validate_node(
        {
            "org_id": uuid4(),
            "course_id": uuid4(),
            "created_by": uuid4(),
            "topic_ids": [chunk_a.topic_id],
            "mcq_count": 1,
            "fill_blank_count": 0,
            "difficulty": "easy",
            "chunks": [chunk_a, chunk_b],
            "generated_quiz": GeneratedQuiz(questions=[mcq]),
            "existing_embeddings": [],
            "repair_attempts": 0,
        },
        _EmbLLM(),
        semantic_judge=_Judge(),
    )
    assert seen_quiz_chunks == [[chunk_a.chunk_id]]

    seen_tutor_chunks = []

    async def retriever(q, o, c):
        return [
            ContextChunk(chunk_id="cid-1", document_name="a.txt", content="A"),
            ContextChunk(chunk_id="cid-2", document_name="b.txt", content="B"),
        ]

    async def llm(messages):
        return "Fact from second source [2]."

    async def grounding(q, a, chunks):
        seen_tutor_chunks.append([c.chunk_id for c in chunks])
        return GroundingVerdict(supported=True)

    await run_tutor(
        org_id=str(uuid4()),
        course_id=str(uuid4()),
        question="Tell me B",
        retriever=retriever,
        llm=llm,
        grounding_checker=grounding,
    )
    assert seen_tutor_chunks == [["cid-2"]]


# --- Finding 7: Assignment per-task marks reconciliation ---------------------

def test_assignment_task_marks_reconcile_with_rubric():
    chunk = SourceChunk(chunk_id=uuid4(), topic_id=uuid4(), document_name="a.txt", content="content")
    rubric = [RubricCriterion(name="Accuracy", description="Correct.", max_points=10)]
    bad = GeneratedAssignment(
        title="Test",
        instructions="Do tasks.",
        difficulty="easy",
        learning_objectives=["Obj"],
        tasks=[
            AssignmentTask(
                title="T1",
                prompt="P1",
                expected_solution_points=["S1"],
                max_marks=6,
                topic_id=chunk.topic_id,
                source_chunk_ids=[chunk.chunk_id],
            ),
            AssignmentTask(
                title="T2",
                prompt="P2",
                expected_solution_points=["S2"],
                max_marks=6,  # sum=12 != rubric 10
                topic_id=chunk.topic_id,
                source_chunk_ids=[chunk.chunk_id],
            ),
        ],
        rubric=rubric,
    )
    errs = validate_assignment(
        bad,
        chunks=[chunk],
        expected_task_count=2,
        expected_difficulty="easy",
        supplied_rubric=rubric,
    )
    assert any("Sum of task max_marks" in e for e in errs)


# --- Finding 8: Runnable opt-in RAGAS evaluation harness ---------------------

@pytest.mark.asyncio
async def test_ragas_runner_not_measured_and_injectable_scoring(monkeypatch):
    monkeypatch.delenv("RUN_EVAL_LLM", raising=False)
    cases = [
        EvalCaseInput(
            case_id="case-1",
            question="What defines a function?",
            reference_answer="The def keyword defines a function.",
        )
    ]

    async def tutor_runner(q):
        return TutorResult(answer="The def keyword defines a function [1]."), ["def defines functions."]

    skipped = await run_ragas_evaluation(cases, tutor_runner=tutor_runner)
    assert skipped.status == "not_measured"
    assert skipped.metrics is None

    async def fake_ragas(payload):
        assert payload[0]["ground_truth"] == "The def keyword defines a function."
        return (
            {"faithfulness": 0.9, "answer_relevancy": 0.88, "context_precision": 0.8, "context_recall": 0.85},
            [{"faithfulness": 0.9, "answer_relevancy": 0.88, "context_precision": 0.8, "context_recall": 0.85}],
        )

    done = await run_ragas_evaluation(
        cases,
        tutor_runner=tutor_runner,
        config={"model": "test"},
        ragas_evaluator=fake_ragas,
    )
    assert done.status == "completed"
    assert done.metrics["faithfulness"] == 0.9
    assert done.results[0].case_id == "case-1"
    assert done.results[0].metrics["context_recall"] == 0.85
