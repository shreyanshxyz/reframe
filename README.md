# Reframe

Reframe is a resume-tailoring workspace for job seekers. It accepts a PDF or DOCX resume and a pasted job description, then uses Groq to help reposition the applicant's existing experience without inventing qualifications. Users review every change against its source line and can download the result as DOCX or PDF.

![Reframe workspace](docs/reframe-workspace.png)

## Tech stack

| Layer          | Technology                                                    |
| -------------- | ------------------------------------------------------------- |
| Frontend       | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| Backend        | Python 3.12, FastAPI, Uvicorn                                 |
| Resume parsing | `pypdf` (PDF), `python-docx` (DOCX)                           |
| Exports        | `python-docx` (DOCX), XeLaTeX with Lato (PDF)                 |
| LLM            | Groq Chat Completions                                         |
| Tests          | `pytest`, `httpx`, Vitest + Testing Library                   |

## LLM provider and model

The backend calls Groq's OpenAI-compatible Chat Completions API directly with `httpx` (no agent framework).

- **Provider:** Groq
- **Default model:** `openai/gpt-oss-120b`
- **Configuration:** `GROQ_MODEL` (optional) and `GROQ_API_KEY` (required for live tailoring)

The model is asked for strict JSON: a role title, source-line revisions, and job-keyword suggestions. The backend then validates every revision against the numbered resume lines before returning anything to the browser. Keyword suggestions are marked `supported` only when the term actually appears on the cited resume line; everything else is reported as `not_found`.

## Features

Core requirements:

- Job description textarea with minimum-length validation.
- PDF/DOCX resume upload (8 MiB limit) with file name and size shown in the UI.
- Backend text extraction, with clear errors for unsupported, oversized, empty, or damaged files.
- LLM tailoring that repositions summary, skills, and experience lines against the job description.
- Source-linked review: each revision shows the original line, revised line, rationale, and resume line number.
- Keyword suggestions separating terms supported by the resume from missing terms.
- DOCX and PDF downloads generated on the backend.
- Graceful handling of missing configuration, provider errors, timeouts, and malformed model output.

Implemented extras:

- Original-versus-revised diff view for every change.
- Source-line citation validation to reject fabricated references.
- Conservative keyword evidence checking.

The one-page PDF opens in an in-app preview before downloading:

![Reframe PDF preview](docs/reframe-pdf-preview.png)

## Architecture

```mermaid
flowchart LR
  A["Next.js frontend<br/>App Router · TypeScript"] -->|"multipart upload + JSON"| B["FastAPI backend<br/>Python 3.12"]
  B --> C["Resume parser<br/>pypdf · python-docx"]
  B --> D["Groq Chat Completions<br/>openai/gpt-oss-120b"]
  D -->|"structured JSON"| B
  B -->|"validated, source-linked result"| A
  B --> E["Exporters<br/>python-docx · XeLaTeX"]
  E -->|"DOCX / PDF"| A
```

The browser calls the Python API directly. Groq credentials stay on the backend, and neither the resume nor the job description is persisted.

## Project structure

```text
reframe/
├── backend/
│   ├── app/
│   │   ├── main.py        # FastAPI routes and CORS
│   │   ├── parsing.py     # PDF/DOCX extraction and validation
│   │   ├── tailoring.py   # Groq request, prompt, and response validation
│   │   ├── exports.py     # DOCX/PDF generation
│   │   └── schemas.py     # API data models
│   ├── tests/
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/app/           # Workspace UI and styles
│   ├── src/lib/           # Typed API client
│   └── .env.example
├── render.yaml            # Render blueprint for the API
└── README.md
```

## Local development

Requirements: Node.js 20.9+, npm, Python 3.12+, and `uv`. A Groq API key is needed for live tailoring, not for parsing or exports.

Quick start:

1. Install dependencies: `cd frontend && npm install`, then `cd ../backend && uv sync --dev`.
2. Create the environment files: `cp backend/.env.example backend/.env` and `cp frontend/.env.example frontend/.env.local`.
3. Put your Groq key in `backend/.env` as `GROQ_API_KEY`.
4. Start the backend: `cd backend && uv run uvicorn app.main:app --reload --port 8000 --env-file .env`.
5. Start the frontend in another terminal: `cd frontend && npm run dev`.
6. Open <http://localhost:3000>.

For PDF export and its integration tests, install XeLaTeX, the `fullpage`, `titlesec`, and `enumitem` LaTeX packages, and the system Lato font. On Debian/Ubuntu, install `texlive-xetex` and `fonts-lato`. The backend Dockerfile installs these dependencies automatically.

To run the backend with Docker instead of installing LaTeX locally, run from the repository root after configuring `backend/.env`:

```bash
docker build -t reframe-api backend
docker run --rm --env-file backend/.env -p 127.0.0.1:8000:8000 reframe-api
```

```bash
# Frontend dependencies
cd frontend
npm install

# Backend dependencies
cd ../backend
uv sync --dev

# Environment files
cp .env.example .env
cp ../frontend/.env.example ../frontend/.env.local
```

