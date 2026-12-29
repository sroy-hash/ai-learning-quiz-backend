"""Compares a typed answer with the accepted ones."""

import re
import unicodedata

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
_QUOTES = dict.fromkeys(map(ord, "\"'`´“”‘’«»"), None)


def normalise(text: str) -> str:
    """Capitals, spaces, quotation marks, a full stop at the end, "the" in front and a hyphen or a space between
    words make no difference. Signs that carry meaning (+ # % = < > [] 3.5 -2) stay."""
    plain = " ".join(unicodedata.normalize("NFKC", text).translate(_DASHES).casefold().split())
    loose = plain.translate(_QUOTES)
    loose = re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", " ", loose)
    loose = re.sub(r"(?<=\w)[.,;:!?]+(?=\s|$)", "", loose)
    loose = " ".join(loose.split())
    loose = re.sub(r"^(?:the|an?) (?=\w)", "", loose)
    return loose or plain
