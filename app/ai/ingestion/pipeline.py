from __future__ import annotations

import asyncio
from typing import Protocol

from app.ai.errors import explain, is_temporary
from app.ai.guardrails.text import blank_quoted_examples, detect_prompt_injection
from app.ai.llm import embed

from .chunking import chunk_pages
from .cleaning import clean_pages
from .parsing import ParsingError, parse_document
from .repository import ChunkRepository, DocumentRepository
from .types import Chunk, DocumentStatus, EmbeddedChunk, IngestResult

_EMBED_BATCH_SIZE = 64


class UploadInjectionClassifierProtocol(Protocol):
    """Optional small-model classifier for upload-time prompt-injection checks."""

    async def is_suspicious(self, chunk_text: str, *, course_id: str) -> bool: ...


async def _scan_chunks_for_injection(
    chunks: list[Chunk],
    *,
    course_id: str,
    classifier: UploadInjectionClassifierProtocol | None = None,
) -> tuple[list[Chunk], int, list[str]]:
    """Run deterministic rules + optional small-model check on every chunk."""
    chunks = [chunk.model_copy(update={"text": blank_quoted_examples(chunk.text)}) for chunk in chunks]
    scanned: list[Chunk] = []
    flagged_count = 0
    warnings: list[str] = []

    async def check(chunk: Chunk) -> bool:
        if detect_prompt_injection(chunk.text):
            return True
        return classifier is not None and await classifier.is_suspicious(chunk.text, course_id=course_id)

    verdicts = await asyncio.gather(*(check(chunk) for chunk in chunks))
    for chunk, suspicious in zip(chunks, verdicts, strict=True):
        flags = list(chunk.guardrail_flags)
        if suspicious:
            if "prompt_injection_detected" not in flags:
                flags.append("prompt_injection_detected")
            flagged_count += 1
        scanned.append(chunk.model_copy(update={"guardrail_flags": flags}))

    if flagged_count:
        warnings.append(
            f"Warning: {flagged_count} of {len(chunks)} parts of this file contain text that tries to give the AI "
            "instructions. Those parts are not used. Please check the file."
        )
    return scanned, flagged_count, warnings


async def ingest_document(
    document_id: str,
    *,
    doc_repo: DocumentRepository,
    chunk_repo: ChunkRepository,
    chunk_tokens: int,
    chunk_overlap: int,
    injection_classifier: UploadInjectionClassifierProtocol | None = None,
) -> IngestResult:
    """
    The entry point the Worker calls for an ingest job (matches the guide's
    interface table: Ingest(document_id) -> chunk_count | error).

    Runs parsing, cleaning (including PII masking), sentence-aware chunking,
    upload-time prompt-injection scanning, batched embeddings, and idempotent
    delete-then-insert storage.
    """
    await doc_repo.set_document_status(document_id, DocumentStatus.PROCESSING)

    try:
        document = await doc_repo.get_document_for_ingestion(document_id)

        pages = parse_document(document.file_path)
        cleaned = clean_pages(pages, keep_lines=document.file_path.lower().endswith((".md", ".txt")))
        chunks = chunk_pages(
            document_id,
            cleaned,
            chunk_tokens=chunk_tokens,
            chunk_overlap=chunk_overlap,
        )

        if not chunks:
            raise ParsingError("Parsing succeeded but produced no chunks (empty document).")

        chunks, flagged_count, warnings = await _scan_chunks_for_injection(
            chunks,
            course_id=document.course_id,
            classifier=injection_classifier,
        )

        embedded = await _embed_chunks(chunks, caller="ingestion", course_id=document.course_id)

        await chunk_repo.delete_chunks_for_document(document_id)
        await chunk_repo.insert_chunks(embedded)

        await doc_repo.set_document_status(
            document_id, DocumentStatus.READY, error_message=" ".join(warnings) or None
        )
        return IngestResult(
            document_id=document_id,
            status=DocumentStatus.READY,
            chunk_count=len(embedded),
            flagged_chunk_count=flagged_count,
            warnings=warnings,
        )

    except ParsingError as exc:
        message = str(exc)
        await doc_repo.set_document_status(
            document_id, DocumentStatus.FAILED, error_message=message
        )
        return IngestResult(
            document_id=document_id,
            status=DocumentStatus.FAILED,
            error_message=message,
        )

    except ValueError as exc:
        message = f"Ingestion failed: {exc}"
        await doc_repo.set_document_status(
            document_id, DocumentStatus.FAILED, error_message=message
        )
        return IngestResult(
            document_id=document_id,
            status=DocumentStatus.FAILED,
            error_message=message,
        )

    except Exception as exc:
        if is_temporary(exc):
            raise  # the worker tries again; the document stays "processing" until its last try
        message = explain(exc) or f"Ingestion failed ({type(exc).__name__})."
        await doc_repo.set_document_status(
            document_id, DocumentStatus.FAILED, error_message=message
        )
        return IngestResult(
            document_id=document_id,
            status=DocumentStatus.FAILED,
            error_message=message,
        )


async def _embed_chunks(chunks, *, caller: str, course_id: str) -> list[EmbeddedChunk]:
    embedded: list[EmbeddedChunk] = []
    for batch_start in range(0, len(chunks), _EMBED_BATCH_SIZE):
        batch = chunks[batch_start : batch_start + _EMBED_BATCH_SIZE]
        result = await embed([c.text for c in batch], caller=caller, course_id=course_id)
        if len(result.vectors) != len(batch):
            raise ValueError(
                f"Embedding count mismatch: expected {len(batch)}, got {len(result.vectors)}."
            )
        for chunk, vector in zip(batch, result.vectors, strict=True):
            embedded.append(EmbeddedChunk(**chunk.model_dump(), embedding=vector))
    return embedded
