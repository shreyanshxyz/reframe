import os

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import Response

from app.exports import create_docx
from app.pdf_export import PdfExportError, create_pdf
from app.parsing import (
    MAX_RESUME_BYTES,
    EmptyResumeError,
    InvalidResumeError,
    UnsupportedResumeError,
    parse_resume,
)
from app.schemas import ParsedResume, TailoringRequest, TailoringResponse
from app.tailoring import TailoringError, tailor_resume as generate_tailored_resume

app = FastAPI(title="Reframe API", version="0.1.0")
frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/resumes/parse", response_model=ParsedResume)
async def parse_resume_upload(file: UploadFile = File(...)) -> ParsedResume:
    try:
        content = await file.read(MAX_RESUME_BYTES + 1)
        if len(content) > MAX_RESUME_BYTES:
            raise HTTPException(
                status_code=413,
                detail="The resume must be 8 MiB or smaller.",
            )

        try:
            return parse_resume(file.filename or "", content)
        except UnsupportedResumeError as error:
            raise HTTPException(status_code=415, detail=str(error)) from error
        except (InvalidResumeError, EmptyResumeError) as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
    finally:
        await file.close()


@app.post("/api/resumes/tailor", response_model=TailoringResponse)
async def tailor_resume_endpoint(request: TailoringRequest) -> TailoringResponse:
    try:
        return await generate_tailored_resume(request)
    except TailoringError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from error


@app.post("/api/resumes/export")
def export_resume(
    result: TailoringResponse,
    format: str = Query(pattern="^(docx|pdf)$"),
) -> Response:
    if format == "docx":
        content = create_docx(result)
        media_type = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
    else:
        try:
            content = create_pdf(result)
        except PdfExportError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error
        media_type = "application/pdf"
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="reframe-tailored-resume.{format}"'
        },
    )
