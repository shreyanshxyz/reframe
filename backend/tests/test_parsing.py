from io import BytesIO

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)

from app.main import app
from app.parsing import (
    MAX_RESUME_BYTES,
    EmptyResumeError,
    InvalidResumeError,
    UnsupportedResumeError,
    parse_resume,
)


client = TestClient(app)


def make_pdf(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_reference = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): font_reference}
            )
        }
    )
    text_lines = text.splitlines()
    commands = ["BT", "/F1 12 Tf", "20 260 Td"]
    for line in text_lines:
        escaped_line = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        commands.append(f"({escaped_line}) Tj")
        commands.append("0 -14 Td")
    commands.append("ET")
    content = DecodedStreamObject()
    content.set_data("\n".join(commands).encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(content)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def make_docx(text: str) -> bytes:
    document = Document()
    document.add_paragraph(text)
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def test_parse_resume_extracts_pdf_text() -> None:
    result = parse_resume("resume.pdf", make_pdf("Senior engineer\nPython, APIs"))

    assert result.format == "pdf"
    assert result.filename == "resume.pdf"
    assert result.text == "Senior engineer\nPython, APIs"


def test_parse_resume_extracts_docx_paragraphs_and_table_cells() -> None:
    document = Document()
    document.add_paragraph("Jordan Lee")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Python"
    table.cell(0, 1).text = "FastAPI"
    output = BytesIO()
    document.save(output)

    result = parse_resume("resume.docx", output.getvalue())

    assert result.format == "docx"
    assert result.text == "Jordan Lee\nPython\nFastAPI"


def test_parse_resume_rejects_unsupported_extensions() -> None:
    with pytest.raises(UnsupportedResumeError):
        parse_resume("resume.txt", b"resume")


def test_parse_resume_rejects_invalid_pdf_content() -> None:
    with pytest.raises(InvalidResumeError):
        parse_resume("resume.pdf", b"not a pdf")


def test_parse_resume_rejects_documents_without_extractable_text() -> None:
    with pytest.raises(EmptyResumeError):
        parse_resume("resume.docx", make_docx(" \n\t "))


def test_parse_resume_rejects_files_above_the_size_limit() -> None:
    with pytest.raises(InvalidResumeError, match="8 MiB"):
        parse_resume("resume.docx", b"x" * (MAX_RESUME_BYTES + 1))


def test_parse_endpoint_returns_parsed_resume() -> None:
    response = client.post(
        "/api/resumes/parse",
        files={"file": ("resume.docx", make_docx("Jordan Lee"), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )

    assert response.status_code == 200
    assert response.json() == {
        "filename": "resume.docx",
        "format": "docx",
        "text": "Jordan Lee",
    }


def test_parse_endpoint_rejects_oversized_upload_before_parsing() -> None:
    response = client.post(
        "/api/resumes/parse",
        files={"file": ("resume.pdf", b"x" * (MAX_RESUME_BYTES + 1), "application/pdf")},
    )

    assert response.status_code == 413
    assert "8 MiB" in response.json()["detail"]


def test_parse_endpoint_reports_unsupported_files() -> None:
    response = client.post(
        "/api/resumes/parse",
        files={"file": ("resume.txt", b"resume", "text/plain")},
    )

    assert response.status_code == 415


def test_health_endpoint_reports_service_status() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
