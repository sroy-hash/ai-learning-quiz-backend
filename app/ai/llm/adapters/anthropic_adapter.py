"""Anthropic Messages API adapter using ``httpx.AsyncClient``.

Anthropic does not provide an embeddings API, so ``embed()`` raises a clear
``NotImplementedError`` rather than fabricating vectors. Configure
``EMBEDDING_PROVIDER`` (e.g. ``azure_openai``, ``openai``, or ``ollama``) when
using Anthropic for chat/judge calls.
"""
from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator

import httpx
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

RETRYABLE = (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout)


class AnthropicAdapter(LLMAdapter):
    """Adapter for Anthropic's official ``POST /v1/messages`` API."""

    name = "anthropic"

    def __init__(self) -> None:
        self._base_url = settings.anthropic_base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=settings.request_timeout_seconds,
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": settings.anthropic_api_version,
                "content-type": "application/json",
            },
        )

    def _split_messages(
        self,
        messages: list[ChatMessage],
        *,
        response_model: type[BaseModel] | None = None,
    ) -> tuple[str, list[dict[str, str]]]:
        system_parts: list[str] = []
        convo: list[dict[str, str]] = []
        for msg in messages:
            if msg.role == "system":
                system_parts.append(msg.content)
            else:
                convo.append({"role": msg.role, "content": msg.content})

        if response_model is not None:
            system_parts.append(
                "Respond with a single JSON object only, no markdown fences or prose, "
                f"matching this schema: {response_model.model_json_schema()}"
            )
        return "\n\n".join(system_parts), convo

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
        system_text, convo = self._split_messages(messages, response_model=response_model)
        body: dict = {
            "model": model,
            "max_tokens": settings.anthropic_max_tokens,
            "temperature": temperature,
            "messages": convo,
        }
        if system_text:
            body["system"] = system_text

        resp = await self._client.post("/v1/messages", json=body)
        if resp.status_code == 429:
            raise httpx.ReadTimeout("Anthropic rate limit exceeded (HTTP 429).")
        resp.raise_for_status()
        data = resp.json()
        duration_ms = int((time.perf_counter() - start) * 1000)

        blocks = data.get("content") or []
        text = "".join(
            b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"
        )
        stop_reason = data.get("stop_reason")
        parsed = None

        if response_model is not None:
            if stop_reason == "max_tokens":
                raise StructuredOutputError(
                    f"Anthropic structured output truncated at token limit "
                    f"(stop_reason='max_tokens', model={model!r}).",
                    code="structured_output_truncated",
                )
            try:
                payload = json.loads(text)
            except json.JSONDecodeError as exc:
                raise StructuredOutputError(
                    f"Anthropic returned invalid JSON for {response_model.__name__}.",
                    code="structured_output_invalid_json",
                ) from exc
            parsed = response_model.model_validate(payload)

        usage = data.get("usage") or {}
        return ChatResult(
            text=text,
            raw=data,
            parsed=parsed,
            prompt_tokens=int(usage.get("input_tokens", 0)),
            completion_tokens=int(usage.get("output_tokens", 0)),
            model=model,
            duration_ms=duration_ms,
        )

    async def embed(self, texts: list[str], *, model: str) -> EmbeddingResult:
        raise NotImplementedError(
            "Anthropic does not provide an embeddings API. Configure "
            "EMBEDDING_PROVIDER to a supported provider (azure_openai, openai, or ollama)."
        )

    async def chat_stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        temperature: float = 0.0,
    ) -> AsyncIterator[str]:
        system_text, convo = self._split_messages(messages)
        body: dict = {
            "model": model,
            "max_tokens": settings.anthropic_max_tokens,
            "temperature": temperature,
            "messages": convo,
            "stream": True,
        }
        if system_text:
            body["system"] = system_text

        async with self._client.stream("POST", "/v1/messages", json=body) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                payload_raw = line[5:].strip()
                if not payload_raw or payload_raw == "[DONE]":
                    continue
                try:
                    event = json.loads(payload_raw)
                except json.JSONDecodeError:
                    continue
                if event.get("type") == "content_block_delta":
                    delta = event.get("delta") or {}
                    if delta.get("type") == "text_delta" and delta.get("text"):
                        yield delta["text"]
