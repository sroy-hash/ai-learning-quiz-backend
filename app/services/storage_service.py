from supabase import create_client, Client

from app.core.config import settings


supabase: Client = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_SERVICE_ROLE_KEY,
)

BUCKET_NAME = "documents"


def upload_file_to_storage(
    storage_path: str,
    file_content: bytes,
    mime_type: str,
) -> None:
    """Upload raw file bytes to the Supabase Storage bucket."""
    if not storage_path:
        raise ValueError("Storage path is required.")

    if not file_content:
        raise ValueError("File content is empty.")

    supabase.storage.from_(BUCKET_NAME).upload(
        path=storage_path,
        file=file_content,
        file_options={
            "content-type": mime_type,
            "upsert": "false",
        },
    )


def download_file_from_storage(storage_path: str) -> bytes:
    """Download file bytes from the Supabase Storage bucket."""
    if not storage_path:
        raise ValueError("Storage path is required.")

    file_content = supabase.storage.from_(BUCKET_NAME).download(storage_path)

    if not file_content:
        raise ValueError("Unable to download document from storage.")

    return file_content


def delete_file_from_storage(storage_path: str) -> None:
    """Remove a file from the Supabase Storage bucket."""
    if not storage_path:
        raise ValueError("Storage path is required.")

    supabase.storage.from_(BUCKET_NAME).remove([storage_path])


def upload_file_to_storage(
    storage_path: str,
    file_content: bytes,
    mime_type: str,
) -> None:
    """Upload raw file bytes to the Supabase Storage bucket."""
    if not storage_path:
        raise ValueError("Storage path is required.")

    if not file_content:
        raise ValueError("File content is empty.")

    supabase.storage.from_(BUCKET_NAME).upload(
        path=storage_path,
        file=file_content,
        file_options={
            "content-type": mime_type,
            "upsert": "false",
        },
    )


def download_file_from_storage(storage_path: str) -> bytes:
    """Download file bytes from the Supabase Storage bucket."""
    if not storage_path:
        raise ValueError("Storage path is required.")

    file_content = supabase.storage.from_(BUCKET_NAME).download(storage_path)

    if not file_content:
        raise ValueError("Unable to download document from storage.")

    return file_content


def delete_file_from_storage(storage_path: str) -> None:
    """Remove a file from the Supabase Storage bucket."""
    if not storage_path:
        raise ValueError("Storage path is required.")

    supabase.storage.from_(BUCKET_NAME).remove([storage_path])
