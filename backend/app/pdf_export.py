import os
import re
import subprocess
from dataclasses import dataclass, field, replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from pypdf import PdfReader

from app.schemas import TailoringResponse

TEMPLATE = Path(__file__).with_name("resume.tex").read_text(encoding="utf-8")
SECTION_ORDER = ("Professional summary", "Education", "Experience", "Projects", "Technical Skills")
SECTION_NAMES = {
    "summary": "Professional summary",
    "objective": "Professional summary",
    "work experience": "Experience",
    "professional experience": "Experience",
    "employment": "Experience",
    "skills": "Technical Skills",
    "relevant skills": "Technical Skills",
    **{title.casefold(): title for title in SECTION_ORDER},
    **{title.casefold(): title for title in (
        "Certifications", "Awards", "Languages", "Publications", "Leadership",
        "Volunteer", "Interests", "Selected Keywords", "Achievements",
    )},
}
BULLET = re.compile(r"^(?:[•▪‣●○◦▫■□➢➤→]\s*|[-–—*·]\s+|\d{1,2}[.)]\s+)(.*)$")
TERMINAL_PUNCTUATION = (".", "!", "?", "…")
DATE = re.compile(
    r"(?<!\w)(?:Expected\s+)?(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"[a-z]*\.?\s+)?(?:19|20)\d{2}(?:\s*[-–—]\s*(?:"
    r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+)?"
    r"(?:19|20)\d{2}|Present|Current))?$",
    re.IGNORECASE,
)
LOCATION = re.compile(r"\s+([A-Z][\w.'-]*,\s*[A-Z]{2})$")
CONTACT_MARKER = re.compile(
    r"♂\s*phone|✉|/(?:linkedin|github)\s+(?=(?:linkedin|github)\.com)",
    re.IGNORECASE,
)
TEX_ESCAPES = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$",
    "&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_",
    "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
    "ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl",
})


class PdfExportError(Exception):
    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class Block:
    text: str
    date: str = ""
    subtitle: str = ""
    location: str = ""
    bullets: list[str] = field(default_factory=list)
    entry: bool = False


def _text(value: str) -> str:
    return " ".join(value.split()).translate(TEX_ESCAPES)


def _contact_parts(line: str) -> list[str]:
    parts = (" ".join(part.split()) for part in CONTACT_MARKER.split(line))
    return [part for part in parts if part]


def _continues(previous: str, line: str) -> bool:
    previous = previous.rstrip()
    if not previous:
        return False
    return not previous.endswith(TERMINAL_PUNCTUATION) or not line[:1].isupper()


def _heading(line: str) -> str | None:
    base = re.sub(r"\s+\([^()]*\)$", "", line.rstrip(":"))
    return SECTION_NAMES.get(base.casefold())


def structured_resume(text: str) -> tuple[str, list[str], dict[str, list[Block]]]:
    lines = iter(line.strip() for line in text.splitlines() if line.strip())
    name = next(lines, "Resume")
    contact = []
    sections: dict[str, list[Block]] = {}
    section = ""
    pending_marker = ""
    for line in lines:
        if pending_marker:
            line = f"{pending_marker} {line}"
            pending_marker = ""
        title = _heading(line)
        if title:
            section = title
            sections.setdefault(section, [])
            continue
        if not section and re.search(r"@|(?:https?://|linkedin\.com|github\.com)|\+[\d ()-]{6,}", line):
            contact.extend(_contact_parts(line))
            continue
        blocks = sections.setdefault(section, [])
        bullet = BULLET.match(line)
        last = blocks[-1] if blocks else None
        if bullet:
            content = bullet[1].strip()
            if not content:
                pending_marker = line
                continue
            if last is None:
                last = Block("")
                blocks.append(last)
            last.bullets.append(content)
            continue
        date = DATE.search(line) if section in ("Education", "Experience", "Projects") else None
        if date:
            label = line[:date.start()].rstrip(" ·|,-–—")
            blocks.append(Block(label, date[0], entry=True))
        elif section == "Projects" and " | " in line:
            blocks.append(Block(line, entry=True))
        elif last and last.entry and last.date and not last.bullets and not last.subtitle:
            location = LOCATION.search(line)
            last.subtitle = line[:location.start()].strip() if location else line
            last.location = location[1] if location else ""
        elif last and last.bullets:
            if _continues(last.bullets[-1], line):
                last.bullets[-1] = f"{last.bullets[-1]} {line}".strip()
            else:
                last.bullets.append(line)
        elif last is not None and not last.entry and _continues(last.text, line):
            last.text = f"{last.text} {line}".strip()
        else:
            blocks.append(Block(line))
    return name, contact, sections


