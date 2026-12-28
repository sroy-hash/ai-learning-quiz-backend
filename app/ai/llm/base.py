from __future__ import annotations

import abc
from collections.abc import AsyncIterator

from pydantic import BaseModel

from .schemas import ChatMessage, ChatResult, EmbeddingResult


class LLMAdapter(abc.ABC):
    """
    Base interface every provider adapter implements.

    Keep this interface stable — AI2, AI3 and AI4 all code against
    `chat()` and `embed()`, never against a specific provider's SDK.
    """

    name: str

    @abc.abstractmethod
    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        response_model: type[BaseModel] | None = None,
        temperature: float = 0.0,
    ) -> ChatResult:
        """
        Send a chat completion request.

        If `response_model` is given, the adapter must validate the model's
        output against it and return the parsed instance in `ChatResult.parsed`
        — callers doing structured generation (quiz questions, grading, etc.)
        should never have to call json.loads() themselves.
        """
        ...

    @abc.abstractmethod
    async def embed(self, texts: list[str], *, model: str) -> EmbeddingResult:
        """Return one embedding vector per input text, in the same order."""
        ...

    async def chat_stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        temperature: float = 0.0,
    ) -> AsyncIterator[str]:
        """Yield answer text chunks directly from the provider.

        Default raises ``NotImplementedError`` so minimal test doubles only
        implement ``chat()`` and ``embed()``.
        """
        raise NotImplementedError(
            f"Adapter '{self.name}' does not implement true token streaming."
        )
        yield  # pragma: no cover
