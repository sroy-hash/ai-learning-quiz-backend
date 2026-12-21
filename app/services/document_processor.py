from io import BytesIO

from docx import Document as DocxDocument
from pypdf import PdfReader


PDF_MIME_TYPE = "application/pdf"
DOCX_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
TXT_MIME_TYPE = "text/plain"
MD_MIME_TYPE = "text/markdown"


def extract_pdf_text(file_content: bytes) -> tuple[str, int]:
    """Extract text and page count from a PDF file."""
    try:
        pdf = PdfReader(BytesIO(file_content))
    except Exception as error:
        raise ValueError("Could not read PDF file. It may be corrupted.") from error

    page_count = len(pdf.pages)
    page_texts = []

    for page_number in range(page_count):
        page = pdf.pages[page_number]
        try:
            page_text = page.extract_text()
        except Exception as error:
            raise ValueError(
                f"Failed to extract text from PDF page {page_number + 1}."
            ) from error

        if page_text:
            cleaned_page_text = page_text.strip()
            if cleaned_page_text:
                page_texts.append(cleaned_page_text)

    full_text = "\n\n".join(page_texts)
    return full_text, page_count


def extract_docx_text(file_content: bytes) -> tuple[str, int | None]:
    """Extract text from paragraphs and tables inside a DOCX file."""
    try:
        doc = DocxDocument(BytesIO(file_content))
    except Exception as error:
        raise ValueError("Could not read DOCX file. It may be corrupted.") from error

    text_parts = []

    for paragraph in doc.paragraphs:
        cleaned_paragraph = paragraph.text.strip()
        if cleaned_paragraph:
            text_parts.append(cleaned_paragraph)

    for table in doc.tables:
        for row in table.rows:
            row_values = []
            for cell in row.cells:
                cleaned_cell = cell.text.strip()
                if cleaned_cell:
                    row_values.append(cleaned_cell)
            if row_values:
                text_parts.append(" | ".join(row_values))

    full_text = "\n".join(text_parts)
    return full_text, None


def extract_txt_text(file_content: bytes) -> tuple[str, int | None]:
    """Decode plain text (TXT or MD) bytes safely into a string."""
    try:
        text = file_content.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = file_content.decode("latin-1")
        except Exception as error:
            raise ValueError("Could not decode text file.") from error

    return text.strip(), None


def extract_text_with_metadata(
    file_content: bytes,
    file_type: str,
) -> tuple[str, int | None]:
    """Extract text and optional page count based on the file MIME type."""
    if not file_content:
        raise ValueError("Document file is empty.")

    if file_type == PDF_MIME_TYPE:
        return extract_pdf_text(file_content)

    if file_type == DOCX_MIME_TYPE:
        return extract_docx_text(file_content)

    if file_type == TXT_MIME_TYPE or file_type == MD_MIME_TYPE:
        return extract_txt_text(file_content)

    raise ValueError(f"Unsupported document type: {file_type}")


def extract_text(file_content: bytes, file_type: str) -> str:
    """Extract only the text content from a PDF, DOCX, TXT, or MD file."""
    extracted_text, _page_count = extract_text_with_metadata(
        file_content=file_content,
        file_type=file_type,
    )
    return extracted_text
