"""OpenAI provider adapter using the official ``openai`` async SDK."""
from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    RateLimitError,
)
from pydantic import BaseModel
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from ..base import LLMAdapter
from ..config import settings
from ..schemas import (
    ChatMessage,
    ChatResult,
    EmbeddingResult,
    StructuredOutputError,
)

RETRYABLE = (RateLimitError, APITimeoutError, APIConnectionError)


class OpenAIAdapter(LLMAdapter):
    """Adapter for the standard OpenAI API (chat, structured JSON, streaming, embeddings)."""

    name = "openai"

    def __init__(self) -> None:
        kwargs: dict = {
            "api_key": settings.openai_api_key,
            "timeout": settings.request_timeout_seconds,
        }
        if settings.openai_base_url:
            kwargs["base_url"] = settings.openai_base_url
        self._client = AsyncOpenAI(**kwargs)

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(RETRYABLE),
    )
    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        response_model: type[BaseModel] | None = None,
        temperature: float = 0.0,
    ) -> ChatResult:
        start = time.perf_counter()
        payload_messages = [m.model_dump() for m in messages]
        if response_model is not None:
            payload_messages.append(
                {
                    "role": "system",
                    "content": (
                        "Respond with a single JSON object only, no prose, "
                        f"matching this schema: {response_model.model_json_schema()}"
                    ),
                }
            )

        kwargs: dict = {
            "model": model,
            "messages": payload_messages,
            "temperature": temperature,
        }
        if response_model is not None:
            kwargs["response_format"] = {"type": "json_object"}

        resp = await self._client.chat.completions.create(**kwargs)
        duration_ms = int((time.perf_counter() - start) * 1000)

        choice_text = resp.choices[0].message.content or ""
        finish_reason = resp.choices[0].finish_reason
        parsed = None

        if response_model is not None:
            if finish_reason == "length":
                raise StructuredOutputError(
                    f"OpenAI structured output truncated at token limit "
                    f"(finish_reason='length', model={model!r}).",
                    code="structured_output_truncated",
                )
            try:
                payload = json.loads(choice_text)
            except json.JSONDecodeError as exc:
                raise StructuredOutputError(
                    f"OpenAI returned invalid JSON for {response_model.__name__}.",
                    code="structured_output_invalid_json",
                ) from exc
            parsed = response_model.model_validate(payload)

        return ChatResult(
            text=choice_text,
            raw=resp.model_dump(),
            parsed=parsed,
            prompt_tokens=resp.usage.prompt_tokens if resp.usage else 0,
            completion_tokens=resp.usage.completion_tokens if resp.usage else 0,
            model=model,
            duration_ms=duration_ms,
        )

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(RETRYABLE),
    )
    async def embed(self, texts: list[str], *, model: str) -> EmbeddingResult:
        start = time.perf_counter()
        kwargs: dict[str, Any] = {"model": model, "input": texts}
        dimensions = settings.openai_embedding_dimensions
        if dimensions is not None:
            kwargs["dimensions"] = dimensions
        resp = await self._client.embeddings.create(**kwargs)
        duration_ms = int((time.perf_counter() - start) * 1000)
        vectors = [d.embedding for d in resp.data]
        if dimensions is not None:
            for idx, vec in enumerate(vectors):
                if len(vec) != dimensions:
                    raise ValueError(
                        f"Embedding {idx}: expected {dimensions} dimensions, got {len(vec)}."
                    )
        return EmbeddingResult(
            vectors=vectors,
            model=model,
            prompt_tokens=resp.usage.prompt_tokens if resp.usage else 0,
            duration_ms=duration_ms,
        )

    async def chat_stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        temperature: float = 0.0,
    ) -> AsyncIterator[str]:
        stream = await self._client.chat.completions.create(
            model=model,
            messages=[m.model_dump() for m in messages],
            temperature=temperature,
            stream=True,
        )
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
