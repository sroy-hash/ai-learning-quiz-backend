"""Regression tests for large-scale quiz judging, truncation recovery, and keyword casing."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.llm.schemas import StructuredOutputError
from app.ai.quiz import (
    GeneratedFillBlankQuiz,
    GeneratedMCQQuiz,
    SourceChunk,
    generate_quiz,
)
from app.ai.quiz.quality import (
    DEFAULT_JUDGE_BATCH_SIZE,
    IndexedQuestionSemanticVerdict,
    LLMModuleQuizJudge,
    QuestionSemanticVerdict,
    QuizBatchSemanticVerdict,
    validate_code_keyword_casing,
)
from app.ai.quiz.schemas import FillBlankQuestion, MCQQuestion
from tests.ai.quiz.fakes import FakeQuizRepository


def _chunk(content: str = "The def keyword defines a function. Python lists use square brackets.") -> SourceChunk:
    return SourceChunk(
        chunk_id=uuid4(),
        topic_id=uuid4(),
        document_name="python.md",
        page_number=1,
        content=content,
    )


def _make_mcq(idx: int, chunk: SourceChunk, *, options=None, correct_index: int = 0) -> MCQQuestion:
    opts = options or [f"optA{idx}", f"optB{idx}", f"optC{idx}", f"optD{idx}"]
    return MCQQuestion(
        type="mcq",
        text=f"Distinct concept {idx} question?",
        options=opts,
        correct_index=correct_index,
        explanation=f"{opts[correct_index]} is correct.",
        topic_id=chunk.topic_id,
        source_chunk_ids=[chunk.chunk_id],
    )


@pytest.mark.asyncio
async def test_30_questions_judged_in_batches_of_at_most_3(monkeypatch) -> None:
    chunk = _chunk()
    items = [(i, _make_mcq(i, chunk), [chunk]) for i in range(30)]
    batch_sizes: list[int] = []
    seen_indices: list[int] = []

    async def fake_chat(messages, *, response_model=None, **kwargs):
        assert response_model is QuizBatchSemanticVerdict
        prompt = messages[-1].content
        indices = [
            int(line.split("--- Q")[1].split(" ---")[0])
            for line in prompt.splitlines()
            if line.startswith("--- Q") and line.endswith(" ---")
        ]
        batch_sizes.append(len(indices))
        seen_indices.extend(indices)
        return SimpleNamespace(
            parsed=QuizBatchSemanticVerdict(
                verdicts=[
                    IndexedQuestionSemanticVerdict(
                        index=idx,
                        supported_by_source=True,
                        answer_is_correct=True,
                        reason="",
                    )
                    for idx in indices
                ]
            ),
            text="",
        )

    monkeypatch.setattr("app.ai.llm.chat", fake_chat)
    judge = LLMModuleQuizJudge(uuid4(), batch_size=DEFAULT_JUDGE_BATCH_SIZE)
    verdicts = await judge.judge_batch(items)

    assert len(batch_sizes) == 10
    assert all(sz <= 3 for sz in batch_sizes)
    assert seen_indices == [1, 2, 3] * 10
    assert set(verdicts.keys()) == set(range(30))


@pytest.mark.asyncio
async def test_batch_verdict_detects_missing_duplicate_and_invalid_indices(monkeypatch) -> None:
    chunk = _chunk()
    items = [(10, _make_mcq(10, chunk), [chunk]), (11, _make_mcq(11, chunk), [chunk]), (12, _make_mcq(12, chunk), [chunk])]
    single_calls: list[str] = []

    async def fake_chat(messages, *, response_model=None, **kwargs):
        if response_model is QuizBatchSemanticVerdict:
            # Local indices 1..3 map to original indices 10, 11, 12:
            # 1 (orig 10): valid, 2 (orig 11): duplicated (ambiguous!), 3 (orig 12): missing, 99: unexpected
            return SimpleNamespace(
                parsed=QuizBatchSemanticVerdict(
                    verdicts=[
                        IndexedQuestionSemanticVerdict(index=1, supported_by_source=True, answer_is_correct=True, reason=""),
                        IndexedQuestionSemanticVerdict(index=2, supported_by_source=True, answer_is_correct=True, reason=""),
                        IndexedQuestionSemanticVerdict(index=2, supported_by_source=False, answer_is_correct=False, reason="Conflict"),
                        IndexedQuestionSemanticVerdict(index=99, supported_by_source=True, answer_is_correct=True, reason="Bad"),
                    ]
                ),
                text="",
            )
        single_calls.append(messages[-1].content)
        return SimpleNamespace(
            parsed=QuestionSemanticVerdict(supported_by_source=True, answer_is_correct=True, reason="Fallback ok"),
            text="",
        )

    monkeypatch.setattr("app.ai.llm.chat", fake_chat)
    judge = LLMModuleQuizJudge(uuid4(), batch_size=3)
    verdicts = await judge.judge_batch(items)

    assert set(verdicts.keys()) == {10, 11, 12}
    assert verdicts[10].reason == ""
    assert verdicts[11].reason == "Fallback ok"
    assert verdicts[12].reason == "Fallback ok"
    assert len(single_calls) == 2


@pytest.mark.asyncio
async def test_individual_judge_recovers_from_truncation_once(monkeypatch) -> None:
    chunk = _chunk()
    q = _make_mcq(0, chunk)
    attempts = 0

    async def fake_chat(messages, *, response_model=None, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise StructuredOutputError("truncated", code="structured_output_truncated")
        return SimpleNamespace(
            parsed=QuestionSemanticVerdict(supported_by_source=True, answer_is_correct=True, reason="Compact ok"),
            text="",
        )

    monkeypatch.setattr("app.ai.llm.chat", fake_chat)
    judge = LLMModuleQuizJudge(uuid4())
    verdict = await judge.judge(q, [chunk])
    assert attempts == 2
    assert verdict.supported_by_source is True
    assert verdict.reason == "Compact ok"


@pytest.mark.asyncio
async def test_repeated_judge_truncation_fails_without_persisting_quiz(monkeypatch) -> None:
    chunk = _chunk()

    class _Retr:
        async def get_topic_chunks(self, course_id, topic_ids):
            return [chunk]

    class _OneMCQ:
        async def generate_structured(self, prompt, schema):
            return schema.model_validate({"questions": [_make_mcq(0, chunk).model_dump(mode="json")]})

        async def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    async def always_truncate(messages, *, response_model=None, **kwargs):
        raise StructuredOutputError("truncated", code="structured_output_truncated")

    monkeypatch.setattr("app.ai.llm.chat", always_truncate)
    repo = FakeQuizRepository()
    judge = LLMModuleQuizJudge(uuid4(), batch_size=3)

    with pytest.raises(StructuredOutputError):
        await generate_quiz(
            course_id=uuid4(),
            created_by=uuid4(),
            topic_ids=[chunk.topic_id],
            mcq_count=1,
            fill_blank_count=0,
            difficulty="easy",
            retriever=_Retr(),
            llm=_OneMCQ(),
            repository=repo,
            semantic_judge=judge,
            judge_batch_size=3,
        )
    assert repo.quizzes == {}


def test_case_sensitive_code_keyword_validation() -> None:
    chunk = _chunk("The def keyword defines functions. The return keyword sends a value back.")

    bad_mcq = _make_mcq(
        1,
        chunk,
        options=["Def", "for", "class", "import"],
        correct_index=0,
    )
    errs = validate_code_keyword_casing(bad_mcq, source_text=chunk.content)
    assert errs and "'def'" in errs[0] and "'Def'" in errs[0]

    good_mcq = _make_mcq(
        2,
        chunk,
        options=["def", "for", "class", "import"],
        correct_index=0,
    )
    assert validate_code_keyword_casing(good_mcq, source_text=chunk.content) == []

    # True/False/None are capitalized in Python and must NOT trigger errors.
    bool_mcq = _make_mcq(
        3,
        chunk,
        options=["True", "False", "None", "pass"],
        correct_index=0,
    )
    assert validate_code_keyword_casing(bool_mcq, source_text=chunk.content) == []

    # Fill-blank with miscapitalized code keyword is also caught.
    bad_fb = FillBlankQuestion(
        type="fill_blank",
        text="In Python, the _____ keyword defines a function.",
        accepted_answers=["Def"],
        explanation="Use def.",
        topic_id=chunk.topic_id,
        source_chunk_ids=[chunk.chunk_id],
    )
    assert validate_code_keyword_casing(bad_fb, source_text=chunk.content)


@pytest.mark.asyncio
async def test_cross_batch_conceptual_duplicate_rejected_and_repaired() -> None:
    chunk = _chunk("The def keyword defines a function. Python tuples are immutable.")

    class _Retr:
        async def get_topic_chunks(self, course_id, topic_ids):
            return [chunk]

    class _DupThenFixedLLM:
        def __init__(self):
            self.repair_called = False
            self._vecs: dict[str, list[float]] = {}

        async def generate_structured(self, prompt, schema):
            if schema is GeneratedMCQQuiz:
                return schema.model_validate(
                    {
                        "questions": [
                            {
                                "type": "mcq",
                                "text": "What keyword is used to define a function in Python?",
                                "options": ["def", "for", "if", "try"],
                                "correct_index": 0,
                                "explanation": "def defines a function.",
                                "topic_id": str(chunk.topic_id),
                                "source_chunk_ids": [str(chunk.chunk_id)],
                            }
                        ]
                    }
                )
            assert schema is GeneratedFillBlankQuiz
            if "DO NOT DUPLICATE" in prompt:
                self.repair_called = True
                return schema.model_validate(
                    {
                        "questions": [
                            {
                                "type": "fill_blank",
                                "text": "Python tuples are _____ sequences.",
                                "accepted_answers": ["immutable"],
                                "explanation": "Tuples cannot be changed.",
                                "topic_id": str(chunk.topic_id),
                                "source_chunk_ids": [str(chunk.chunk_id)],
                            }
                        ]
                    }
                )
            return schema.model_validate(
                {
                    "questions": [
                        {
                            "type": "fill_blank",
                            "text": "A _____ defines a function in Python.",
                            "accepted_answers": ["def"],
                            "explanation": "def defines a function.",
                            "topic_id": str(chunk.topic_id),
                            "source_chunk_ids": [str(chunk.chunk_id)],
                        }
                    ]
                }
            )

        async def embed(self, texts):
            # Deterministic content-keyed orthogonal embeddings so EmbeddingCache
            # never collides across incremental repair passes.
            out = []
            for t in texts:
                if t not in self._vecs:
                    idx = len(self._vecs)
                    v = [0.0] * 16
                    v[idx % 16] = 1.0
                    self._vecs[t] = v
                out.append(self._vecs[t])
            return out

    repo = FakeQuizRepository()
    llm = _DupThenFixedLLM()
    quiz_id = await generate_quiz(
        course_id=uuid4(),
        created_by=uuid4(),
        topic_ids=[chunk.topic_id],
        mcq_count=1,
        fill_blank_count=1,
        difficulty="easy",
        retriever=_Retr(),
        llm=llm,
        repository=repo,
        split_mixed_batches=True,
    )
    assert llm.repair_called is True
    quiz = repo.quizzes[quiz_id]["quiz"]
    assert len(quiz.questions) == 2
    assert quiz.questions[1].accepted_answers == ["immutable"]
