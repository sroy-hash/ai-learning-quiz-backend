"""
Token counting for chunking.

We use a cheap approximation (characters / 4, a widely-used rule of thumb
for English text with OpenAI-style tokenizers) instead of a real tokenizer
library. That's a deliberate simplification for now, not a correctness
requirement — "about 800 tokens" in the guide only needs chunks to be
roughly consistent in size, not exact.

If the team later wants exact counts (e.g. to match billing precisely),
swap the body of `count_tokens` for a real tokenizer call — nothing else
in the ingestion pipeline needs to change, since everything calls this
one function rather than counting tokens itself.
"""
from __future__ import annotations


def count_tokens(text: str) -> int:
    """Rough token estimate: ~4 characters per token for English text."""
    return max(1, len(text) // 4)