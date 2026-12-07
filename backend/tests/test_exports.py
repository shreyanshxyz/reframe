from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import app
from app.pdf_export import structured_resume

client = TestClient(app)

TAILORED_RESUME = {
    "filename": "José Lee / resume.docx",
    "format": "docx",
    "role_title": "Product Designer",
    "tailored_text": "José Lee\nProduct Designer\n\nExperience\nImproved account setup workflows.",
    "revisions": [],
    "keyword_suggestions": [],
}


def test_export_endpoint_returns_downloadable_docx_with_resume_text() -> None:
    response = client.post(
        "/api/resumes/export?format=docx",
        json=TAILORED_RESUME,
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert response.headers["content-disposition"] == (
        'attachment; filename="reframe-tailored-resume.docx"'
    )
    document = Document(BytesIO(response.content))
    paragraphs = document.paragraphs
    assert paragraphs[0].text == "José Lee"
    assert paragraphs[0].alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert paragraphs[0].runs[0].bold is True
    assert paragraphs[1].text == "Product Designer"
    assert paragraphs[2].text == "EXPERIENCE"
    assert paragraphs[2].runs[0].bold is True
    assert paragraphs[3].text == "Improved account setup workflows."


def test_docx_renders_entries_dates_and_separate_bullets() -> None:
    response = client.post(
        "/api/resumes/export?format=docx",
        json={
            **TAILORED_RESUME,
            "tailored_text": (
                "Alex Rivera\n"
                "alex@example.com\n"
                "Experience\n"
                "Northwind Labs · 2021–2024\n"
                "Senior Engineer Chicago, IL\n"
                "• Led the migration to TypeScript. Cut build time by 40%.\n"
                "Reduced bundle size by 30% with code splitting.\n"
                "Shipped a shared component library used by four teams.\n"
            ),
        },
    )

    assert response.status_code == 200
    document = Document(BytesIO(response.content))
    paragraphs = document.paragraphs
    entry = next(p for p in paragraphs if p.text.startswith("Northwind Labs"))
    assert entry.text == "Northwind Labs\t2021–2024"
    subtitle = next(p for p in paragraphs if p.text.startswith("Senior Engineer"))
    assert subtitle.text == "Senior Engineer\tChicago, IL"
    assert subtitle.runs[0].italic is True
    bullets = [p for p in paragraphs if p.style.name == "List Bullet"]
    assert [p.text for p in bullets] == [
        "Led the migration to TypeScript. Cut build time by 40%.",
        "Reduced bundle size by 30% with code splitting.",
        "Shipped a shared component library used by four teams.",
    ]


def test_export_endpoint_returns_downloadable_pdf_with_resume_text() -> None:
    response = client.post(
        "/api/resumes/export?format=pdf",
        json=TAILORED_RESUME,
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == (
        'attachment; filename="reframe-tailored-resume.pdf"'
    )
    pages = PdfReader(BytesIO(response.content)).pages
    assert len(pages) == 1
    assert float(pages[0].mediabox.width) == 612
    fonts = pages[0]["/Resources"]["/Font"].get_object()
    assert any("Lato" in str(font.get_object()["/BaseFont"]) for font in fonts.values())
    text = "\n".join(page.extract_text() or "" for page in pages)
    assert "José Lee" in text
    assert "Improved account setup workflows." in text


LONG_TAILORED_TEXT = "\n".join(
    [
        "José Lee",
        "Product Designer",
        "jose.lee@example.com · +1 555 010 0100 · linkedin.com/in/joselee",
        "",
        "Professional summary",
        "Product designer with eight years of experience shipping research-led",
        "workflows for developer tools and financial products. Comfortable leading",
        "discovery, prototyping, and design systems work with small teams.",
        "",
        "Experience",
        "Senior Product Designer, Northwind Systems · 2021–2024",
        "• Led the redesign of the account setup flow with product and engineering,",
        "  cutting completion time by 38% across three customer segments.",
        "• Built and maintained a shared component library adopted by four teams,",
        "  reducing design-to-development handoff time by two weeks per release.",
        "• Ran quarterly research programs with 60+ participants and turned the",
        "  findings into a prioritized roadmap with measurable success criteria.",
        "• Partnered with support to map error states and rewrite recovery copy,",
        "  lowering related tickets by a quarter year over year.",
        "",
        "Product Designer, Fieldwork Labs · 2018–2021",
        "• Designed the first version of a multi-account dashboard used daily by",
        "  operations teams in twelve countries.",
        "• Prototyped and tested a permission model that simplified a complex",
        "  approval workflow without removing required controls.",
        "• Documented interaction patterns and accessibility notes for every",
        "  component released by the design team.",
        "",
        "Projects",
        "Proofing Toolkit · Open source",
        "• A small set of annotation components for collaborative document review.",
        "• Used by three internal teams and documented in a public style guide.",
        "Ledger Study · Independent research",
        "• Interviewed twelve finance teams about reconciliation workflows and",
        "  published an annotated pattern library.",
        "",
        "Skills",
        "Product strategy · Interaction design · User research · Prototyping",
        "Design systems · Accessibility · Figma · HTML and CSS",
        "Workshop facilitation · Written communication",
        "",
        "Education",
        "BFA, Communication Design, State University · 2014–2018",
        "Certificate, Human-Computer Interaction · 2019",
        "",
        "Selected keywords",
        "Design systems · User research · Accessibility · Prototyping · Figma",
    ]
)

LONG_RESUME = {
    **TAILORED_RESUME,
    "tailored_text": LONG_TAILORED_TEXT,
}


def test_export_endpoint_fits_a_long_resume_on_one_pdf_page() -> None:
    response = client.post(
        "/api/resumes/export?format=pdf",
        json=LONG_RESUME,
    )

    assert response.status_code == 200
    pages = PdfReader(BytesIO(response.content)).pages
    assert len(pages) == 1
    text = pages[0].extract_text() or ""
    assert "José Lee" in text
    assert "Professional summary" in text or "PROFESSIONAL SUMMARY" in text
    assert "Shared component library" in text.lower() or "shared component library" in text


def test_export_endpoint_condenses_an_overflowing_draft_to_one_page() -> None:
    very_long_resume = {
        **TAILORED_RESUME,
        "tailored_text": "\n".join([LONG_TAILORED_TEXT] * 3),
    }
    response = client.post(
        "/api/resumes/export?format=pdf",
        json=very_long_resume,
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    pages = PdfReader(BytesIO(response.content)).pages
    assert len(pages) == 1
    text = "\n".join(page.extract_text() or "" for page in pages)
    assert "José Lee" in text
    assert "Northwind Systems" in text


def test_export_endpoint_rejects_unsupported_format() -> None:
    response = client.post(
        "/api/resumes/export?format=txt",
        json=TAILORED_RESUME,
    )

    assert response.status_code == 422


def test_pdf_treats_resume_text_as_literal_latex_characters() -> None:
    response = client.post(
        "/api/resumes/export?format=pdf",
        json={
            **TAILORED_RESUME,
            "tailored_text": "José Lee\nSkills\nC# & Python_3: 100% {local}\n"
            r"\input{example}",
        },
    )
    assert response.status_code == 200
    text = PdfReader(BytesIO(response.content)).pages[0].extract_text()
    assert "C# & Python_3: 100% {local}" in text
    assert r"\input{example}" in text


def test_pdf_separates_contact_details() -> None:
    response = client.post(
        "/api/resumes/export?format=pdf",
        json={
            **TAILORED_RESUME,
            "tailored_text": "José Lee\n"
            "♂phone +1 555 010 0100 ✉ alex@example.com "
            "/linkedin linkedin.com/in/alexrivera /github github.com/alexrivera\n"
            "Experience\nBuilt reporting tools.",
        },
    )
    assert response.status_code == 200
    text = PdfReader(BytesIO(response.content)).pages[0].extract_text()
    assert "♂" not in text
    assert "+1 555 010 0100 | alex@example.com | " in text
    assert "linkedin.com/in/alexrivera | github.com/alexrivera" in text


def test_structured_resume_keeps_unmarked_items_as_separate_bullets() -> None:
    text = (
        "Alex Rivera\nExperience\nNorthwind Labs · 2021–2024\n"
        "• Led the migration to TypeScript. Cut build time by 40%.\n"
        "Reduced bundle size by 30% with code splitting.\n"
        "Shipped a shared component library used by four teams.\n"
    )
    _, _, sections = structured_resume(text)
    assert sections["Experience"][0].bullets == [
        "Led the migration to TypeScript. Cut build time by 40%.",
        "Reduced bundle size by 30% with code splitting.",
        "Shipped a shared component library used by four teams.",
    ]


def test_structured_resume_joins_wrapped_bullet_lines() -> None:
    text = (
        "Alex Rivera\nExperience\nNorthwind Labs · 2021–2024\n"
        "• Led the migration to TypeScript with strict mode enabled,\n"
        "cutting build time by 40% across every package.\n"
        "Delivered the new design system\n"
        "to four product teams.\n"
    )
    _, _, sections = structured_resume(text)
    assert sections["Experience"][0].bullets == [
        "Led the migration to TypeScript with strict mode enabled, "
        "cutting build time by 40% across every package.",
        "Delivered the new design system to four product teams.",
    ]


def test_structured_resume_joins_wrapped_paragraph_lines() -> None:
    text = (
        "Alex Rivera\nProfessional summary\n"
        "Product designer with eight years of experience shipping research-led\n"
        "workflows for developer tools and financial products.\n"
        "Comfortable leading discovery and prototyping.\n"
    )
    _, _, sections = structured_resume(text)
    assert [block.text for block in sections["Professional summary"]] == [
        "Product designer with eight years of experience shipping research-led "
        "workflows for developer tools and financial products.",
        "Comfortable leading discovery and prototyping.",
    ]


def test_structured_resume_recognizes_common_bullet_glyphs() -> None:
    text = (
        "Alex Rivera\nExperience\nNorthwind Labs · 2021–2024\n"
        "• One\n– Two\n3. Three\n•\nFour\n"
    )
    _, _, sections = structured_resume(text)
    assert sections["Experience"][0].bullets == ["One", "Two", "Three", "Four"]
