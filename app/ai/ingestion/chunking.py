from __future__ import annotations

import re

from .tokenizer import count_tokens
from .types import Chunk, RawPage

# Splits on sentence-ending punctuation followed by whitespace. Not
# linguistically perfect (abbreviations like "Dr." will cause an early
# split), but good enough to guarantee we never cut off mid-sentence,
# which is the guide's actual requirement — an occasional short sentence
# fragment is a much smaller problem than a chunk that ends mid-word.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


class _Sentence:
    __slots__ = ("text", "page_number", "tokens", "new_line")

    def __init__(self, text: str, page_number: int, new_line: bool) -> None:
        self.text = text
        self.page_number = page_number
        self.tokens = count_tokens(text)
        self.new_line = new_line


def chunk_pages(
    document_id: str,
    pages: list[RawPage],
    *,
    chunk_tokens: int,
    chunk_overlap: int,
) -> list[Chunk]:
    """
    Turn cleaned pages into chunks of ~chunk_tokens, with chunk_overlap
    tokens of sentence-level overlap between consecutive chunks. A chunk
    is built purely from this one document's pages, so it can never cross
    a document boundary — that's automatic, since this function only ever
    sees one document's pages at a time.
    """
    sentences = _split_into_sentences(pages)
    if not sentences:
        return []

    chunks: list[Chunk] = []
    current: list[_Sentence] = []
    current_tokens = 0
    chunk_index = 0

    i = 0
    while i < len(sentences):
        sentence = sentences[i]

        if current and current_tokens + sentence.tokens > chunk_tokens:
            chunks.append(_build_chunk(document_id, current, chunk_index))
            chunk_index += 1
            current, current_tokens = _start_overlap(current, chunk_overlap)
            continue  # re-check the same sentence against the new, shorter buffer

        current.append(sentence)
        current_tokens += sentence.tokens
        i += 1

    if current:
        chunks.append(_build_chunk(document_id, current, chunk_index))

    return chunks


def _split_into_sentences(pages: list[RawPage]) -> list[_Sentence]:
    sentences: list[_Sentence] = []
    for page in pages:
        for paragraph in page.text.split("\n"):
            # The indentation stays: in code it carries the meaning.
            paragraph = paragraph.rstrip()
            if not paragraph:
                continue
            for n, raw in enumerate(_SENTENCE_SPLIT_RE.split(paragraph)):
                if raw.strip():
                    sentences.append(_Sentence(raw, page.page_number, new_line=n == 0))
    return sentences


def _start_overlap(
    current: list[_Sentence], chunk_overlap: int
) -> tuple[list[_Sentence], int]:
    """
    Carry the last few sentences of the just-finished chunk into the next
    one, up to chunk_overlap tokens, so an idea spanning the boundary isn't
    lost from either chunk's context.
    """
    overlap: list[_Sentence] = []
    tokens = 0
    for sentence in reversed(current):
        if tokens + sentence.tokens > chunk_overlap:
            break
        overlap.insert(0, sentence)
        tokens += sentence.tokens
    return overlap, tokens


def _build_chunk(document_id: str, sentences: list[_Sentence], chunk_index: int) -> Chunk:
    text = "".join(("\n" if s.new_line else " ") + s.text for s in sentences)[1:]
    return Chunk(
        document_id=document_id,
        page_number=sentences[0].page_number,
        text=text,
        token_count=count_tokens(text),
        chunk_index=chunk_index,
    )
