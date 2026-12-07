from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class ParsedResume(BaseModel):
    filename: str
    format: Literal["pdf", "docx"]
    text: str


class TailoringRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    format: Literal["pdf", "docx"]
    resume_text: Annotated[str, StringConstraints(min_length=1, max_length=40_000)]
    job_description: Annotated[
        str, StringConstraints(min_length=20, max_length=20_000)
    ]


class ResumeRevision(BaseModel):
    source_line: int = Field(ge=1)
    original_text: str
    revised_text: str
    rationale: str


class KeywordSuggestion(BaseModel):
    term: str
    status: Literal["supported", "not_found"]
    source_line: int | None = None


class TailoringResponse(BaseModel):
    filename: str
    format: Literal["pdf", "docx"]
    role_title: str
    tailored_text: str
    revisions: list[ResumeRevision]
    keyword_suggestions: list[KeywordSuggestion]
