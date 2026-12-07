import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { parseResumeStructure } from "@/lib/resume-structure";
import { ResumeDocument } from "./resume-document";

afterEach(cleanup);

const RESUME_TEXT = [
  "Alex Rivera",
  "♂phone +1 555 010 0100 ✉ alex@example.com /linkedin linkedin.com/in/alexrivera",
  "Experience",
  "Northwind Labs · 2021–2024",
  "Senior Engineer Chicago, IL",
  "• Led the migration to TypeScript.",
  "• Shipped a shared component library.",
  "Technical Skills",
  "Languages: TypeScript, Python",
].join("\n");

describe("ResumeDocument", () => {
  it("renders the resume as a structured document", () => {
    render(<ResumeDocument structure={parseResumeStructure(RESUME_TEXT)} />);

    expect(screen.getByRole("heading", { name: "Alex Rivera" })).toBeTruthy();
    expect(screen.getByText("+1 555 010 0100")).toBeTruthy();
    expect(screen.getByText("alex@example.com")).toBeTruthy();
    expect(screen.getByText("linkedin.com/in/alexrivera")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Experience" })).toBeTruthy();
    expect(screen.getByText("Northwind Labs")).toBeTruthy();
    expect(screen.getByText("2021–2024")).toBeTruthy();
    expect(screen.getByText("Senior Engineer")).toBeTruthy();
    expect(screen.getByText("Chicago, IL")).toBeTruthy();
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Led the migration to TypeScript.",
      "Shipped a shared component library.",
    ]);
    expect(screen.getByRole("heading", { name: "Technical Skills" })).toBeTruthy();
    expect(screen.getByText("Languages:")).toBeTruthy();
    expect(screen.getByText(/TypeScript, Python/)).toBeTruthy();
  });
});
