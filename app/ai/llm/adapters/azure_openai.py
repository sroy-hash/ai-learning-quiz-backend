from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator

from openai import AsyncAzureOpenAI
from pydantic import BaseModel

from ..base import LLMAdapter
from ..config import settings
from ..retrying import retry_temporary
from ..schemas import (
    ChatMessage,
    ChatResult,
    EmbeddingResult,
    StructuredOutputError,
)


class AzureOpenAIAdapter(LLMAdapter):

    name = "azure_openai"

    def __init__(self) -> None:

        self._client = AsyncAzureOpenAI(

            api_key=settings.azure_openai_api_key,

            api_version=settings.azure_openai_api_version,

            azure_endpoint=settings.azure_openai_endpoint,

            timeout=settings.request_timeout_seconds,

            max_retries=0,  # retry_temporary does it

        )

    @retry_temporary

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

            # NOTE: for Azure, `model` here must be the *deployment name*,

            # not the underlying model name — see azure_openai_chat_deployment.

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
                    f"Azure OpenAI structured output truncated at token limit "
                    f"(finish_reason='length', model={model!r}).",
                    code="structured_output_truncated",
                )
            try:
                payload = json.loads(choice_text)
            except json.JSONDecodeError as exc:
                raise StructuredOutputError(
                    f"Azure OpenAI returned invalid JSON for {response_model.__name__}.",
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

    @retry_temporary

    async def embed(self, texts: list[str], *, model: str) -> EmbeddingResult:

        start = time.perf_counter()

        size = {"dimensions": settings.embedding_dimensions} if settings.embedding_dimensions else {}
        resp = await self._client.embeddings.create(model=model, input=texts, **size)

        duration_ms = int((time.perf_counter() - start) * 1000)

        vectors = [d.embedding for d in resp.data]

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
 