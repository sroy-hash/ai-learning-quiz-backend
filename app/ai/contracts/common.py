"""Shared boundary helpers for the AI layer.

These utilities standardize explicit UUID conversion and embedding dimension
checks across modules that use UUIDs (retrieval, quiz) and strings (ingestion,
LLM usage logging, tutor).
"""
from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID


def parse_uuid(value: UUID | str, *, field_name: str = "id") -> UUID:
    """Validate and convert a UUID or UUID string into a ``UUID``."""
    if isinstance(value, UUID):
        return value
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid {field_name}: expected a non-empty UUID string.")
    try:
        return UUID(value.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid {field_name}: {value!r} is not a valid UUID.") from exc


def to_uuid_str(value: UUID | str, *, field_name: str = "id") -> str:
    """Validate a UUID or UUID string and return its canonical string form."""
    return str(parse_uuid(value, field_name=field_name))


def validate_embedding_dimensions(
    vectors: Sequence[Sequence[float]],
    *,
    expected_dim: int | None = None,
) -> int:
    """Ensure all embedding vectors are non-empty and share the same dimension.

    Never pads or truncates mismatched vectors — raises ``ValueError`` instead.
    Returns the validated dimension (or ``expected_dim or 0`` if ``vectors`` is empty).
    """
    if not vectors:
        return expected_dim or 0

    dim = expected_dim if expected_dim is not None else len(vectors[0])
    if dim <= 0:
        raise ValueError("Embedding vectors must not be empty.")

    for idx, vec in enumerate(vectors):
        if len(vec) != dim:
            raise ValueError(
                f"Embedding dimension mismatch at index {idx}: "
                f"expected {dim}, got {len(vec)}."
            )
    return dim
