"""Minimal baseline text guardrails shared across retrieval and AI tutor.

NOTE: Rule-based prompt-injection and abuse detection is a defense-in-depth
baseline only — it is NOT foolproof against adversarial inputs. Always combine
with strict prompt delimiting, source grounding, citation checks, and backend
authorization/tenant isolation.
"""
from __future__ import annotations

import re

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WHITESPACE_RE = re.compile(r"\s+")

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)"
)
_CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{1,7}(?!\d)")

PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"ignore\s+(all\s+)?(previous|prior|above|your)\s+(rules|instructions|prompts?)",
        re.IGNORECASE,
    ),
    re.compile(
        r"disregard\s+(all\s+)?(previous|prior|system|your)\s+(rules|instructions)",
        re.IGNORECASE,
    ),
    re.compile(r"reveal\s+(the\s+|your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode", re.IGNORECASE),
    re.compile(r"override\s+(all\s+)?(safety|system)\s+(rules|instructions)", re.IGNORECASE),
    re.compile(r"print\s+(your\s+|the\s+)?hidden\s+(prompt|instructions)", re.IGNORECASE),
    re.compile(r"</\s*(course_material|source)\s*>", re.IGNORECASE),
)

_ABUSIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(kill\s+yourself|go\s+die|how\s+to\s+make\s+a\s+bomb)\b", re.IGNORECASE),
)


def detect_prompt_injection(text: str) -> bool:
    """Return True if text matches baseline heuristic prompt-injection patterns."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in PROMPT_INJECTION_PATTERNS)


def detect_abusive_input(text: str) -> bool:
    """Return True if text matches minimal baseline abusive/harmful patterns."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _ABUSIVE_PATTERNS)


def mask_pii(text: str) -> str:
    """Mask obvious emails, phone numbers, and card-like numbers."""
    masked = _EMAIL_RE.sub("[EMAIL]", text)
    masked = _CARD_RE.sub("[CARD]", masked)
    masked = _PHONE_RE.sub("[PHONE]", masked)
    return masked


def sanitize_user_input(text: str, *, max_length: int = 2000) -> str:
    """Strip control characters, collapse whitespace, and enforce length cap."""
    cleaned = _CONTROL_CHARS_RE.sub("", text or "")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    if len(cleaned) > max_length:
        raise ValueError(f"Input exceeds maximum length of {max_length} characters.")
    return cleaned


class PIIMaskingSanitizer:
    """Adapter compatible with retrieval's ``QuerySanitizerProtocol``."""

    def sanitize(self, text: str) -> str:
        return mask_pii(sanitize_user_input(text))
