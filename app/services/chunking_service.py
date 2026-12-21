DEFAULT_CHUNK_SIZE = 1000
DEFAULT_OVERLAP = 200


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[str]:
    """Split text into overlapping character chunks."""
    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0.")

    if overlap < 0:
        raise ValueError("overlap must be 0 or greater.")

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size.")

    cleaned_text = text.strip()
    chunks = []
    start = 0
    step = chunk_size - overlap

    while start < len(cleaned_text):
        end = start + chunk_size
        piece = cleaned_text[start:end].strip()

        if piece:
            chunks.append(piece)

        if end >= len(cleaned_text):
            break

        start = start + step

    return chunks


def estimate_token_count(text: str) -> int:
    """Give a simple word-based token count estimate (minimum 1 for non-empty text)."""
    words = text.split()
    word_count = len(words)

    if word_count <= 0:
        return 1

    return word_count


def build_chunks_with_metadata(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[dict]:
    """Split text into chunks and attach chunk_index and token_count."""
    text_chunks = chunk_text(
        text=text,
        chunk_size=chunk_size,
        overlap=overlap,
    )

    chunk_records = []

    for index in range(len(text_chunks)):
        content = text_chunks[index]
        record = {
            "chunk_index": index,
            "page_number": None,
            "content": content,
            "token_count": estimate_token_count(content),
        }
        chunk_records.append(record)

    return chunk_records
