import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import Home from "./page";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Reframe workspace", () => {
  it("starts empty without a placeholder resume", () => {
    render(<Home />);

    expect(screen.queryByText("Jordan Ellis")).toBeNull();
    expect(screen.queryByText("SYNTHETIC RESULT")).toBeNull();
    expect(screen.getByText("Tailored resume")).toBeTruthy();
    expect(screen.getByText("Your tailored draft will appear here")).toBeTruthy();
    expect(screen.getByText("No resume selected")).toBeTruthy();
  });

  it("can switch between light and dark themes", async () => {
    const user = userEvent.setup();
    render(<Home />);

    const themeButton = screen.getByRole("button", { name: /switch to dark mode/i });
    await user.click(themeButton);

    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(screen.getByRole("button", { name: /switch to light mode/i })).toBeTruthy();
  });

  it("parses an uploaded resume and requests source-linked tailoring", async () => {
    const user = userEvent.setup();
    const parsed = {
      filename: "resume.docx",
      format: "docx",
      text: "Jordan Lee\nWorked on account setup and made it easier to use.",
    };
    const tailored = {
      filename: parsed.filename,
      format: parsed.format,
      role_title: "Product Designer",
      tailored_text: "Jordan Lee\nImproved account setup workflows.",
      revisions: [
        {
          source_line: 2,
          original_text: "Worked on account setup and made it easier to use.",
          revised_text: "Improved account setup workflows.",
          rationale: "Makes the existing workflow work clearer.",
        },
      ],
      keyword_suggestions: [
        { term: "account setup", status: "supported", source_line: 2 },
        { term: "Figma", status: "not_found", source_line: null },
      ],
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify(parsed), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(tailored), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<Home />);

    await user.upload(
      screen.getByLabelText(/choose a resume file/i),
      new File(["resume"], "resume.docx", { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" }),
    );
    await waitFor(() => expect(screen.getByText("resume.docx")).toBeTruthy());
    expect(screen.getByText(/6 B/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: /tailor resume with groq/i }));

    await waitFor(() =>
      expect(
        within(screen.getByRole("region", { name: /tailored resume text/i })).getByText(
          "Improved account setup workflows.",
        ),
      ).toBeTruthy(),
    );
    expect(screen.getAllByText("Improved account setup workflows.").length).toBeGreaterThan(1);
    expect(screen.getByText(/supported in resume/i)).toBeTruthy();
    expect(screen.getByText(/not found in resume/i)).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1][0]).toContain("/api/resumes/tailor");
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toMatchObject({
      resume_text: parsed.text,
      job_description: expect.stringContaining("Product Designer"),
    });
  });

  it("shows parser errors and lets the user recover", async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "The PDF file is invalid or damaged." }), {
          status: 422,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    render(<Home />);

    await user.upload(
      screen.getByLabelText(/choose a resume file/i),
      new File(["not a pdf"], "resume.pdf", { type: "application/pdf" }),
    );

    expect(
      await screen.findByText("The PDF file is invalid or damaged."),
    ).toBeTruthy();
    expect(
      (screen.getByRole("button", {
        name: /upload a resume to begin/i,
      }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it("exports the current result in both supported formats", async () => {
    const user = userEvent.setup();
    const parsed = {
      filename: "resume.docx",
      format: "docx",
      text: "Jordan Lee\nBuilt reporting tools.",
    };
    const tailored = {
      filename: parsed.filename,
      format: parsed.format,
      role_title: "Product Designer",
      tailored_text: parsed.text,
      revisions: [],
      keyword_suggestions: [],
    };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(parsed))
      .mockResolvedValueOnce(jsonResponse(tailored))
      .mockImplementation(() =>
        Promise.resolve(new Response(new Blob(["document"]), { status: 200 })),
      );
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", {
      ...URL,
      createObjectURL: vi.fn(() => "blob:resume"),
      revokeObjectURL: vi.fn(),
    });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    render(<Home />);

    await user.upload(
      screen.getByLabelText(/choose a resume file/i),
      new File(["resume"], "resume.docx", {
        type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      }),
    );
    await user.click(screen.getByRole("button", { name: /tailor resume with groq/i }));
    await waitFor(() =>
      expect(
        (screen.getByRole("button", { name: /download docx/i }) as HTMLButtonElement)
          .disabled,
      ).toBe(false),
    );

    await user.click(screen.getByRole("button", { name: /download docx/i }));
    await waitFor(() => expect(click).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("link", { name: /download pdf/i })).toBeNull();
    const showModal = vi.fn(function (this: HTMLDialogElement) {
      this.open = true;
    });
    const close = vi.fn(function (this: HTMLDialogElement) {
      this.open = false;
      this.dispatchEvent(new Event("close"));
    });
    Object.defineProperties(HTMLDialogElement.prototype, {
      showModal: { configurable: true, value: showModal },
      close: { configurable: true, value: close },
    });
    await user.click(screen.getByRole("button", { name: /preview one-page pdf/i }));
    const download = await screen.findByRole("link", { name: /download pdf/i });
    expect(screen.getByRole("dialog", { name: /your one-page pdf/i })).toBeTruthy();
    expect(showModal).toHaveBeenCalledOnce();
    expect(download.getAttribute("href")).toBe("blob:resume");
    expect(screen.getByTitle("One-page resume preview").getAttribute("src")).toBe(
      download.getAttribute("href"),
    );
    expect(click).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole("button", { name: /close preview/i }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(screen.getByRole("button", { name: /preview one-page pdf/i }));
    expect(showModal).toHaveBeenCalledTimes(2);

    expect(fetchMock).toHaveBeenCalledTimes(4);
    expect(fetchMock.mock.calls[2][0]).toContain("format=docx");
    expect(fetchMock.mock.calls[3][0]).toContain("format=pdf");
  });
});
