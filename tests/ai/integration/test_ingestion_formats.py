import docx
import pytest

from app.ai.ingestion.parsing import ParsingError, parse_document


def _write_minimal_pdf(path, text: str) -> None:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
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


def test_parse_markdown_and_docx_and_pdf(tmp_path):
    md = tmp_path / "notes.md"
    md.write_text("# Python\nThe def keyword defines functions.", encoding="utf-8")
    md_pages = parse_document(str(md))
    assert len(md_pages) == 1
    assert "def keyword" in md_pages[0].text

    docx_path = tmp_path / "notes.docx"
    d = docx.Document()
    d.add_paragraph("Python tuples are immutable.")
    d.save(str(docx_path))
    docx_pages = parse_document(str(docx_path))
    assert len(docx_pages) == 1
    assert "immutable" in docx_pages[0].text

    pdf_path = tmp_path / "notes.pdf"
    _write_minimal_pdf(pdf_path, "Python lists are mutable")
    pdf_pages = parse_document(str(pdf_path))
    assert len(pdf_pages) == 1
    assert "mutable" in pdf_pages[0].text


def test_parse_unsupported_and_corrupted_files_raise_parsing_error(tmp_path):
    csv_file = tmp_path / "data.csv"
    csv_file.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ParsingError, match="Unsupported file type"):
        parse_document(str(csv_file))

    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"not a real pdf")
    with pytest.raises(ParsingError, match="Could not open PDF"):
        parse_document(str(bad_pdf))
