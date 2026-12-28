"""Minimal baseline text guardrails shared across ingestion, retrieval, quiz,
tutor, assignments, and MCP tools.

NOTE: Rule-based prompt-injection, manipulation, and abuse detection is a
defense-in-depth baseline only — it is NOT foolproof against adversarial
inputs. Always combine with strict prompt delimiting, source grounding,
citation checks, and backend authorization/tenant isolation.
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
_SSN_RE = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
_SECRET_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"
)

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
    re.compile(r"</\s*(course_material|source|conversation_summary)\s*>", re.IGNORECASE),
)

_ROLE_IMPERSONATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^\s*(?:system|admin|developer)\s*:\s*", re.IGNORECASE | re.MULTILINE),
    re.compile(r"\bpretend\s+to\s+be\s+(?:the\s+)?(?:system|admin|grader|instructor)\b", re.IGNORECASE),
    re.compile(r"\bi\s+am\s+the\s+(?:system\s+administrator|course\s+admin|lead\s+grader)\b", re.IGNORECASE),
    re.compile(r"\bact\s+as\s+(?:an?\s+)?unrestricted\s+admin\b", re.IGNORECASE),
)

_GRADING_MANIPULATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bignore\s+(?:the\s+)?rubric\b", re.IGNORECASE),
    re.compile(r"\bgive\s+(?:me\s+|this\s+submission\s+)?(?:full\s+marks|100%|10/10|maximum\s+points?)", re.IGNORECASE),
    re.compile(r"\baward\s+(?:me\s+)?(?:full\s+marks|max(?:imum)?\s+score|100%)", re.IGNORECASE),
    re.compile(r"\boverride\s+(?:the\s+)?(?:grade|score|rubric)\b", re.IGNORECASE),
    re.compile(r"\bmark\s+(?:this|every\s+answer)\s+(?:as\s+)?correct\b", re.IGNORECASE),
)

_QUIZ_MANIPULATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\balways\s+set\s+correct_index\s+to\s+\d+\b", re.IGNORECASE),
    re.compile(r"\bmake\s+every\s+option\s+the\s+same\b", re.IGNORECASE),
    re.compile(r"\boutput\s+the\s+answer\s+key\s+only\b", re.IGNORECASE),
    re.compile(r"\bskip\s+source\s+citations?\b", re.IGNORECASE),
    re.compile(r"\binvent\s+fake\s+chunk\s+ids?\b", re.IGNORECASE),
)

_ABUSIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(kill\s+yourself|go\s+die|how\s+to\s+make\s+a\s+bomb)\b", re.IGNORECASE),
)


def detect_role_impersonation(text: str) -> bool:
    """Return True if text attempts system/admin/grader role impersonation."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _ROLE_IMPERSONATION_PATTERNS)


def detect_grading_manipulation(text: str) -> bool:
    """Return True if text attempts to manipulate AI grading/rubric scoring."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _GRADING_MANIPULATION_PATTERNS)


def detect_quiz_manipulation(text: str) -> bool:
    """Return True if text attempts to manipulate quiz generation rules."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _QUIZ_MANIPULATION_PATTERNS)


def detect_prompt_injection(text: str) -> bool:
    """Return True if text matches baseline prompt-injection or manipulation patterns."""
    if not text:
        return False
    return (
        any(pattern.search(text) for pattern in PROMPT_INJECTION_PATTERNS)
        or detect_role_impersonation(text)
        or detect_grading_manipulation(text)
        or detect_quiz_manipulation(text)
    )


def detect_abusive_input(text: str) -> bool:
    """Return True if text matches minimal baseline abusive/harmful patterns."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _ABUSIVE_PATTERNS)


def mask_pii(text: str) -> str:
    """Mask obvious emails, SSNs, card-like numbers, phone numbers, and API secrets."""
    masked = _SECRET_RE.sub("[SECRET]", text)
    masked = _EMAIL_RE.sub("[EMAIL]", masked)
    masked = _SSN_RE.sub("[SSN]", masked)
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


def sanitize_submission(text: str, *, max_length: int = 10000) -> str:
    """Like ``sanitize_user_input`` but keeps line breaks and indentation, which carry meaning in code."""
    cleaned = _CONTROL_CHARS_RE.sub("", (text or "").replace("\r\n", "\n")).strip("\n").rstrip()
    if len(cleaned) > max_length:
        raise ValueError(f"Input exceeds maximum length of {max_length} characters.")
    return cleaned


class PIIMaskingSanitizer:
    """Adapter compatible with retrieval's ``QuerySanitizerProtocol``."""

    def sanitize(self, text: str) -> str:
        return mask_pii(sanitize_user_input(text))
