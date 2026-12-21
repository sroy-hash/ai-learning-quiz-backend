from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.retrieval import (
    ChunkRelevanceScore,
    LLMModuleEmbeddingAdapter,
    LLMModuleJudgeAdapter,
    RerankScoresOutput,
)


@pytest.mark.asyncio
async def test_llm_module_embedding_adapter_calls_embed_fn() -> None:
    calls: list[dict[str, object]] = []

    async def fake_embed(
        texts: list[str],
        *,
        model: str | None = None,
        caller: str | None = None,
        course_id: str | None = None,
    ) -> SimpleNamespace:
        calls.append(
            {"texts": texts, "model": model, "caller": caller, "course_id": course_id}
        )
        return SimpleNamespace(vectors=[[0.25, 0.75]])

    course_id = uuid4()
    adapter = LLMModuleEmbeddingAdapter(fake_embed, caller="retrieval_test")
    vector = await adapter.embed_query("binary search", course_id=course_id)

    assert vector == [0.25, 0.75]
    assert calls == [
        {
            "texts": ["binary search"],
            "model": None,
            "caller": "retrieval_test",
            "course_id": str(course_id),
        }
    ]


@pytest.mark.asyncio
async def test_llm_module_judge_adapter_calls_chat_fn() -> None:
    calls: list[dict[str, object]] = []

    async def fake_chat(
        messages: list[tuple[str, str]],
        *,
        model: str | None = None,
        response_model: type[RerankScoresOutput] | None = None,
        temperature: float = 0.0,
        caller: str | None = None,
        course_id: str | None = None,
    ) -> SimpleNamespace:
        calls.append(
            {
                "messages": messages,
                "model": model,
                "response_model": response_model,
                "temperature": temperature,
                "caller": caller,
                "course_id": course_id,
            }
        )
        parsed = RerankScoresOutput(
            scores=[ChunkRelevanceScore(index=0, relevance=0.9)]
        )
        return SimpleNamespace(parsed=parsed, text="")

    course_id = uuid4()
    adapter = LLMModuleJudgeAdapter(
        fake_chat,
        message_factory=lambda role, content: (role, content),
    )
    out = await adapter.structured_output(
        system_prompt="sys",
        user_prompt="usr",
        response_model=RerankScoresOutput,
        course_id=course_id,
    )

    assert out.scores[0].relevance == 0.9
    assert calls[0]["temperature"] == 0.0
    assert calls[0]["course_id"] == str(course_id)
    assert calls[0]["messages"] == [("system", "sys"), ("user", "usr")]
