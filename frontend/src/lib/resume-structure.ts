export type ResumeBlock = {
  text: string;
  date: string;
  subtitle: string;
  location: string;
  bullets: string[];
  entry: boolean;
};

export type ResumeSection = {
  title: string;
  blocks: ResumeBlock[];
};

export type ResumeStructure = {
  name: string;
  contact: string[];
  sections: ResumeSection[];
};

const SECTION_ORDER = [
  "Professional summary",
  "Education",
  "Experience",
  "Projects",
  "Technical Skills",
];
const EXTRA_SECTIONS = [
  "Certifications",
  "Awards",
  "Languages",
  "Publications",
  "Leadership",
  "Volunteer",
  "Interests",
  "Selected Keywords",
  "Achievements",
];
const SECTION_NAMES: Record<string, string> = {
  summary: "Professional summary",
  objective: "Professional summary",
  "work experience": "Experience",
  "professional experience": "Experience",
  employment: "Experience",
  skills: "Technical Skills",
  "relevant skills": "Technical Skills",
  ...Object.fromEntries(
    [...SECTION_ORDER, ...EXTRA_SECTIONS].map((title) => [title.toLowerCase(), title]),
  ),
};

const BULLET = /^(?:[•▪‣●○◦▫■□➢➤→]\s*|[-–—*·]\s+|\d{1,2}[.)]\s+)(.*)$/;
const DATE =
  /(?<!\w)(?:Expected\s+)?(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+)?(?:19|20)\d{2}(?:\s*[-–—]\s*(?:(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+)?(?:19|20)\d{2}|Present|Current))?$/i;
const LOCATION = /\s+([A-Z][\w.'-]*,\s*[A-Z]{2})$/;
const CONTACT_HINT = /@|(?:https?:\/\/|linkedin\.com|github\.com)|\+[\d ()-]{6,}/;
const CONTACT_MARKER = /♂\s*phone|✉|\/(?:linkedin|github)\s+(?=(?:linkedin|github)\.com)/i;
const TERMINAL_PUNCTUATION = [".", "!", "?", "…"];

function emptyBlock(): ResumeBlock {
  return { text: "", date: "", subtitle: "", location: "", bullets: [], entry: false };
}

function textBlock(text: string): ResumeBlock {
  return { ...emptyBlock(), text };
}

function entryBlock(text: string, date = ""): ResumeBlock {
  return { ...emptyBlock(), text, date, entry: true };
}

function heading(line: string): string | undefined {
  const base = line.replace(/:+$/, "").replace(/\s+\([^()]*\)$/, "");
  return SECTION_NAMES[base.toLowerCase()];
}

function contactParts(line: string): string[] {
  return line
    .split(CONTACT_MARKER)
    .map((part) => part.replace(/\s+/g, " ").trim())
    .filter(Boolean);
}

function continues(previous: string, line: string): boolean {
  const trimmed = previous.trimEnd();
  if (!trimmed) return false;
  return (
    !TERMINAL_PUNCTUATION.some((mark) => trimmed.endsWith(mark)) || !/^[A-Z]/.test(line)
  );
}

export function parseResumeStructure(text: string): ResumeStructure {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  const name = lines.shift() ?? "Resume";
  const contact: string[] = [];
  const sections: ResumeSection[] = [];
  let section: ResumeSection | undefined;
  let pendingMarker = "";

  for (let line of lines) {
    if (pendingMarker) {
      line = `${pendingMarker} ${line}`;
      pendingMarker = "";
    }
    const title = heading(line);
    if (title) {
      section = sections.find((candidate) => candidate.title === title);
      if (!section) {
        section = { title, blocks: [] };
        sections.push(section);
      }
      continue;
    }
    if (!section && CONTACT_HINT.test(line)) {
      contact.push(...contactParts(line));
      continue;
    }
    if (!section) {
      section = { title: "", blocks: [] };
      sections.push(section);
    }

    const blocks = section.blocks;
    const bullet = BULLET.exec(line);
    if (bullet) {
      const content = bullet[1].trim();
      if (!content) {
        pendingMarker = line;
        continue;
      }
      if (!blocks.length) blocks.push(emptyBlock());
      blocks[blocks.length - 1].bullets.push(content);
      continue;
    }

    const last = blocks[blocks.length - 1];
    const date = ["Education", "Experience", "Projects"].includes(section.title)
      ? DATE.exec(line)
      : null;
    if (date) {
      const label = line.slice(0, date.index).replace(/[\s·|,\-–—]+$/, "");
      blocks.push(entryBlock(label, date[0]));
    } else if (section.title === "Projects" && line.includes(" | ")) {
      blocks.push(entryBlock(line));
    } else if (last?.entry && last.date && !last.bullets.length && !last.subtitle) {
      const location = LOCATION.exec(line);
      last.subtitle = location ? line.slice(0, location.index).trim() : line;
      last.location = location ? location[1] : "";
    } else if (last?.bullets.length) {
      const index = last.bullets.length - 1;
      if (continues(last.bullets[index], line)) {
        last.bullets[index] = `${last.bullets[index]} ${line}`.trim();
      } else {
        last.bullets.push(line);
      }
    } else if (last && !last.entry && continues(last.text, line)) {
      last.text = `${last.text} ${line}`.trim();
    } else {
      blocks.push(textBlock(line));
    }
  }

  return { name, contact, sections };
}
