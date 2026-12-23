from unittest.mock import AsyncMock

import pytest

from app.ai.llm.adapters.ollama import OllamaAdapter
from app.ai.llm.config import settings


@pytest.mark.asyncio
async def test_configurable_embedding_dimensions(monkeypatch):
    monkeypatch.setattr(settings, "ollama_embedding_dimensions", 1536)

    adapter = OllamaAdapter()
    adapter._client.embed = AsyncMock(
        return_value={"embeddings": [[0.01] * 1536]}
    )

    result = await adapter.embed(
        ["Python functions"],
        model="qwen3-embedding:4b",
    )

    assert len(result.vectors[0]) == 1536

    adapter._client.embed.assert_awaited_once_with(
        model="qwen3-embedding:4b",
        input=["Python functions"],
        dimensions=1536,
    )


@pytest.mark.asyncio
async def test_backward_compatibility(monkeypatch):
    monkeypatch.setattr(settings, "ollama_embedding_dimensions", None)

    adapter = OllamaAdapter()
    adapter._client.embed = AsyncMock(
        return_value={"embeddings": [[0.01] * 768]}
    )

    result = await adapter.embed(
        ["Python functions"],
        model="nomic-embed-text",
    )

    assert len(result.vectors[0]) == 768

    adapter._client.embed.assert_awaited_once_with(
        model="nomic-embed-text",
        input=["Python functions"],
    )


@pytest.mark.asyncio
async def test_reject_incorrect_dimensions(monkeypatch):
    monkeypatch.setattr(settings, "ollama_embedding_dimensions", 1536)

    adapter = OllamaAdapter()
    adapter._client.embed = AsyncMock(
        return_value={"embeddings": [[0.01] * 768]}
    )

    with pytest.raises(ValueError, match="expected 1536"):
        await adapter.embed(
            ["Python functions"],
            model="qwen3-embedding:4b",
        )


@pytest.mark.asyncio
async def test_reject_missing_embeddings(monkeypatch):
    monkeypatch.setattr(settings, "ollama_embedding_dimensions", 1536)

    adapter = OllamaAdapter()
    adapter._client.embed = AsyncMock(
        return_value={"embeddings": []}
    )

    with pytest.raises(ValueError, match="Expected 1 embeddings"):
        await adapter.embed(
            ["Python functions"],
            model="qwen3-embedding:4b",
        )