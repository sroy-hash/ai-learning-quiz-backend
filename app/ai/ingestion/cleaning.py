from __future__ import annotations

import re
from collections import Counter

from .types import RawPage

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"
)


def clean_pages(pages: list[RawPage]) -> list[RawPage]:
    """
    Clean each page's text. Repeated-header/footer detection looks across
    ALL pages of the document first (a header only reveals itself as a
    header by repeating), then the rest of the cleaning runs per page.
    """
    repeated_lines = _find_repeated_lines(pages)

    cleaned: list[RawPage] = []
    for page in pages:
        text = page.text
        text = _strip_repeated_lines(text, repeated_lines)
        text = _join_broken_lines(text)
        text = _collapse_blank_lines(text)
        text = _mask_personal_data(text)
        cleaned.append(RawPage(page_number=page.page_number, text=text))
    return cleaned


def _find_repeated_lines(pages: list[RawPage]) -> set[str]:
    """
    A line that appears on most pages is almost certainly a running header
    or footer (a page number, a document title repeated at the top, etc.)
    rather than real content, which wouldn't repeat verbatim page to page.
    """
    if len(pages) < 3:
        # Too few pages for "repeats across most pages" to mean anything.
        return set()

    counts: Counter[str] = Counter()
    for page in pages:
        # A line can only count once per page, even if it appears twice.
        lines = {line.strip() for line in page.text.splitlines() if line.strip()}
        counts.update(lines)

    threshold = len(pages) * 0.6
    return {line for line, n in counts.items() if n >= threshold and len(line) < 100}


def _strip_repeated_lines(text: str, repeated_lines: set[str]) -> str:
    if not repeated_lines:
        return text
    kept = [line for line in text.splitlines() if line.strip() not in repeated_lines]
    return "\n".join(kept)


def _join_broken_lines(text: str) -> str:
    """
    PDF/DOCX extraction often breaks lines mid-sentence (following the
    original layout, not the prose). Join a line into the next one unless
    it already ends with sentence-ending punctuation, or the next line
    looks like a new paragraph/heading (starts blank, or starts with a
    capital after a blank line).
    """
    lines = text.split("\n")
    joined: list[str] = []
    buffer = ""

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if buffer:
                joined.append(buffer)
                buffer = ""
            joined.append("")  # preserve the paragraph break
            continue

        if buffer:
            buffer = f"{buffer} {stripped}"
        else:
            buffer = stripped

        if re.search(r"[.!?:]$", buffer):
            joined.append(buffer)
            buffer = ""

    if buffer:
        joined.append(buffer)

    return "\n".join(joined)


def _collapse_blank_lines(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _mask_personal_data(text: str) -> str:
    text = _EMAIL_RE.sub("[EMAIL]", text)
    text = _PHONE_RE.sub("[PHONE]", text)
    return text
