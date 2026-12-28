"""Mocked SDK/HTTP tests for OpenAIAdapter, AnthropicAdapter, and provider routing."""
from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from app.ai.llm.adapters.anthropic_adapter import AnthropicAdapter
from app.ai.llm.adapters.openai_adapter import OpenAIAdapter
from app.ai.llm.schemas import ChatMessage, StructuredOutputError
from app.ai.quiz.schemas import GeneratedMCQQuiz


def _sample_mcq_payload():
    tid, cid = str(uuid4()), str(uuid4())
    return {
        "questions": [
            {
                "type": "mcq",
                "text": "Which keyword defines a function?",
                "options": ["def", "for", "try", "del"],
                "correct_index": 0,
                "explanation": "def defines functions.",
                "topic_id": tid,
                "source_chunk_ids": [cid],
            }
        ]
    }


# --- OpenAIAdapter ------------------------------------------------------------

@pytest.mark.asyncio
async def test_openai_adapter_chat_structured_embed_stream_and_errors():
    payload = _sample_mcq_payload()

    async def fake_create(**kwargs):
        if kwargs.get("stream"):
            async def gen():
                for tok in ("Hi ", "OpenAI"):
                    yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=tok))])
            return gen()
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)), finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=8),
            model_dump=lambda: {"ok": True},
        )

    async def fake_embed(**kwargs):
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[0.2, 0.4, 0.6])],
            usage=SimpleNamespace(prompt_tokens=4),
        )

    adapter = object.__new__(OpenAIAdapter)
    adapter._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)),
        embeddings=SimpleNamespace(create=fake_embed),
    )

    res = await adapter.chat(
        [ChatMessage(role="user", content="Generate")],
        model="gpt-4o-mini",
        response_model=GeneratedMCQQuiz,
    )
    assert isinstance(res.parsed, GeneratedMCQQuiz)
    assert res.prompt_tokens == 10

    emb = await adapter.embed(["hello"], model="text-embedding-3-small")
    assert emb.vectors == [[0.2, 0.4, 0.6]]

    streamed = [
        part async for part in adapter.chat_stream([ChatMessage(role="user", content="hi")], model="gpt-4o-mini")
    ]
    assert streamed == ["Hi ", "OpenAI"]

    async def truncated_create(**kwargs):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"questions":['), finish_reason="length")],
            usage=None,
            model_dump=lambda: {},
        )

    adapter._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=truncated_create))
    )
    with pytest.raises(StructuredOutputError) as exc_info:
        await adapter.chat(
            [ChatMessage(role="user", content="Generate")],
            model="gpt-4o-mini",
            response_model=GeneratedMCQQuiz,
        )
    assert exc_info.value.code == "structured_output_truncated"


# --- AnthropicAdapter ---------------------------------------------------------

@pytest.mark.asyncio
async def test_anthropic_adapter_chat_structured_stream_and_embed_error():
    payload = _sample_mcq_payload()

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        if body.get("stream"):
            sse = (
                'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hello "}}\n'
                'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Claude"}}\n'
                'data: [DONE]\n'
            )
            return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})
        assert "system" in body
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": json.dumps(payload)}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 12, "output_tokens": 9},
            },
        )

    adapter = object.__new__(AnthropicAdapter)
    adapter._base_url = "https://api.anthropic.com"
    adapter._client = httpx.AsyncClient(
        base_url="https://api.anthropic.com",
        transport=httpx.MockTransport(handler),
    )

    try:
        res = await adapter.chat(
            [
                ChatMessage(role="system", content="You are concise."),
                ChatMessage(role="user", content="Generate"),
            ],
            model="claude-3-5-haiku-latest",
            response_model=GeneratedMCQQuiz,
        )
        assert isinstance(res.parsed, GeneratedMCQQuiz)
        assert res.prompt_tokens == 12
        assert res.completion_tokens == 9

        chunks = [
            c async for c in adapter.chat_stream([ChatMessage(role="user", content="hi")], model="claude")
        ]
        assert chunks == ["Hello ", "Claude"]

        with pytest.raises(NotImplementedError, match="does not provide an embeddings API"):
            await adapter.embed(["hello"], model="none")
    finally:
        await adapter._client.aclose()


@pytest.mark.asyncio
async def test_anthropic_adapter_rejects_max_tokens_truncation():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": '{"questions": ['}],
                "stop_reason": "max_tokens",
                "usage": {"input_tokens": 10, "output_tokens": 2048},
            },
        )

    adapter = object.__new__(AnthropicAdapter)
    adapter._base_url = "https://api.anthropic.com"
    adapter._client = httpx.AsyncClient(
        base_url="https://api.anthropic.com",
        transport=httpx.MockTransport(handler),
    )
    try:
        with pytest.raises(StructuredOutputError) as exc_info:
            await adapter.chat(
                [ChatMessage(role="user", content="Generate")],
                model="claude",
                response_model=GeneratedMCQQuiz,
            )
        assert exc_info.value.code == "structured_output_truncated"
    finally:
        await adapter._client.aclose()
