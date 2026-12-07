from io import BytesIO

from docx import Document
from docx.document import Document as DocumentType
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.text.paragraph import Paragraph

from app.pdf_export import SECTION_ORDER, Block, structured_resume
from app.schemas import TailoringResponse

PAGE_WIDTH = Inches(8.5)
TEXT_WIDTH = Inches(7.5)


def _base_document() -> DocumentType:
    document = Document()
    section = document.sections[0]
    section.page_width = PAGE_WIDTH
    section.page_height = Inches(11)
    section.top_margin = Inches(0.5)
    section.bottom_margin = Inches(0.5)
    section.left_margin = Inches(0.5)
    section.right_margin = Inches(0.5)
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = 1.05
    return document


def _tabbed_paragraph(document: DocumentType) -> Paragraph:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.tab_stops.add_tab_stop(TEXT_WIDTH, WD_TAB_ALIGNMENT.RIGHT)
    return paragraph


def _add_header(document: DocumentType, name: str, contact: list[str]) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(name)
    run.bold = True
    run.font.size = Pt(20)
    if contact:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(3)
        run = paragraph.add_run(" | ".join(contact))
        run.font.size = Pt(9)


def _add_section_heading(document: DocumentType, title: str) -> None:
    paragraph = document.add_paragraph()
    rules = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for key, value in (("val", "single"), ("sz", "4"), ("space", "1"), ("color", "555555")):
        bottom.set(qn(f"w:{key}"), value)
    rules.append(bottom)
    paragraph._p.get_or_add_pPr().append(rules)
    paragraph.paragraph_format.space_before = Pt(9)
    paragraph.paragraph_format.space_after = Pt(3)
    run = paragraph.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(11)


def _add_entry(document: DocumentType, block: Block) -> None:
    paragraph = _tabbed_paragraph(document)
    paragraph.paragraph_format.space_before = Pt(4)
    name, separator, stack = block.text.partition(" | ")
    run = paragraph.add_run(name)
    run.bold = True
    if separator:
        paragraph.add_run(" | ")
        run = paragraph.add_run(stack)
        run.italic = True
    if block.date:
        paragraph.add_run("\t" + block.date)


def _add_subtitle(document: DocumentType, block: Block) -> None:
    paragraph = _tabbed_paragraph(document)
    run = paragraph.add_run(block.subtitle)
    run.italic = True
    if block.location:
        run = paragraph.add_run("\t" + block.location)
        run.italic = True


def _add_bullet(document: DocumentType, text: str) -> None:
    paragraph = document.add_paragraph(text, style="List Bullet")
    paragraph.paragraph_format.left_indent = Inches(0.3)
    paragraph.paragraph_format.first_line_indent = Inches(-0.2)
    paragraph.paragraph_format.space_after = Pt(1)


def _add_text(document: DocumentType, text: str, section: str) -> None:
    paragraph = document.add_paragraph()
    if section == "Technical Skills" and ":" in text:
        heading, _, details = text.partition(":")
        run = paragraph.add_run(heading + ":")
        run.bold = True
        paragraph.add_run(" " + details.strip())
    else:
        paragraph.add_run(text)


def _add_block(document: DocumentType, block: Block, section: str) -> None:
    if block.entry:
        _add_entry(document, block)
        if block.subtitle or block.location:
            _add_subtitle(document, block)
    elif block.text:
        _add_text(document, block.text, section)
    for bullet in block.bullets:
        _add_bullet(document, bullet)


def create_docx(result: TailoringResponse) -> bytes:
    document = _base_document()
    document.core_properties.title = "Tailored resume"
    document.core_properties.subject = f"Resume tailored for {result.role_title}"
    name, contact, sections = structured_resume(result.tailored_text)
    _add_header(document, name, contact)
    for title in dict.fromkeys(("", *SECTION_ORDER, *sections)):
        blocks = sections.get(title)
        if not blocks:
            continue
        if title:
            _add_section_heading(document, title)
        for block in blocks:
            _add_block(document, block, title)

    output = BytesIO()
    document.save(output)
    return output.getvalue()
