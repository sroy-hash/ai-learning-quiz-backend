from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any
from uuid import UUID

from app.ai.contracts.common import parse_uuid
from app.ai.retrieval.reranker import RerankScoresOutput
from app.ai.retrieval.schemas import RetrievedChunk, SearchMode

if TYPE_CHECKING:
    from app.ai.retrieval.service import HybridRetriever
    from app.ai.tutor.schemas import ContextChunk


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


def retrieved_chunk_to_context_chunk(chunk: RetrievedChunk) -> ContextChunk:
    """Translate a shared ``RetrievedChunk`` into the tutor's ``ContextChunk``."""
    from app.ai.tutor.schemas import ContextChunk

    return ContextChunk(
        chunk_id=str(chunk.chunk_id),
        document_name=chunk.document,
        page_number=chunk.page,
        content=chunk.content,
        score=chunk.score,
    )


class HybridTutorRetrieverAdapter:
    """Async adapter connecting ``HybridRetriever`` to the AI tutor's ``Retriever``."""

    def __init__(
        self,
        retriever: HybridRetriever,
        *,
        mode: SearchMode = "hybrid",
        top_k: int | None = None,
        min_score: float | None = None,
    ) -> None:
        self._retriever = retriever
        self._mode = mode
        self._top_k = top_k
        self._min_score = min_score

    async def __call__(
        self,
        query: str,
        org_id: str,
        course_id: str,
    ) -> list[ContextChunk]:
        org_uuid = parse_uuid(org_id, field_name="org_id")
        course_uuid = parse_uuid(course_id, field_name="course_id")
        retrieved = await self._retriever.retrieve(
            org_id=org_uuid,
            course_id=course_uuid,
            query=query,
            mode=self._mode,
            top_k=self._top_k,
            min_score=self._min_score,
        )
        return [retrieved_chunk_to_context_chunk(chunk) for chunk in retrieved]
