from app.services.chunking_service import (
    DEFAULT_CHUNK_SIZE,
    DEFAULT_OVERLAP,
    build_chunks_with_metadata,
)
from app.services.document_processor import extract_text_with_metadata


def process_document_with_metadata(
    file_content: bytes,
    file_type: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> dict:
    """Extract text, read optional page count, and split text into chunks."""
    extracted_text, page_count = extract_text_with_metadata(
        file_content=file_content,
        file_type=file_type,
    )

    if not extracted_text or not extracted_text.strip():
        raise ValueError("No text could be extracted from the document.")

    chunk_records = build_chunks_with_metadata(
        text=extracted_text,
        chunk_size=chunk_size,
        overlap=overlap,
    )

    if len(chunk_records) == 0:
        raise ValueError("Document processing produced no chunks.")

    return {
        "extracted_text": extracted_text,
        "page_count": page_count,
        "chunks": chunk_records,
        "chunk_count": len(chunk_records),
    }


def process_document(
    file_content: bytes,
    file_type: str,
) -> list[str]:
    """Extract text from a document and return a list of plain text chunks."""
    result = process_document_with_metadata(
        file_content=file_content,
        file_type=file_type,
    )

    chunks = []
    for record in result["chunks"]:
        chunks.append(record["content"])

    return chunks
