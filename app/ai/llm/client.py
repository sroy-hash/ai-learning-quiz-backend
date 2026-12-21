from __future__ import annotations

import time
from collections.abc import AsyncIterator

from pydantic import BaseModel

from .adapters.azure_openai import AzureOpenAIAdapter

from .adapters.ollama import OllamaAdapter

from .adapters.stubs import AnthropicAdapter, OpenAIAdapter

from .base import LLMAdapter

from .config import settings

from .schemas import ChatMessage, ChatResult, EmbeddingResult

from .usage import record_usage

_ADAPTERS: dict[str, type[LLMAdapter]] = {

    "azure_openai": AzureOpenAIAdapter,

    "openai": OpenAIAdapter,

    "anthropic": AnthropicAdapter,

    "ollama": OllamaAdapter,

}

_adapter_instance: LLMAdapter | None = None


def _get_adapter() -> LLMAdapter:

    global _adapter_instance

    if _adapter_instance is None:

        provider = settings.llm_provider

        try:

            adapter_cls = _ADAPTERS[provider]

        except KeyError:

            raise ValueError(

                f"Unknown LLM_PROVIDER={provider!r}. Valid options: {list(_ADAPTERS)}"

            )

        _adapter_instance = adapter_cls()

    return _adapter_instance


def _deployment_for(model: str) -> str:

    """

    Azure OpenAI routes by deployment name, which may differ from the model

    name used elsewhere (prompts, logging, evaluation snapshots). This maps

    the two known model slots to their configured deployments; anything

    else is passed through unchanged (useful for the stub providers).

    """

    if settings.llm_provider != "azure_openai":

        return model

    if model == settings.chat_model and settings.azure_openai_chat_deployment:

        return settings.azure_openai_chat_deployment

    if model == settings.embedding_model and settings.azure_openai_embedding_deployment:

        return settings.azure_openai_embedding_deployment

    return model


async def chat(

    messages: list[ChatMessage],

    *,

    model: str | None = None,

    response_model: type[BaseModel] | None = None,

    temperature: float = 0.0,

    caller: str | None = None,

    org_id: str | None = None,

) -> ChatResult:

    adapter = _get_adapter()

    model = model or settings.chat_model

    try:

        result = await adapter.chat(

            messages,

            model=_deployment_for(model),

            response_model=response_model,

            temperature=temperature,

        )

    except Exception as exc:

        record_usage(

            call_type="chat",

            model=model,

            duration_ms=0,

            caller=caller,

            org_id=org_id,

            success=False,

            error=type(exc).__name__,

        )

        raise

    # Log under the caller-facing model name, not the Azure deployment name,

    # so usage reports read the same regardless of provider.

    record_usage(

        call_type="chat",

        model=model,

        prompt_tokens=result.prompt_tokens,

        completion_tokens=result.completion_tokens,

        duration_ms=result.duration_ms,

        caller=caller,

        org_id=org_id,

    )

    return result


async def chat_stream(
    messages: list[ChatMessage],
    *,
    model: str | None = None,
    temperature: float = 0.0,
    caller: str | None = None,
    org_id: str | None = None,
) -> AsyncIterator[str]:
    """Stream raw text chunks directly from the configured LLM provider.

    NOTE: This yields provider tokens immediately without pre-response
    grounding validation. Callers requiring validated grounded answers should
    continue using ``chat()`` and buffered validation (e.g., ``run_tutor`` /
    ``stream_tutor``).
    """
    adapter = _get_adapter()
    model = model or settings.chat_model
    start = time.perf_counter()
    try:
        async for chunk in adapter.chat_stream(
            messages,
            model=_deployment_for(model),
            temperature=temperature,
        ):
            yield chunk
    except Exception as exc:
        record_usage(
            call_type="chat",
            model=model,
            duration_ms=int((time.perf_counter() - start) * 1000),
            caller=caller,
            org_id=org_id,
            success=False,
            error=type(exc).__name__,
        )
        raise

    record_usage(
        call_type="chat",
        model=model,
        duration_ms=int((time.perf_counter() - start) * 1000),
        caller=caller,
        org_id=org_id,
    )


async def embed(

    texts: list[str],

    *,

    model: str | None = None,

    caller: str | None = None,

    org_id: str | None = None,

) -> EmbeddingResult:

    adapter = _get_adapter()

    model = model or settings.embedding_model

    try:

        result = await adapter.embed(texts, model=_deployment_for(model))

    except Exception as exc:

        record_usage(

            call_type="embedding",

            model=model,

            duration_ms=0,

            caller=caller,

            org_id=org_id,

            success=False,

            error=type(exc).__name__,

        )

        raise

    record_usage(

        call_type="embedding",

        model=model,

        prompt_tokens=result.prompt_tokens,

        duration_ms=result.duration_ms,

        caller=caller,

        org_id=org_id,

    )

    return result
 