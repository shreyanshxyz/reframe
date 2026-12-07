from fastapi.testclient import TestClient

from app import tailoring
from app.main import app


client = TestClient(app)


def test_default_groq_model_is_available_for_chat_completions() -> None:
    assert tailoring.DEFAULT_GROQ_MODEL == "openai/gpt-oss-120b"


class FakeResponse:
    def __init__(self, content: str) -> None:
        self.content = content

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {
            "choices": [
                {
                    "message": {
                        "content": self.content
                    }
                }
            ]
        }


class FakeClient:
    def __init__(self, content: str) -> None:
        self.content = content

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> None:
        return None

    async def post(self, *args, **kwargs) -> FakeResponse:
        return FakeResponse(self.content)


VALID_PROVIDER_RESULT = (
    '{"role_title":"Product Designer","revisions":['
    '{"source_line":2,"revised_text":"Improved account setup workflows with product '
    'and engineering.","rationale":"Makes the collaboration explicit."}],'
    '"keyword_suggestions":[{"term":"account setup","source_line":2},'
    '{"term":"Figma","source_line":null}]}'
)


def set_provider_result(monkeypatch, content: str) -> None:
    monkeypatch.setattr(
        tailoring.httpx,
        "AsyncClient",
        lambda *args, **kwargs: FakeClient(content),
    )


def test_tailoring_endpoint_returns_source_linked_revisions(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    set_provider_result(monkeypatch, VALID_PROVIDER_RESULT)
    response = client.post(
        "/api/resumes/tailor",
        json={
            "filename": "resume.docx",
            "format": "docx",
            "resume_text": "Jordan Lee\nWorked on account setup and made it easier to use.",
            "job_description": "Product Designer. Improve account setup workflows with engineering.",
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["filename"] == "resume.docx"
    assert result["revisions"][0] == {
        "source_line": 2,
        "original_text": "Worked on account setup and made it easier to use.",
        "revised_text": "Improved account setup workflows with product and engineering.",
        "rationale": "Makes the collaboration explicit.",
    }
    assert result["tailored_text"] == (
        "Jordan Lee\nImproved account setup workflows with product and engineering."
    )
    assert result["keyword_suggestions"] == [
        {"term": "account setup", "status": "supported", "source_line": 2},
        {"term": "Figma", "status": "not_found", "source_line": None},
    ]


def test_revision_keeps_the_source_bullet_marker(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    set_provider_result(
        monkeypatch,
        '{"role_title":"Engineer","revisions":[{"source_line":2,'
        '"revised_text":"Cut billing latency by 40%.","rationale":"Adds a metric."}],'
        '"keyword_suggestions":[]}',
    )
    response = client.post(
        "/api/resumes/tailor",
        json={
            "filename": "resume.docx",
            "format": "docx",
            "resume_text": "Jordan Lee\n• Built the billing service.",
            "job_description": "Backend engineer to improve billing latency.",
        },
    )

    assert response.status_code == 200
    assert response.json()["tailored_text"] == "Jordan Lee\n• Cut billing latency by 40%."


def test_tailoring_endpoint_reports_missing_backend_api_key(monkeypatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    response = client.post(
        "/api/resumes/tailor",
        json={
            "filename": "resume.pdf",
            "format": "pdf",
            "resume_text": "Jordan Lee",
            "job_description": "Product Designer with workflow experience.",
        },
    )

    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.json()["detail"]


def test_tailoring_endpoint_rejects_invalid_source_line(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    set_provider_result(
        monkeypatch,
        '{"role_title":"Product Designer","revisions":[{"source_line":99,'
        '"revised_text":"Made up","rationale":"Unsupported"}],"keyword_suggestions":[]}',
    )
    response = client.post(
        "/api/resumes/tailor",
        json={
            "filename": "resume.pdf",
            "format": "pdf",
            "resume_text": "Jordan Lee",
            "job_description": "Product Designer with workflow experience.",
        },
    )

    assert response.status_code == 502
    assert "invalid source reference" in response.json()["detail"]


def test_tailoring_endpoint_rejects_malformed_provider_json(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    set_provider_result(monkeypatch, "not json")
    response = client.post(
        "/api/resumes/tailor",
        json={
            "filename": "resume.pdf",
            "format": "pdf",
            "resume_text": "Jordan Lee",
            "job_description": "Product Designer with workflow experience.",
        },
    )

    assert response.status_code == 502
    assert "unreadable result" in response.json()["detail"]


def test_tailoring_endpoint_rejects_empty_resume_text(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    response = client.post(
        "/api/resumes/tailor",
        json={
            "filename": "resume.pdf",
            "format": "pdf",
            "resume_text": " \n ",
            "job_description": "Product Designer with workflow experience.",
        },
    )

    assert response.status_code == 422
