export type ResumeFormat = "pdf" | "docx";

export interface ParsedResume {
  filename: string;
  format: ResumeFormat;
  text: string;
}

export interface ResumeRevision {
  source_line: number;
  original_text: string;
  revised_text: string;
  rationale: string;
}

export interface KeywordSuggestion {
  term: string;
  status: "supported" | "not_found";
  source_line: number | null;
}

export interface TailoringResult {
  filename: string;
  format: ResumeFormat;
  role_title: string;
  tailored_text: string;
  revisions: ResumeRevision[];
  keyword_suggestions: KeywordSuggestion[];
}

export interface TailoringInput extends Omit<ParsedResume, "text"> {
  resume_text: string;
  job_description: string;
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "http://127.0.0.1:8000";

async function readError(response: Response): Promise<string> {
  const fallback = `The request failed (${response.status}). Try again.`;
  try {
    const body: unknown = await response.json();
    if (
      typeof body === "object" &&
      body !== null &&
      "detail" in body
    ) {
      const detail = body.detail;
      if (typeof detail === "string") return detail;
      if (Array.isArray(detail)) {
        return detail
          .map((item) =>
            typeof item === "object" && item !== null && "msg" in item
              ? String(item.msg)
              : "",
          )
          .filter(Boolean)
          .join(" ");
      }
    }
  } catch {
    return fallback;
  }
  return fallback;
}

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init);
  } catch {
    throw new Error(
      "Could not reach the Reframe API. Check that the backend is running and NEXT_PUBLIC_API_URL is correct.",
    );
  }
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as T;
}

export async function parseResumeFile(file: File): Promise<ParsedResume> {
  const form = new FormData();
  form.append("file", file);
  return requestJson<ParsedResume>("/api/resumes/parse", {
    method: "POST",
    body: form,
  });
}

export function tailorResume(input: TailoringInput): Promise<TailoringResult> {
  return requestJson<TailoringResult>("/api/resumes/tailor", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export async function exportResume(
  result: TailoringResult,
  format: ResumeFormat,
): Promise<Blob> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/resumes/export?format=${format}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(result),
    });
  } catch {
    throw new Error("Could not reach the Reframe API. Check that the backend is running.");
  }
  if (!response.ok) throw new Error(await readError(response));
  return response.blob();
}
