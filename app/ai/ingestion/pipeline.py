from __future__ import annotations

from app.ai.llm import embed

from .chunking import chunk_pages
from .cleaning import clean_pages
from .parsing import ParsingError, parse_document
from .repository import ChunkRepository, DocumentRepository
from .types import DocumentStatus, EmbeddedChunk, IngestResult

_EMBED_BATCH_SIZE = 64


async def ingest_document(
    document_id: str,
    *,
    doc_repo: DocumentRepository,
    chunk_repo: ChunkRepository,
    chunk_tokens: int,
    chunk_overlap: int,
) -> IngestResult:
    """
    The entry point the Worker calls for an ingest job (matches the guide's
    interface table: Ingest(document_id) -> chunk_count | error).

    chunk_tokens / chunk_overlap are passed in explicitly (from
    app.ai.llm.config.settings, normally) rather than imported directly
    here, so this function stays easy to unit-test with different values
    without touching global settings.
    """
    await doc_repo.set_document_status(document_id, DocumentStatus.PROCESSING)

    try:
        document = await doc_repo.get_document_for_ingestion(document_id)

        pages = parse_document(document.file_path)
        cleaned = clean_pages(pages)
        chunks = chunk_pages(
            document_id,
            cleaned,
            chunk_tokens=chunk_tokens,
            chunk_overlap=chunk_overlap,
        )

        if not chunks:
            raise ParsingError("Parsing succeeded but produced no chunks (empty document).")

        embedded = await _embed_chunks(chunks, caller="ingestion", org_id=document.org_id)

        await chunk_repo.delete_chunks_for_document(document_id)
        await chunk_repo.insert_chunks(embedded)

        await doc_repo.set_document_status(document_id, DocumentStatus.READY)
        return IngestResult(
            document_id=document_id,
            status=DocumentStatus.READY,
            chunk_count=len(embedded),
        )

    except ParsingError as exc:
        # Not retried: the file itself is the problem, not a transient one.
        message = str(exc)
        await doc_repo.set_document_status(
            document_id, DocumentStatus.FAILED, error_message=message
        )
        return IngestResult(document_id=document_id, status=DocumentStatus.FAILED, error_message=message)

    except Exception as exc:
        # Anything else (e.g. embed() exhausted its own retries and still
        # failed) — fail cleanly rather than leaving the document stuck on
        # "processing" forever.
        message = f"Ingestion failed: {exc}"
        await doc_repo.set_document_status(
            document_id, DocumentStatus.FAILED, error_message=message
        )
        return IngestResult(document_id=document_id, status=DocumentStatus.FAILED, error_message=message)


async def _embed_chunks(chunks, *, caller: str, org_id: str) -> list[EmbeddedChunk]:
    embedded: list[EmbeddedChunk] = []
    for batch_start in range(0, len(chunks), _EMBED_BATCH_SIZE):
        batch = chunks[batch_start : batch_start + _EMBED_BATCH_SIZE]
        result = await embed([c.text for c in batch], caller=caller, org_id=org_id)
        if len(result.vectors) != len(batch):
            raise ValueError(
                f"Embedding count mismatch: expected {len(batch)}, got {len(result.vectors)}."
            )
        for chunk, vector in zip(batch, result.vectors):
            embedded.append(EmbeddedChunk(**chunk.model_dump(), embedding=vector))
    return embedded
