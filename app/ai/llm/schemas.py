from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatResult(BaseModel):
    text: str
    raw: dict[str, Any] = Field(default_factory=dict)
    parsed: Any | None = None  # a validated instance of the caller's response_model
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str
    duration_ms: int


class EmbeddingResult(BaseModel):
    vectors: list[list[float]]
    model: str
    prompt_tokens: int = 0
    duration_ms: int


class UsageRecord(BaseModel):
    """One row of what the guide calls 'every call logs usage'."""

    timestamp: datetime
    call_type: Literal["chat", "embedding"]
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    duration_ms: int
    caller: str | None = None
    course_id: str | None = None
    success: bool = True
    error: str | None = None


class StructuredOutputError(ValueError):
    """Raised when an LLM provider returns truncated, missing, or invalid JSON."""

    def __init__(self, message: str, *, code: str = "invalid_structured_output") -> None:
        super().__init__(message)
        self.code = code
