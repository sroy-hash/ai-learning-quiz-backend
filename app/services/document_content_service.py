from app.services.document_processor import extract_text_with_metadata
from app.services.storage_service import download_file_from_storage


def get_document_content_with_metadata(
    storage_path: str,
    mime_type: str,
) -> tuple[str, int | None]:
    """Download a document from Supabase Storage and extract its text and page count."""
    file_content = download_file_from_storage(storage_path)

    extracted_text, page_count = extract_text_with_metadata(
        file_content=file_content,
        file_type=mime_type,
    )

    if not extracted_text or not extracted_text.strip():
        raise ValueError("No text could be extracted from the document.")

    return extracted_text, page_count


def get_document_content(
    storage_path: str,
    mime_type: str,
) -> str:
    """Download a document from Supabase Storage and return its extracted text."""
    extracted_text, _page_count = get_document_content_with_metadata(
        storage_path=storage_path,
        mime_type=mime_type,
    )
    return extracted_text
