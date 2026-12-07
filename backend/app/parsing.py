from io import BytesIO
from pathlib import PurePosixPath

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from app.schemas import ParsedResume

MAX_RESUME_BYTES = 8 * 1024 * 1024


class ResumeInputError(ValueError):
    pass


class UnsupportedResumeError(ResumeInputError):
    pass


class InvalidResumeError(ResumeInputError):
    pass


class EmptyResumeError(ResumeInputError):
    pass


def _safe_filename(filename: str) -> str:
    normalized = filename.replace("\\", "/")
    return PurePosixPath(normalized).name


def _extract_pdf_text(content: bytes) -> str:
    if not content.startswith(b"%PDF-"):
        raise InvalidResumeError("The PDF file is invalid or damaged.")

    try:
        reader = PdfReader(BytesIO(content), strict=False)
        page_text = [page.extract_text() or "" for page in reader.pages]
    except Exception as error:
        raise InvalidResumeError("The PDF file is invalid or damaged.") from error

    return "\n".join(text.strip() for text in page_text if text.strip())


def _extract_docx_text(content: bytes) -> str:
    if not content.startswith(b"PK"):
        raise InvalidResumeError("The DOCX file is invalid or damaged.")

    try:
        document = Document(BytesIO(content))
        blocks: list[str] = []
        for block in document.iter_inner_content():
            if isinstance(block, Paragraph):
                blocks.append(block.text)
            elif isinstance(block, Table):
                blocks.extend(
                    cell.text
                    for row in block.rows
                    for cell in row.cells
                )
    except Exception as error:
        raise InvalidResumeError("The DOCX file is invalid or damaged.") from error

    return "\n".join(text.strip() for text in blocks if text.strip())


def parse_resume(filename: str, content: bytes) -> ParsedResume:
    safe_filename = _safe_filename(filename)
    extension = PurePosixPath(safe_filename).suffix.lower()

    if extension not in {".pdf", ".docx"}:
        raise UnsupportedResumeError("Upload a PDF or DOCX resume.")
    if not content:
        raise InvalidResumeError("The uploaded file is empty.")
    if len(content) > MAX_RESUME_BYTES:
        raise InvalidResumeError("The resume must be 8 MiB or smaller.")

    if extension == ".pdf":
        extracted_text = _extract_pdf_text(content)
        file_format = "pdf"
    else:
        extracted_text = _extract_docx_text(content)
        file_format = "docx"

    if not extracted_text.strip():
        raise EmptyResumeError(
            "No readable text was found. Upload a text-based PDF or DOCX file."
        )

    return ParsedResume(
        filename=safe_filename,
        format=file_format,
        text=extracted_text,
    )
