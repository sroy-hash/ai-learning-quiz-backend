from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator

import httpx
from ollama import AsyncClient, ResponseError
from pydantic import BaseModel
from tenacity import (
    retry,
    retry_if_exception,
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

logger = logging.getLogger(__name__)

_RETRYABLE_HTTP_ERRORS = (
    httpx.ConnectError,
    httpx.ReadTimeout,
    httpx.ConnectTimeout,
    httpx.RemoteProtocolError,
)
_RETRYABLE_STATUS_CODES = frozenset({500, 502, 503, 504})
_RETRYABLE_MESSAGE_MARKERS = (
    "unexpected eof",
    "connection reset",
    "runner process has terminated",
    "server busy",
)


def _is_retryable_ollama_error(exc: BaseException) -> bool:
    """Retry only transient transport/server failures; never retry 4xx or schema errors."""
    if isinstance(exc, _RETRYABLE_HTTP_ERRORS):
        return True
    if isinstance(exc, ResponseError):
        if getattr(exc, "status_code", None) in _RETRYABLE_STATUS_CODES:
            return True
        msg = str(exc).lower()
        return any(marker in msg for marker in _RETRYABLE_MESSAGE_MARKERS)
    return False


def _log_retry(retry_state) -> None:
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    status = getattr(exc, "status_code", None)
    logger.warning(
        "ollama_transient_retry attempt=%d error=%s status=%s",
        retry_state.attempt_number,
        type(exc).__name__,
        status,
    )


class OllamaAdapter(LLMAdapter):

    name = "ollama"

    def __init__(self) -> None:
        self._client = AsyncClient(
            host=settings.ollama_host,
            timeout=settings.request_timeout_seconds,
        )

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=2, max=10),
        retry=retry_if_exception(_is_retryable_ollama_error),
        before_sleep=_log_retry,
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

        options: dict = {"temperature": temperature}

        if settings.ollama_num_predict > 0:
            options["num_predict"] = settings.ollama_num_predict
        if settings.ollama_num_ctx is not None:
            options["num_ctx"] = settings.ollama_num_ctx

        kwargs: dict = {
            "model": model,
            "messages": [m.model_dump() for m in messages],
            "options": options,
        }
        if settings.ollama_keep_alive is not None:
            kwargs["keep_alive"] = settings.ollama_keep_alive

        if response_model is not None:
            kwargs["format"] = response_model.model_json_schema()

        resp = await self._client.chat(**kwargs)

        duration_ms = int((time.perf_counter() - start) * 1000)

        text = resp["message"]["content"]
        done_reason = resp.get("done_reason")

        parsed = None

        if response_model is not None:
            if done_reason == "length":
                raise StructuredOutputError(
                    f"Ollama structured output truncated at token limit "
                    f"(done_reason='length', eval_count={resp.get('eval_count', 0)}, "
                    f"num_predict={settings.ollama_num_predict}).",
                    code="structured_output_truncated",
                )

            try:
                payload = json.loads(text)

            except json.JSONDecodeError as exc:
                raise StructuredOutputError(
                    f"Ollama returned invalid JSON for {response_model.__name__}.",
                    code="structured_output_invalid_json",
                ) from exc

            parsed = response_model.model_validate(payload)

        return ChatResult(
            text=text,
            raw=dict(resp),
            parsed=parsed,
            prompt_tokens=resp.get("prompt_eval_count", 0),
            completion_tokens=resp.get("eval_count", 0),
            model=model,
            duration_ms=duration_ms,
        )

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=2, max=10),
        retry=retry_if_exception(_is_retryable_ollama_error),
        before_sleep=_log_retry,
    )
    async def embed(
        self,
        texts: list[str],
        *,
        model: str,
    ) -> EmbeddingResult:

        start = time.perf_counter()

        kwargs: dict = {
            "model": model,
            "input": texts,
        }
        if settings.ollama_embed_keep_alive is not None:
            kwargs["keep_alive"] = settings.ollama_embed_keep_alive

        dimensions = settings.ollama_embedding_dimensions

        if dimensions is not None:
            kwargs["dimensions"] = dimensions

        resp = await self._client.embed(**kwargs)

        vectors = resp["embeddings"]

        if dimensions is not None:

            if len(vectors) != len(texts):
                raise ValueError(
                    f"Expected {len(texts)} embeddings, "
                    f"received {len(vectors)}"
                )

            for index, vector in enumerate(vectors):
                if len(vector) != dimensions:
                    raise ValueError(
                        f"Embedding {index}: expected {dimensions} dimensions, "
                        f"received {len(vector)}"
                    )

        duration_ms = int((time.perf_counter() - start) * 1000)

        return EmbeddingResult(
            vectors=vectors,
            model=model,
            prompt_tokens=resp.get("prompt_eval_count", 0),
            duration_ms=duration_ms,
        )

    async def chat_stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        temperature: float = 0.0,
    ) -> AsyncIterator[str]:

        options: dict = {"temperature": temperature}

        if settings.ollama_num_predict > 0:
            options["num_predict"] = settings.ollama_num_predict

        stream = await self._client.chat(
            model=model,
            messages=[m.model_dump() for m in messages],
            options=options,
            stream=True,
        )

        async for part in stream:
            content = (part.get("message") or {}).get("content", "")

            if content:
                yield content