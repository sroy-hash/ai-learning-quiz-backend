"""Tests for bounded transient Ollama failure recovery and memory-friendly options."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest
from ollama import ResponseError

from app.ai.llm.adapters import ollama as ollama_mod
from app.ai.llm.adapters.ollama import OllamaAdapter, _is_retryable_ollama_error
from app.ai.llm.schemas import ChatMessage


def test_retryable_error_classification() -> None:
    assert _is_retryable_ollama_error(ResponseError("unexpected EOF", status_code=500)) is True
    assert _is_retryable_ollama_error(ResponseError("bad gateway", status_code=502)) is True
    assert _is_retryable_ollama_error(ResponseError("service unavailable", status_code=503)) is True
    assert _is_retryable_ollama_error(httpx.RemoteProtocolError("server disconnected")) is True
    assert _is_retryable_ollama_error(ResponseError("model not found", status_code=404)) is False
    assert _is_retryable_ollama_error(ResponseError("invalid request", status_code=400)) is False
    assert _is_retryable_ollama_error(ValueError("not transient")) is False


def test_chat_retries_transient_500_unexpected_eof_and_succeeds(monkeypatch) -> None:
    adapter = OllamaAdapter()
    calls = 0

    async def fake_chat(**_kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ResponseError("unexpected EOF", status_code=500)
        return {
            "message": {"content": "ok"},
            "done_reason": "stop",
            "prompt_eval_count": 10,
            "eval_count": 2,
        }

    monkeypatch.setattr(adapter._client, "chat", fake_chat)

    res = asyncio.run(
        adapter.chat([ChatMessage(role="user", content="hi")], model="gemma3:4b")
    )
    assert res.text == "ok"
    assert calls == 2


def test_chat_does_not_retry_400_client_error(monkeypatch) -> None:
    adapter = OllamaAdapter()
    mock_chat = AsyncMock(side_effect=ResponseError("bad request", status_code=400))
    monkeypatch.setattr(adapter._client, "chat", mock_chat)

    with pytest.raises(ResponseError):
        asyncio.run(adapter.chat([ChatMessage(role="user", content="hi")], model="gemma3:4b"))
    assert mock_chat.await_count == 1


def test_embed_and_chat_forward_memory_tuning_options(monkeypatch) -> None:
    monkeypatch.setattr(ollama_mod.settings, "ollama_num_ctx", 2048)
    monkeypatch.setattr(ollama_mod.settings, "ollama_keep_alive", "5m")
    monkeypatch.setattr(ollama_mod.settings, "ollama_embed_keep_alive", 0)
    monkeypatch.setattr(ollama_mod.settings, "ollama_embedding_dimensions", 4)

    adapter = OllamaAdapter()
    captured_chat: dict = {}
    captured_embed: dict = {}

    async def fake_chat(**kwargs):
        captured_chat.update(kwargs)
        return {"message": {"content": "ok"}, "done_reason": "stop"}

    async def fake_embed(**kwargs):
        captured_embed.update(kwargs)
        return {"embeddings": [[0.1, 0.2, 0.3, 0.4]]}

    monkeypatch.setattr(adapter._client, "chat", fake_chat)
    monkeypatch.setattr(adapter._client, "embed", fake_embed)

    asyncio.run(adapter.chat([ChatMessage(role="user", content="hi")], model="gemma3:4b"))
    asyncio.run(adapter.embed(["hello"], model="qwen3-embedding:4b"))

    assert captured_chat["options"]["num_ctx"] == 2048
    assert captured_chat["keep_alive"] == "5m"
    assert captured_embed["keep_alive"] == 0
