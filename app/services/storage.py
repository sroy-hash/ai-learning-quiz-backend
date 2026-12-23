"""Upload storage under UPLOAD_DIR: server-side type and size checks (25 MB, PDF/DOCX/TXT/MD),
SHA-256 content hashing, generated file names, never the user's file name.
"""

import hashlib
import io
import logging
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import FileTooLarge, UnsupportedFileType

logger = logging.getLogger(__name__)

MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


def upload_root() -> Path:
    """Return a writable upload root, falling back to ./uploads if default /data/uploads is read-only."""
    configured = Path(settings.upload_dir)
    try:
        configured.mkdir(parents=True, exist_ok=True)
        return configured
    except OSError:
        if settings.upload_dir != "/data/uploads":
            raise
        fallback = Path("uploads").resolve()
        fallback.mkdir(parents=True, exist_ok=True)
        logger.warning(
            "Default upload_dir %s is not writable; using local fallback %s",
            settings.upload_dir,
            fallback,
        )
        return fallback


def _content_matches(suffix: str, data: bytes) -> bool:
    """Check the bytes, not just the extension."""
    if suffix == ".pdf":
        return data.startswith(b"%PDF-")
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                return "word/document.xml" in z.namelist()
        except zipfile.BadZipFile:
            return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return b"\x00" not in data


async def save(file: UploadFile, course_id: uuid.UUID) -> tuple[str, str, int, str]:
    """Validate and store an upload under a generated name.

    Returns ``(path, mime_type, size_bytes, content_hash_sha256)``.
    """
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in MIME_TYPES:
        raise UnsupportedFileType("Upload must be PDF, DOCX, TXT or MD")
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise FileTooLarge("Upload is over the size limit")
    if not data or not _content_matches(suffix, data):
        raise UnsupportedFileType("File is empty or its content does not match its extension")
    content_hash = hashlib.sha256(data).hexdigest()
    folder = upload_root() / str(course_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{suffix}"
    path.write_bytes(data)
    return str(path), MIME_TYPES[suffix], len(data), content_hash


def delete(path: str) -> None:
    Path(path).unlink(missing_ok=True)
