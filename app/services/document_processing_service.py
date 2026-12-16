from app.services.document_processor import extract_text
from app.services.chunking_service import chunk_text


def process_document(
    file_content: bytes,
    file_type: str,
) -> list[str]:

    extracted_text = extract_text(file_content, file_type)

    if not extracted_text:
        raise ValueError("No text could be extracted from the document.")

    chunks = chunk_text(extracted_text)

    if not chunks:
        raise ValueError("Document processing produced no chunks.")

    return chunks