"""Reproducible benchmark for ingesting a synthetic 50-page PDF.

Measures local parsing, cleaning, chunking, injection scanning, and (when
``LIVE_BENCHMARK=1``) real embedding calls. Never claims the 2-minute
acceptance target unless actually measured against the real embedding provider.

Usage:
    docker exec ai-dev python -m tests.ai.integration.benchmark_ingestion_50page
"""
from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from uuid import uuid4

from app.ai.ingestion import pipeline as ingestion_pipeline
from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeChunkRepository,
    FakeDocumentRepository,
)


def _write_50_page_pdf(path: Path, page_count: int = 50) -> None:
    objs: list[bytes] = []
    kids_refs = " ".join(f"{3 + i * 2} 0 R" for i in range(page_count))
    objs.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    objs.append(
        f"2 0 obj << /Type /Pages /Kids [{kids_refs}] /Count {page_count} >> endobj\n".encode("ascii")
    )
    font_obj_num = 3 + page_count * 2
    for i in range(page_count):
        page_num = 3 + i * 2
        content_num = page_num + 1
        text = (
            f"Page {i + 1}: Python uses def to define functions, return to send values back, "
            f"lists for mutable sequences, and tuples for immutable sequences."
        )
        stream = f"BT /F1 11 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
        objs.append(
            f"{page_num} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_num} 0 R /Resources << /Font << /F1 {font_obj_num} 0 R >> >> >> endobj\n".encode("ascii")
        )
        objs.append(
            f"{content_num} 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        )
    objs.append(
        f"{font_obj_num} 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n".encode("ascii")
    )

    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(bytes(buf))


async def main() -> None:
    live = os.getenv("LIVE_BENCHMARK") == "1"
    with TemporaryDirectory() as tmpdir:
        pdf_path = Path(tmpdir) / "synthetic_50_pages.pdf"
        _write_50_page_pdf(pdf_path, page_count=50)
        doc_id = str(uuid4())
        doc_repo = FakeDocumentRepository()
        chunk_repo = FakeChunkRepository()
        doc_repo.add(
            DocumentForIngestion(
                document_id=doc_id,
                org_id=str(uuid4()),
                course_id=str(uuid4()),
                file_path=str(pdf_path),
            )
        )

        orig_embed = ingestion_pipeline.embed
        if not live:
            async def _stub_embed(texts, **kwargs):
                return SimpleNamespace(vectors=[[0.01, 0.02, 0.03] for _ in texts])

            ingestion_pipeline.embed = _stub_embed

        try:
            start = time.perf_counter()
            res = await ingestion_pipeline.ingest_document(
                doc_id,
                doc_repo=doc_repo,
                chunk_repo=chunk_repo,
                chunk_tokens=800,
                chunk_overlap=120,
            )
            elapsed = time.perf_counter() - start
        finally:
            ingestion_pipeline.embed = orig_embed

        mode = "live_embeddings" if live else "local_cpu_stub_embeddings"
        print(
            f"mode={mode} status={res.status.value} pages=50 chunks={res.chunk_count} "
            f"flagged={res.flagged_chunk_count} elapsed_s={elapsed:.3f} "
            f"under_120s={elapsed < 120.0}"
        )


if __name__ == "__main__":
    asyncio.run(main())
