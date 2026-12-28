from __future__ import annotations

from pathlib import Path

from .types import RawPage


class ParsingError(Exception):
    """Raised when a file can't be parsed at all (e.g. a scanned PDF with no
    text layer). The pipeline catches this and sets status=failed with this
    message — it is NOT retried, since the file won't become readable on a
    second attempt."""


def parse_document(file_path: str) -> list[RawPage]:
    """
    Dispatch by file extension and return one RawPage per page.
    TXT/MD have no real notion of pages, so the whole file is page 1.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return _parse_pdf(path)
    if suffix == ".docx":
        return _parse_docx(path)
    if suffix in (".txt", ".md"):
        return _parse_plain_text(path)

    raise ParsingError(f"Unsupported file type: {suffix!r}")


def _parse_pdf(path: Path) -> list[RawPage]:
    import pypdf

    try:
        reader = pypdf.PdfReader(str(path))
    except Exception as exc:
        raise ParsingError(f"Could not open PDF: {exc}") from exc

    pages: list[RawPage] = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append(RawPage(page_number=i, text=text))

    non_empty = [p for p in pages if p.text.strip()]
    if not non_empty:
        raise ParsingError(
            "No extractable text found — this is likely a scanned PDF with "
            "no text layer (would need OCR, which this pipeline doesn't do)."
        )
    return pages


def _parse_docx(path: Path) -> list[RawPage]:
    import docx

    try:
        document = docx.Document(str(path))
    except Exception as exc:
        raise ParsingError(f"Could not open DOCX: {exc}") from exc

    # DOCX has no real page boundaries (pagination is a rendering concept,
    # not stored in the file), so we treat the whole document as one page.
    # If page-accurate citations matter later, this is the place to revisit.
    text = "\n".join(p.text for p in document.paragraphs)
    if not text.strip():
        raise ParsingError("No extractable text found in DOCX.")
    return [RawPage(page_number=1, text=text)]


def _parse_plain_text(path: Path) -> list[RawPage]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        raise ParsingError(f"Could not read file: {exc}") from exc

    if not text.strip():
        raise ParsingError("File is empty.")
    return [RawPage(page_number=1, text=text)]
