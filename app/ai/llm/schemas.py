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
    org_id: str | None = None
    success: bool = True
    error: str | None = None