def _entry(block: Block, section: str) -> str:
    label = _text(block.text)
    if section == "Technical Skills":
        heading, separator, details = block.text.partition(":")
        if separator:
            return r"\resumeSkill{" + _text(heading) + ":}{" + _text(details) + "}"
    if not block.entry:
        return label + r"\par" if label else ""
    name, separator, stack = block.text.partition(" | ")
    label = r"\textbf{" + _text(name) + "}"
    if separator:
        label += r" \textbar{} \textit{" + _text(stack) + "}"
    row = r"\resumeEntry{" + label + "}{" + _text(block.date) + "}"
    if block.subtitle:
        row += r"\resumeEntry{\small\textit{" + _text(block.subtitle) + "}}{"
        row += r"\small\textit{" + _text(block.location) + "}}"
    return row


def _document(name: str, contact: list[str], sections: dict[str, list[Block]]) -> str:
    content = []
    titles = dict.fromkeys(("", *SECTION_ORDER, *sections))
    for title in titles:
        if not sections.get(title):
            continue
        if title:
            content.append(r"\section{" + _text(title) + "}")
        for block in sections[title]:
            content.append(_entry(block, title))
            if block.bullets:
                content.append(r"\begin{itemize}")
                content.extend(r"\item\small " + _text(bullet) for bullet in block.bullets)
                content.append(r"\end{itemize}")
    fields = {
        "NAME": _text(name),
        "CONTACT": r"{\small " + r" \textbar{} ".join(map(_text, contact)) + "}",
        "CONTENT": "\n".join(content),
    }
    return re.sub(r"@@(NAME|CONTACT|CONTENT)@@", lambda match: fields[match[1]], TEMPLATE)


def _compile(source: str) -> bytes:
    with TemporaryDirectory(prefix="reframe-pdf-") as directory:
        work = Path(directory)
        (work / "resume.tex").write_text(source, encoding="utf-8")
        try:
            subprocess.run(
                ["xelatex", "-no-shell-escape", "-halt-on-error", "-interaction=batchmode", "resume.tex"],
                cwd=work,
                env={
                    "PATH": os.environ.get("PATH", os.defpath),
                    "HOME": directory,
                    "openin_any": "p",
                    "openout_any": "p",
                },
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=True,
            )
            return (work / "resume.pdf").read_bytes()
        except FileNotFoundError as error:
            raise PdfExportError(
                "PDF export requires XeLaTeX and the Lato font on the server.", 503,
            ) from error
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            raise PdfExportError("The PDF preview could not be typeset. Try downloading DOCX.") from error


def create_pdf(result: TailoringResponse) -> bytes:
    if len(result.tailored_text) > 50_000:
        raise PdfExportError("This draft is too large to preview as a PDF. Download DOCX for the full draft.")
    name, contact, sections = structured_resume(result.tailored_text)
    pdf = _compile(_document(name, contact, sections))
    if len(PdfReader(BytesIO(pdf)).pages) == 1:
        return pdf

    keywords = {
        item.term.casefold() for item in result.keyword_suggestions
        if item.status == "supported" and item.term.strip()
    }
    ranked = _rank_content(sections, keywords)
    low, high = 1, len(ranked)
    best = None
    while low <= high:
        count = (low + high) // 2
        draft = _select_content(sections, set(ranked[:count]))
        pdf = _compile(_document(name, contact, draft))
        if len(PdfReader(BytesIO(pdf)).pages) == 1:
            best = pdf
            low = count + 1
        else:
            high = count - 1
    if best is None:
        raise PdfExportError("A readable one-page PDF could not be prepared. Download DOCX for the full draft.")
    return best


def _rank_content(
    sections: dict[str, list[Block]], keywords: set[str],
) -> list[tuple[str, int, int]]:
    items = []
    for section, blocks in sections.items():
        for index, block in enumerate(blocks):
            items.append(((section, index, -1), block.text, block.entry or not block.text))
            seen = set()
            for number, text in enumerate(block.bullets):
                normalized = " ".join(text.casefold().split())
                if normalized not in seen:
                    items.append(((section, index, number), text, False))
                    seen.add(normalized)
    items.sort(key=lambda item: (
        not item[2], -sum(keyword in item[1].casefold() for keyword in keywords),
        max(0, item[0][2]),
    ))
    return [key for key, _, _ in items]


def _select_content(
    sections: dict[str, list[Block]], kept: set[tuple[str, int, int]],
) -> dict[str, list[Block]]:
    draft: dict[str, list[Block]] = {}
    for section, blocks in sections.items():
        for index, block in enumerate(blocks):
            bullets = [text for number, text in enumerate(block.bullets)
                       if (section, index, number) in kept]
            if bullets or (block.text and (section, index, -1) in kept):
                draft.setdefault(section, []).append(replace(block, bullets=bullets))
    return draft
