from uuid import uuid4

import pytest

from app.ai.llm import ChatMessage, ChatResult, chat_stream
from app.ai.llm import client as llm_client
from app.ai.llm import usage as llm_usage
from app.ai.llm.base import LLMAdapter
from app.ai.quiz.dependencies import SourceChunk
from app.ai.quiz.quality import LLMModuleQuizJudge, QuestionSemanticVerdict
from app.ai.quiz.schemas import MCQQuestion
from app.ai.tutor.dependencies import (
    LLMUnavailableError,
    make_grounding_checker,
    make_stream_llm,
)
from app.ai.tutor.schemas import ContextChunk, GroundingVerdict


class _StreamingFakeAdapter(LLMAdapter):
    name = "fake_stream"

    def __init__(self, chunks=None, error=None, parsed=None):
        self._chunks = chunks or ["Hello ", "world"]
        self._error = error
        self._parsed = parsed

    async def chat(self, messages, *, model, response_model=None, temperature=0.0):
        if self._error:
            raise self._error
        return ChatResult(
            text="ok",
            parsed=self._parsed,
            model=model,
            duration_ms=3,
        )

    async def embed(self, texts, *, model):
        raise NotImplementedError

    async def chat_stream(self, messages, *, model, temperature=0.0):
        if self._error:
            raise self._error
        for chunk in self._chunks:
            yield chunk


@pytest.mark.asyncio
async def test_shared_chat_stream_yields_chunks_and_logs_usage(monkeypatch):
    recorded = []
    monkeypatch.setattr(llm_usage, "_sink", recorded.append)
    monkeypatch.setattr(llm_client, "_adapter_instance", _StreamingFakeAdapter(["RAG ", "works."]))

    out = [
        part
        async for part in chat_stream(
            [ChatMessage(role="user", content="hi")],
            caller="test_stream",
            course_id="course-1",
        )
    ]
    assert out == ["RAG ", "works."]
    assert len(recorded) == 1
    assert recorded[0].caller == "test_stream"
    assert recorded[0].course_id == "course-1"
    assert recorded[0].success is True


@pytest.mark.asyncio
async def test_shared_chat_stream_logs_failure_and_tutor_wraps_error(monkeypatch):
    recorded = []
    monkeypatch.setattr(llm_usage, "_sink", recorded.append)
    monkeypatch.setattr(
        llm_client,
        "_adapter_instance",
        _StreamingFakeAdapter(error=RuntimeError("provider down")),
    )

    stream = make_stream_llm("course-1")
    with pytest.raises(LLMUnavailableError):
        async for _ in stream([{"role": "user", "content": "hi"}]):
            pass

    assert len(recorded) == 1
    assert recorded[0].success is False
    assert recorded[0].course_id == "course-1"


@pytest.mark.asyncio
async def test_grounding_checker_and_quiz_judge_use_shared_chat(monkeypatch):
    course_id = uuid4()
    monkeypatch.setattr(
        llm_client,
        "_adapter_instance",
        _StreamingFakeAdapter(parsed=GroundingVerdict(supported=True, reason="Grounded.")),
    )
    checker = make_grounding_checker(str(course_id))
    verdict = await checker(
        "What is def?",
        "def defines a function [1].",
        [ContextChunk(chunk_id="c1", document_name="py.txt", content="def defines a function.")],
    )
    assert verdict.supported is True

    monkeypatch.setattr(
        llm_client,
        "_adapter_instance",
        _StreamingFakeAdapter(
            parsed=QuestionSemanticVerdict(
                supported_by_source=True,
                answer_is_correct=True,
                reason="Exact match.",
            )
        ),
    )
    judge = LLMModuleQuizJudge(course_id)
    topic_id, chunk_id = uuid4(), uuid4()
    q = MCQQuestion(
        type="mcq",
        text="What defines a function?",
        options=["def", "for", "if", "try"],
        correct_index=0,
        explanation="def defines functions.",
        topic_id=topic_id,
        source_chunk_ids=[chunk_id],
    )
    chunk = SourceChunk(
        chunk_id=chunk_id,
        topic_id=topic_id,
        document_name="py.txt",
        page_number=1,
        content="The def keyword defines a function.",
    )
    q_verdict = await judge.judge(q, [chunk])
    assert q_verdict.supported_by_source and q_verdict.answer_is_correct
