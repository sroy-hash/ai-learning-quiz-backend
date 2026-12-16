from io import BytesIO

from docx import Document as DocxDocument
from pypdf import PdfReader


def extract_text(file_content: bytes, file_type: str) -> str:
    if file_type == "application/pdf":
        pdf = PdfReader(BytesIO(file_content))
        text = "\n".join(
            page.extract_text() or ""
            for page in pdf.pages
        )

    elif file_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        doc = DocxDocument(BytesIO(file_content))
        text = "\n".join(
            paragraph.text
            for paragraph in doc.paragraphs
        )

    elif file_type == "text/plain":
        text = file_content.decode("utf-8")

    else:
        raise ValueError("Unsupported document type.")

    return text.strip()