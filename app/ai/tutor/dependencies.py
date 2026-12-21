"""Wiring between the tutor and the shared llm module (AI2).

The tutor only knows one small thing about a language model: a function that
takes chat messages and returns the answer text (AnswerLLM). This file builds
that function from the shared llm module owned by AI1.

The shared module is imported lazily, inside the function, so the tutor and
its tests still import and run when app.ai.llm is not available (for example
in CI, which never calls a real model).
"""
from typing import Any, Awaitable, Callable, Dict, List, Tuple

# Plain chat messages in, answer text out.
AnswerLLM = Callable[[List[Dict[str, str]]], Awaitable[str]]


class LLMUnavailableError(Exception):
    """The language model could not give a usable answer.

    The backend maps this to 502 llm_unavailable. The message never contains
    the provider's error text, which could include request details.
    """


def _load_real_llm() -> Tuple[Any, Any]:
    """Import the shared llm module only when a call is actually made."""
    from app.ai.llm import ChatMessage, chat

    return chat, ChatMessage


def make_llm(
    org_id: str,
    *,
    caller: str = "tutor",
    temperature: float = 0.0,
    loader: Callable[[], Tuple[Any, Any]] = _load_real_llm,
) -> AnswerLLM:
    """Build the function the tutor uses to call the language model.

    org_id and caller are passed on every call so the llm module can log
    usage per organisation. Temperature 0 keeps answers stable and grounded.
    """

    async def call(messages: List[Dict[str, str]]) -> str:
        chat, chat_message = loader()
        try:
            result = await chat(
                [chat_message(role=m["role"], content=m["content"]) for m in messages],
                temperature=temperature,
                caller=caller,
                org_id=org_id,
            )
        except Exception as exc:
            raise LLMUnavailableError(
                "The language model call failed (%s)." % type(exc).__name__
            ) from exc

        text = (result.text or "").strip()
        if not text:
            raise LLMUnavailableError("The language model returned an empty answer.")
        return text

    return call