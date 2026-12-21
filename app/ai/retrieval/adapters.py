from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from app.ai.retrieval.reranker import RerankScoresOutput


class LLMModuleEmbeddingAdapter:
    """Wraps AI1's ``app.ai.llm.client.embed`` function into EmbeddingClientProtocol."""

    def __init__(
        self,
        embed_fn: Callable[..., Awaitable[Any]],
        *,
        caller: str = "retrieval",
        model: str | None = None,
    ) -> None:
        self._embed_fn = embed_fn
        self._caller = caller
        self._model = model

    async def embed_query(
        self,
        text: str,
        *,
        org_id: UUID,
        user_id: UUID | None = None,
    ) -> list[float]:
        result = await self._embed_fn(
            [text],
            model=self._model,
            caller=self._caller,
            org_id=str(org_id),
        )
        return list(result.vectors[0])


class LLMModuleJudgeAdapter:
    """Wraps AI1's ``app.ai.llm.client.chat`` function into JudgeModelProtocol."""

    def __init__(
        self,
        chat_fn: Callable[..., Awaitable[Any]],
        message_factory: Callable[[str, str], Any],
        *,
        caller: str = "retrieval_reranker",
        model: str | None = None,
    ) -> None:
        self._chat_fn = chat_fn
        self._message_factory = message_factory
        self._caller = caller
        self._model = model

    async def structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[RerankScoresOutput],
        org_id: UUID,
        user_id: UUID | None = None,
    ) -> RerankScoresOutput:
        messages = [
            self._message_factory("system", system_prompt),
            self._message_factory("user", user_prompt),
        ]
        result = await self._chat_fn(
            messages,
            model=self._model,
            response_model=response_model,
            temperature=0.0,
            caller=self._caller,
            org_id=str(org_id),
        )
        if isinstance(result.parsed, response_model):
            return result.parsed
        return response_model.model_validate_json(result.text)
