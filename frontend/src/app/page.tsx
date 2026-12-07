"use client";

import { ChangeEvent, MouseEvent, useEffect, useRef, useState } from "react";
import {
  exportResume,
  KeywordSuggestion,
  parseResumeFile,
  ResumeFormat,
  TailoringResult,
  tailorResume,
} from "@/lib/reframe-api";
import { parseResumeStructure } from "@/lib/resume-structure";
import { ResumeDocument } from "./resume-document";

type BusyState = "parsing" | "tailoring" | ResumeFormat | null;
type StatusKind = "info" | "success" | "error";

function DownloadIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
      <path d="M10 2.75v9.5m0 0 3.5-3.5M10 12.25l-3.5-3.5M3.75 13v3.25h12.5V13" />
    </svg>
  );
}

function ThemeIcon({ theme }: { theme: "light" | "dark" }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
      {theme === "light" ? (
        <path d="M3 10a7 7 0 1 0 14 0 7 7 0 0 0-14 0Zm7-9v2m0 14v2m9-9h-2M3 10H1m15.36-6.36-1.42 1.42M5.06 14.94l-1.42 1.42m12.72 0-1.42-1.42M5.06 5.06 3.64 3.64" />
      ) : (
        <path d="M17.2 12.1A7.5 7.5 0 0 1 7.9 2.8a7.5 7.5 0 1 0 9.3 9.3Z" />
      )}
    </svg>
  );
}

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function KeywordList({ suggestions }: { suggestions: KeywordSuggestion[] }) {
  return (
    <section className="resume-section keyword-section">
      <h4>Job keywords</h4>
      <p className="keyword-intro">
        Suggestions are checked against the resume. Add missing terms only when
        they reflect your experience.
      </p>
      <ul className="keyword-list">
        {suggestions.map((suggestion) => (
          <li key={`${suggestion.term}-${suggestion.status}`}>
            <span className="keyword-term">{suggestion.term}</span>
            <span className="keyword-evidence">
              {suggestion.status === "supported"
                ? `Supported in resume · line ${suggestion.source_line}`
                : "Not found in resume"}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Home() {
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [resumeName, setResumeName] = useState<string | null>(null);
  const [resumeSize, setResumeSize] = useState<number | null>(null);
  const [parsedResume, setParsedResume] = useState<{
    filename: string;
    format: ResumeFormat;
    text: string;
  } | null>(null);
  const [jobDescription, setJobDescription] = useState(
    "Product Designer\n\nImprove core workflows with product and engineering. Contribute to a shared design system. Use research and product data to guide decisions.",
  );
  const [result, setResult] = useState<TailoringResult | null>(null);
  const [pdfPreview, setPdfPreview] = useState<string | null>(null);
  const pdfDialog = useRef<HTMLDialogElement>(null);
  const pdfTrigger = useRef<HTMLButtonElement>(null);
  const [busy, setBusy] = useState<BusyState>(null);
  const [status, setStatus] = useState("");
  const [statusKind, setStatusKind] = useState<StatusKind>("info");

  useEffect(() => {
    if (!pdfPreview) return;
    const dialog = pdfDialog.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => URL.revokeObjectURL(pdfPreview);
  }, [pdfPreview]);

  function setMessage(message: string, kind: StatusKind = "info") {
    setStatus(message);
    setStatusKind(kind);
  }

  function toggleTheme(event: MouseEvent<HTMLButtonElement>) {
    const nextTheme = theme === "light" ? "dark" : "light";
    const applyTheme = () => {
      setTheme(nextTheme);
      document.documentElement.dataset.theme = nextTheme;
    };

    const reduceMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!document.startViewTransition || reduceMotion) {
      applyTheme();
      return;
    }

    const rect = event.currentTarget.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const radius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y),
    );

    const transition = document.startViewTransition(applyTheme);
    transition.ready
      .then(() => {
        document.documentElement.animate(
          {
            clipPath: [
              `circle(0px at ${x}px ${y}px)`,
              `circle(${radius}px at ${x}px ${y}px)`,
            ],
          },
          {
            duration: 520,
            easing: "cubic-bezier(0.22, 1, 0.36, 1)",
            pseudoElement: "::view-transition-new(root)",
          },
        );
      })
      .catch(() => {
        return;
      });
  }

  async function handleResumeSelection(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;

    setResumeName(file.name);
    setResumeSize(file.size);
    setParsedResume(null);
    setResult(null);
    setPdfPreview(null);

    if (file.size > 8 * 1024 * 1024) {
      setMessage("The resume must be 8 MiB or smaller.", "error");
      return;
    }
    if (!/\.(pdf|docx)$/i.test(file.name)) {
      setMessage("Choose a PDF or DOCX resume.", "error");
      return;
    }

    setBusy("parsing");
    setMessage("Parsing the resume…");
    try {
      const parsed = await parseResumeFile(file);
      setParsedResume(parsed);
      setMessage(
        "Resume parsed. Its text is held in memory and is not saved.",
        "success",
      );
    } catch (error) {
      setMessage(
        getErrorMessage(error, "The resume could not be parsed."),
        "error",
      );
    } finally {
      setBusy(null);
    }
  }

  async function handleTailorResume() {
    if (!parsedResume) {
      setMessage("Choose and parse a PDF or DOCX resume first.", "error");
      return;
    }
    if (jobDescription.trim().length < 20) {
      setMessage(
        "Enter a job description with at least 20 characters.",
        "error",
      );
      return;
    }

    setBusy("tailoring");
    setMessage("Tailoring your resume with Groq…");
    try {
      const tailored = await tailorResume({
        filename: parsedResume.filename,
        format: parsedResume.format,
        resume_text: parsedResume.text,
        job_description: jobDescription.trim(),
      });
      setResult(tailored);
      setPdfPreview(null);
      setMessage(
        "Draft ready. Review each change and verify it before use.",
        "success",
      );
    } catch (error) {
      setMessage(
        getErrorMessage(error, "The resume could not be tailored."),
        "error",
      );
    } finally {
      setBusy(null);
    }
  }

  async function handleExport(format: ResumeFormat) {
    if (!result) return;
    if (format === "pdf" && pdfPreview && pdfDialog.current) {
      pdfDialog.current.showModal();
      return;
    }
    setBusy(format);
    setMessage(
      format === "pdf"
        ? "Preparing your one-page preview…"
        : "Preparing your DOCX…",
    );
    try {
      const blob = await exportResume(result, format);
      const url = URL.createObjectURL(blob);
      if (format === "pdf") {
        setPdfPreview(url);
        setMessage("One-page PDF ready to review.", "success");
        return;
      }
      const link = document.createElement("a");
      link.href = url;
      link.download = `reframe-tailored-resume.${format}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setMessage(`${format.toUpperCase()} download started.`, "success");
    } catch (error) {
      setMessage(
        getErrorMessage(error, "The resume could not be exported."),
        "error",
      );
    } finally {
      setBusy(null);
    }
  }

  const canTailor =
    parsedResume !== null &&
    jobDescription.trim().length >= 20 &&
    busy === null;

  return (
    <main className="workspace">
      <header className="topbar">
        <a
          className="wordmark"
          href="#workspace"
          aria-label="Reframe workspace"
        >
          reframe
        </a>
        <div className="topbar-actions">
          <button
            className="theme-toggle"
            type="button"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
          >
            <span className="theme-icon">
              <ThemeIcon theme={theme} />
            </span>
          </button>
        </div>
      </header>

      <div className="workspace-grid" id="workspace">
        <aside className="source-panel" aria-label="Resume and job description">
          <div className="panel-heading">
            <h1>Tailor your resume</h1>
          </div>

          <section className="input-section">
            <div className="section-heading">
              <h2>Your resume</h2>
              <span className="format-note">PDF or DOCX · max 8 MiB</span>
            </div>
            <label className="file-picker">
              {resumeName && (
                <span className="file-mark" aria-hidden="true">
                  {resumeName.toLowerCase().endsWith(".pdf") ? "PDF" : "DOCX"}
                </span>
              )}
              <span className="file-copy">
                <strong>{resumeName ?? "No resume selected"}</strong>
                <small>
                  {resumeSize !== null
                    ? `${formatFileSize(resumeSize)} · `
                    : ""}
                  {parsedResume
                    ? "Parsed by your Reframe API · not saved"
                    : "Choose a file to parse and tailor"}
                </small>
              </span>
              <span className="browse-label">
                {busy === "parsing" ? "Parsing…" : "Browse"}
              </span>
              <input
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                onChange={handleResumeSelection}
                aria-label="Choose a resume file"
                disabled={busy !== null}
              />
            </label>
          </section>

          <section className="input-section job-section">
            <div className="section-heading">
              <h2>Job description</h2>
              <span className="format-note">Editable example</span>
            </div>
            <label className="visually-hidden" htmlFor="job-description">
              Job description text
            </label>
            <textarea
              id="job-description"
              value={jobDescription}
              onChange={(event) => setJobDescription(event.target.value)}
              maxLength={20_000}
              spellCheck={false}
            />
          </section>

          <button
            className="button button-primary tailor-button"
            type="button"
            onClick={handleTailorResume}
            disabled={!canTailor}
          >
            {busy === "tailoring"
              ? "Tailoring…"
              : parsedResume
                ? "Tailor resume with Groq"
                : "Upload a resume to begin"}
            {busy !== "tailoring" && (
              <svg
                className="tailor-icon"
                aria-hidden="true"
                viewBox="0 0 16 16"
                fill="none"
              >
                <path d="M4 12 12 4M5 4h7v7" />
              </svg>
            )}
          </button>
          <p className="privacy-note">
            Resume text and job description are sent to Groq for tailoring.
            Nothing is stored.
          </p>
          <p
            className={`status-message ${statusKind}`}
            role="status"
            aria-live="polite"
          >
            {status}
          </p>
        </aside>

        <section className="result-panel" aria-labelledby="result-title">
          <div className="result-header">
            <div>
              <div className="result-title-row">
                <h2 id="result-title">Tailored resume</h2>
              </div>
              <p>{result?.role_title ?? "Upload a resume to create a draft"}</p>
            </div>
            <div
              className="export-actions"
              aria-label="Download tailored resume"
            >
              <button
                className="button button-secondary"
                type="button"
                onClick={() => void handleExport("docx")}
                disabled={!result || busy !== null}
              >
                <DownloadIcon />
                Download DOCX
              </button>
              <button
                className="button button-secondary"
                type="button"
                onClick={() => void handleExport("pdf")}
                disabled={!result || busy !== null}
                ref={pdfTrigger}
                aria-haspopup="dialog"
              >
                <DownloadIcon />
                Preview one-page PDF
              </button>
            </div>
          </div>

          {pdfPreview && (
            <dialog
              ref={pdfDialog}
              className="pdf-preview"
              aria-labelledby="pdf-preview-title"
              aria-describedby="pdf-preview-description"
              onClose={() => pdfTrigger.current?.focus()}
            >
              <header className="pdf-preview-header">
                <div>
                  <h3 id="pdf-preview-title">Your one-page PDF</h3>
                  <p id="pdf-preview-description">
                    Some content may be omitted to fit. The full draft is
                    available as DOCX.
                  </p>
                </div>
                <button
                  className="button button-secondary pdf-preview-close"
                  type="button"
                  aria-label="Close preview"
                  onClick={() => pdfDialog.current?.close()}
                >
                  <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
                    <path d="m5 5 10 10M15 5 5 15" />
                  </svg>
                </button>
              </header>
              <iframe title="One-page resume preview" src={pdfPreview} />
              <footer className="pdf-preview-actions">
                <a
                  className="button button-secondary"
                  href={pdfPreview}
                  target="_blank"
                  rel="noopener"
                >
                  Open in new tab
                  <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
                    <path d="M11 4h5v5M16 4l-7 7m0-6H4v11h11v-5" />
                  </svg>
                </a>
                <a
                  className="button button-primary"
                  href={pdfPreview}
                  download="reframe-tailored-resume.pdf"
                >
                  <DownloadIcon />
                  Download PDF
                </a>
              </footer>
            </dialog>
          )}

          {result ? (
            <article
              className="resume-paper"
              aria-label="Tailored resume preview"
            >
              <div className="resume-identity">
                <div>
                  <h3>{result.filename}</h3>
                  <p>{result.role_title}</p>
                </div>
              </div>

              <section className="resume-section full-resume-section" aria-label="Tailored resume text">
                <ResumeDocument structure={parseResumeStructure(result.tailored_text)} />
              </section>
              <section className="resume-section experience-section">
                <div className="resume-section-heading">
                  <h4>Review suggested changes</h4>
                  <span>{result.revisions.length} source-linked revisions</span>
                </div>
                {result.revisions.length ? (
                  result.revisions.map((revision, index) => (
                    <RevisionDisclosure
                      key={`${revision.source_line}-${index}`}
                      revision={revision}
                      index={index}
                    />
                  ))
                ) : (
                  <p>No resume lines needed rewriting for this opportunity.</p>
                )}
              </section>

              <KeywordList suggestions={result.keyword_suggestions} />
            </article>
          ) : (
            <div className="empty-result">
              <h3>Your tailored draft will appear here</h3>
              <p>
                Upload a PDF or DOCX resume, then review each suggested edit
                against its source.
              </p>
            </div>
          )}

          <p className="result-disclaimer">
            {result
              ? "AI suggestions can be wrong. Confirm every edit and keyword against your experience before downloading."
              : "Your resume and job description stay in memory and are only sent to Groq when you tailor."}
          </p>
        </section>
      </div>
    </main>
  );
}

function RevisionDisclosure({
  revision,
  index,
}: {
  revision: TailoringResult["revisions"][number];
  index: number;
}) {
  return (
    <details className="revision" open={index === 0}>
      <summary>
        <span className="revision-indicator" aria-hidden="true">
          {index + 1}
        </span>
        <span className="revision-text">{revision.revised_text}</span>
        <span className="revision-source">
          RESUME LINE {revision.source_line}
        </span>
        <span className="disclosure" aria-hidden="true" />
      </summary>
      <div className="comparison">
        <div className="comparison-cell original-cell">
          <span className="cell-label">
            ORIGINAL · LINE {revision.source_line}
          </span>
          <p>{revision.original_text}</p>
        </div>
        <div className="comparison-cell revised-cell">
          <span className="cell-label">REVISED</span>
          <p>{revision.revised_text}</p>
        </div>
        <div className="reason">
          <span className="reason-label">WHY THIS CHANGE</span>
          <p>{revision.rationale}</p>
          <span className="source-note">
            Based on resume line {revision.source_line}
          </span>
        </div>
      </div>
    </details>
  );
}
