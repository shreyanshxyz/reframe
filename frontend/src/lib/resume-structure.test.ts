import { describe, expect, it } from "vitest";
import { parseResumeStructure } from "./resume-structure";

describe("parseResumeStructure", () => {
  it("splits the name, contact details, and sections", () => {
    const structure = parseResumeStructure(
      [
        "Alex Rivera",
        "♂phone +1 555 010 0100 ✉ alex@example.com /linkedin linkedin.com/in/alexrivera /github github.com/alexrivera",
        "Experience",
        "Laika AI Mar. 2024 – Jan. 2026",
        "Product Designer & Frontend Engineer Gurugram, IN",
        "• Led the frontend migration. Reduced LCP from 8s to 1s.",
        "Integrated chain APIs.",
      ].join("\n"),
    );

    expect(structure.name).toBe("Alex Rivera");
    expect(structure.contact).toEqual([
      "+1 555 010 0100",
      "alex@example.com",
      "linkedin.com/in/alexrivera",
      "github.com/alexrivera",
    ]);
    expect(structure.sections).toHaveLength(1);
    const [section] = structure.sections;
    expect(section.title).toBe("Experience");
    expect(section.blocks).toHaveLength(1);
    expect(section.blocks[0]).toMatchObject({
      entry: true,
      text: "Laika AI",
      date: "Mar. 2024 – Jan. 2026",
      subtitle: "Product Designer & Frontend Engineer",
      location: "Gurugram, IN",
    });
    expect(section.blocks[0].bullets).toEqual([
      "Led the frontend migration. Reduced LCP from 8s to 1s.",
      "Integrated chain APIs.",
    ]);
  });

  it("joins wrapped lines and keeps new items separate", () => {
    const structure = parseResumeStructure(
      [
        "Alex Rivera",
        "Experience",
        "Northwind Labs · 2021–2024",
        "• Led the migration to TypeScript with strict mode enabled,",
        "cutting build time by 40% across every package.",
        "Delivered the new design system",
        "to four product teams.",
        "Professional summary",
        "Product designer shipping research-led",
        "workflows for developer tools.",
      ].join("\n"),
    );

    const experience = structure.sections.find((section) => section.title === "Experience");
    expect(experience?.blocks[0].bullets).toEqual([
      "Led the migration to TypeScript with strict mode enabled, cutting build time by 40% across every package.",
      "Delivered the new design system to four product teams.",
    ]);
    const summary = structure.sections.find((section) => section.title === "Professional summary");
    expect(summary?.blocks.map((block) => block.text)).toEqual([
      "Product designer shipping research-led workflows for developer tools.",
    ]);
  });

  it("recognizes common bullet glyphs and a lone marker", () => {
    const structure = parseResumeStructure(
      "Alex Rivera\nExperience\nNorthwind Labs · 2021–2024\n• One\n– Two\n3. Three\n•\nFour\n",
    );

    expect(structure.sections[0].blocks[0].bullets).toEqual([
      "One",
      "Two",
      "Three",
      "Four",
    ]);
  });

  it("maps heading aliases and keeps project entries", () => {
    const structure = parseResumeStructure(
      [
        "Alex Rivera",
        "WORK EXPERIENCE",
        "Northwind Labs · 2021–2024",
        "Projects",
        "Neon | TypeScript, Electron, Rust",
        "• AI-native desktop file manager.",
        "Skills:",
        "Design: Figma, prototyping",
        "Unknown section title",
      ].join("\n"),
    );

    expect(structure.sections.map((section) => section.title)).toEqual([
      "Experience",
      "Projects",
      "Technical Skills",
    ]);
    expect(structure.sections[1].blocks[0]).toMatchObject({
      entry: true,
      text: "Neon | TypeScript, Electron, Rust",
    });
  });

  it("keeps the name fallback and empty contact for plain text", () => {
    const structure = parseResumeStructure("Alex Rivera\nJust a line of text.");

    expect(structure.name).toBe("Alex Rivera");
    expect(structure.contact).toEqual([]);
    expect(structure.sections[0].title).toBe("");
    expect(structure.sections[0].blocks[0].text).toBe("Just a line of text.");
  });
});