Add your key to `backend/.env`:

```dotenv
GROQ_API_KEY=your_key_here
GROQ_MODEL=openai/gpt-oss-120b
FRONTEND_ORIGIN=http://localhost:3000
```

Never put the Groq key in a frontend environment file. Run the backend:

```bash
cd backend
uv run uvicorn app.main:app --reload --port 8000 --env-file .env
```

Run the frontend in another terminal:

```bash
cd frontend
npm run dev
```

Open <http://localhost:3000>. Uploading and parsing a resume works without an API key; tailoring shows a clear configuration error until `GROQ_API_KEY` is set.

## Environment variables

| Variable              | Location | Required                | Default                 | Purpose                                      |
| --------------------- | -------- | ----------------------- | ----------------------- | -------------------------------------------- |
| `GROQ_API_KEY`        | backend  | Yes, for live tailoring | —                       | Groq credential; never expose to the browser |
| `GROQ_MODEL`          | backend  | No                      | `openai/gpt-oss-120b`   | Chat-completions model                       |
| `FRONTEND_ORIGIN`     | backend  | No                      | `http://localhost:3000` | Allowed CORS origin                          |
| `NEXT_PUBLIC_API_URL` | frontend | No                      | `http://127.0.0.1:8000` | Deployed backend URL                         |

## API

| Method | Path                                   | Purpose                                           |
| ------ | -------------------------------------- | ------------------------------------------------- |
| `GET`  | `/health`                              | Health check                                      |
| `POST` | `/api/resumes/parse`                   | Extract text from a PDF/DOCX upload               |
| `POST` | `/api/resumes/tailor`                  | Tailor parsed text to a job description with Groq |
| `POST` | `/api/resumes/export?format=docx\|pdf` | Generate a downloadable document                  |

## Tests and checks

```bash
cd backend && uv run pytest
cd frontend && npm test && npm run lint && npm run build
```

The backend suite covers parsing, tailoring validation/error paths, and both export formats. The frontend suite covers the empty workspace, theme switching, upload/tailoring, parser errors, and exports.

## AI tools used

- **SubQ Savant** (Subquadratic) running in **OpenCode** as the coding agent.
- **Superpowers** skill set for workflow discipline: brainstorming, systematic debugging, test-driven development, and verification before completion.
- **Impeccable** design skill for the frontend direction, critique, and quality checks.
- **Groq** (`openai/gpt-oss-120b`) is the runtime LLM the product calls; it is not a development tool.

## Notes

- All screenshots and examples use a synthetic resume; no personal data is committed.
- Secrets live only in `backend/.env`, which is gitignored. `.env.example` files contain placeholders only.
- The PDF is condensed to one page by removing lower-priority bullets and entries, never by shrinking the type. The DOCX keeps the full draft.
- The Docker image is the simplest way to run PDF export locally because it bundles XeLaTeX and Lato.

## Deployment

The app is designed to run as two services: Next.js on Vercel and FastAPI on Render (or any Docker host such as Railway or Cloud Run).

### Backend on Render

1. Push the repository to GitHub.
2. In Render, create a Blueprint from `render.yaml` (or a Docker web service with context `backend` and Dockerfile `backend/Dockerfile`).
3. Set `GROQ_API_KEY` and `FRONTEND_ORIGIN` (the deployed frontend URL, e.g. `https://reframe.vercel.app`).
4. Deploy and confirm `https://<service>.onrender.com/health` returns `{"status":"ok"}`.

Free instances may sleep when idle, so the first request can be slow.

### Frontend on Vercel

1. Import the repository in Vercel and set the root directory to `frontend`.
2. Add `NEXT_PUBLIC_API_URL=https://<service>.onrender.com`.
3. Deploy.

`NEXT_PUBLIC_API_URL` is baked in at build time, so redeploy after changing it. `FRONTEND_ORIGIN` on the backend must exactly match the deployed frontend origin, or the browser will block the API calls.

## Known limitations and trade-offs

- Scanned/image-only PDFs are rejected because there is no OCR; extraction requires embedded text.
- **Preview one-page PDF** compiles an adaptation of [Audric Serador’s SWE Resume Template](https://www.overleaf.com/latex/templates/swe-resume-template/bznbzdprjfyy) (CC BY 4.0). If the draft overflows, the PDF keeps higher-priority content while retaining the template’s font sizes. The PDF download uses the exact previewed file; DOCX keeps the full draft.
- Nothing is persisted: no accounts, history, or saved versions. Refreshing loses the session by design.
- The LLM proposes edits, but quality varies by model and job description; every change requires human review.
- Keyword support uses a case-insensitive substring check against the cited line. It is conservative: a semantically relevant term phrased differently is reported as missing.
- Revisions replace existing lines; the app does not reorder sections or bullets.
- Groq free-tier rate limits and cold starts affect availability and latency.
- The frontend and backend are separate deployments; CORS misconfiguration is the most common deployment failure.

## Privacy

Resume and job-description content is processed in memory and sent to Groq for tailoring. Do not use real personal documents in development or tests. No uploaded document is stored by the application.
