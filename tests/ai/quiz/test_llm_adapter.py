from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import BaseModel, ValidationError

from app.ai.quiz.llm_adapter import QuizLLMAdapter


class SampleResponse(BaseModel):
    answer: str


@pytest.mark.asyncio
async def test_generate_structured(monkeypatch):
    course_id = uuid4()

    mock_chat = AsyncMock(
        return_value=SimpleNamespace(
            parsed=SampleResponse(answer="Python")
        )
    )

    monkeypatch.setattr(
        "app.ai.quiz.llm_adapter.chat",
        mock_chat
    )

    adapter = QuizLLMAdapter(course_id)

    result = await adapter.generate_structured(
        "Name a programming language",
        SampleResponse
    )

    assert isinstance(result, SampleResponse)
    assert result.answer == "Python"

    mock_chat.assert_awaited_once()

    arguments = mock_chat.call_args.kwargs

    assert arguments["course_id"] == str(course_id)
    assert arguments["caller"] == "quiz_generation"
    assert arguments["response_model"] is SampleResponse
    assert arguments["messages"][0].role == "user"
    assert arguments["messages"][0].content == (
        "Name a programming language"
    )


@pytest.mark.asyncio
async def test_embed(monkeypatch):
    course_id = uuid4()
    vectors = [[0.1, 0.2, 0.3]]

    mock_embed = AsyncMock(
        return_value=SimpleNamespace(vectors=vectors)
    )

    monkeypatch.setattr(
        "app.ai.quiz.llm_adapter.embed",
        mock_embed
    )

    adapter = QuizLLMAdapter(course_id)

    result = await adapter.embed(["Python"])

    assert result == vectors

    mock_embed.assert_awaited_once_with(
        ["Python"],
        caller="quiz_generation",
        course_id=str(course_id)
    )


@pytest.mark.asyncio
async def test_missing_structured_output(monkeypatch):
    mock_chat = AsyncMock(
        return_value=SimpleNamespace(parsed=None)
    )

    monkeypatch.setattr(
        "app.ai.quiz.llm_adapter.chat",
        mock_chat
    )

    adapter = QuizLLMAdapter(uuid4())

    with pytest.raises(ValueError):
        await adapter.generate_structured(
            "Generate an answer",
            SampleResponse
        )


@pytest.mark.asyncio
async def test_invalid_structured_output(monkeypatch):
    mock_chat = AsyncMock(
        return_value=SimpleNamespace(
            parsed={"unexpected_field": "Python"}
        )
    )

    monkeypatch.setattr(
        "app.ai.quiz.llm_adapter.chat",
        mock_chat
    )

    adapter = QuizLLMAdapter(uuid4())

    with pytest.raises(ValidationError):
        await adapter.generate_structured(
            "Generate an answer",
            SampleResponse
        )
