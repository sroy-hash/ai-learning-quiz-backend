"""Provider-independent live integration tests (Ollama OR Azure OpenAI).

Uses ``LLM_PROVIDER`` and the shared ``app.ai.llm`` module — zero hard-coded
provider calls. Refuses to fabricate passing results when required provider
configuration is missing.

Examples:
    # Local Ollama
    LLM_PROVIDER=ollama OLLAMA_HOST=http://ai-ollama:11434 \
    CHAT_MODEL=qwen2.5:1.5b EMBEDDING_MODEL=nomic-embed-text \
    python -u -m tests.ai.integration.live_provider_smoke

    # Azure OpenAI
    LLM_PROVIDER=azure_openai CHAT_MODEL=gpt-4o-mini \
    EMBEDDING_MODEL=text-embedding-3-small \
    AZURE_OPENAI_ENDPOINT=... AZURE_OPENAI_API_KEY=... \
    AZURE_OPENAI_CHAT_DEPLOYMENT=... AZURE_OPENAI_EMBEDDING_DEPLOYMENT=... \
    python -u -m tests.ai.integration.live_provider_smoke
"""
from __future__ import annotations

import asyncio
import sys

import httpx

from app.ai.llm.config import settings
from tests.ai.integration import live_ollama_smoke


def _preflight_check() -> tuple[bool, str]:
    provider = settings.llm_provider
    if provider == "ollama":
        try:
            resp = httpx.get(f"{settings.ollama_host.rstrip('/')}/api/tags", timeout=5.0)
            resp.raise_for_status()
            available = {m["name"] for m in resp.json().get("models", [])}
        except Exception as exc:
            return False, f"Ollama unreachable at {settings.ollama_host}: {type(exc).__name__}: {exc}"

        missing = [
            m
            for m in (settings.chat_model, settings.embedding_model)
            if m not in available and f"{m}:latest" not in available
        ]
        if missing:
            return False, f"Ollama models not installed: {missing}. Available: {sorted(available)}"
        return True, f"Ollama ready ({settings.chat_model}, {settings.embedding_model})"

    if provider == "azure_openai":
        missing_vars = []
        if not settings.azure_openai_endpoint:
            missing_vars.append("AZURE_OPENAI_ENDPOINT")
        if not settings.azure_openai_api_key:
            missing_vars.append("AZURE_OPENAI_API_KEY")
        if not settings.azure_openai_chat_deployment:
            missing_vars.append("AZURE_OPENAI_CHAT_DEPLOYMENT")
        if not settings.azure_openai_embedding_deployment:
            missing_vars.append("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
        if missing_vars:
            return False, f"Azure OpenAI not configured; missing env vars: {missing_vars}"
        return True, f"Azure OpenAI configured (endpoint={settings.azure_openai_endpoint})"

    return False, f"Unsupported LLM_PROVIDER={provider!r} for live integration smoke test."


def main() -> int:
    ok, message = _preflight_check()
    if not ok:
        print(f"[BLOCKED] Preflight failed: {message}", flush=True)
        return 2
    print(f"[OK] Preflight passed: {message}", flush=True)
    # Delegates to the shared runner which calls the normal generate_quiz() entry
    # point (semantic validation ON by default for QuizLLMAdapter).
    return asyncio.run(live_ollama_smoke.main())


if __name__ == "__main__":
    raise SystemExit(main())
