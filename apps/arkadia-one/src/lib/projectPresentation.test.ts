import { describe, expect, it } from "vitest";
import type { ProjectRef } from "../canonical";
import {
  UNNAMED_PROJECT_LABEL,
  UNREPORTED_STATUS_LABEL,
  buildProjectCards,
  normalizeProjectDescription,
  normalizeProjectName,
  normalizeProjectStatus,
  shortProjectId,
} from "./projectPresentation";

function project(overrides: Partial<ProjectRef>): ProjectRef {
  return { id: "PRJ-1", name: "Project", status: "active", ...overrides };
}

describe("project name normalisation", () => {
  it.each([undefined, null, "", "   ", "\n\t "])("replaces %p with a readable fallback", (name) => {
    expect(normalizeProjectName(name)).toBe(UNNAMED_PROJECT_LABEL);
  });

  it("collapses surrounding and repeated whitespace without changing case", () => {
    expect(normalizeProjectName("  Alpha   Beta  ")).toBe("Alpha Beta");
  });

  it("keeps a real name verbatim apart from whitespace", () => {
    expect(normalizeProjectName("Nimbus Atlas")).toBe("Nimbus Atlas");
  });
});

describe("project status and description normalisation", () => {
  it("keeps the reported status and only replaces a missing value", () => {
    expect(normalizeProjectStatus("active")).toBe("active");
    expect(normalizeProjectStatus("  archived ")).toBe("archived");
    expect(normalizeProjectStatus(undefined)).toBe(UNREPORTED_STATUS_LABEL);
    expect(normalizeProjectStatus("   ")).toBe(UNREPORTED_STATUS_LABEL);
  });

  it("never invents a description", () => {
    expect(normalizeProjectDescription(undefined)).toBeNull();
    expect(normalizeProjectDescription("   ")).toBeNull();
    expect(normalizeProjectDescription("  A real description ")).toBe("A real description");
  });
});

describe("short project identifiers", () => {
  it("is stable for the same id", () => {
    const id = "2d9c9a40-7c73-4b9d-9c0e-71a4b6f2c8e1";
    expect(shortProjectId(id)).toBe(shortProjectId(id));
  });

  it("shortens long identifiers and leaves short ones intact", () => {
    const id = "2d9c9a40-7c73-4b9d-9c0e-71a4b6f2c8e1";
    expect(shortProjectId(id)).toBe("f2c8e1");
    expect(shortProjectId("PRJ-1")).toBe("PRJ-1");
  });

  it("distinguishes different records that share a long prefix", () => {
    expect(shortProjectId("project-aaaaaa-000001")).not.toBe(
      shortProjectId("project-aaaaaa-000002"),
    );
  });
});

describe("duplicate project names", () => {
  it("keeps identical names as separate, distinguishable cards", () => {
    const cards = buildProjectCards([
      project({ id: "2d9c9a40-7c73-4b9d-9c0e-71a4b6f2c8e1", name: "Aurora" }),
      project({ id: "8f1b2c33-1d22-4f0a-9a11-9e7d5b4c3a10", name: "Aurora" }),
    ]);

    expect(cards).toHaveLength(2);
    expect(cards[0].project.id).not.toBe(cards[1].project.id);
    expect(cards.every((card) => card.displayName === "Aurora")).toBe(true);
    expect(cards.every((card) => card.duplicateName)).toBe(true);
    expect(cards[0].shortId).not.toBe(cards[1].shortId);
  });

  it("detects duplicates case-insensitively and after whitespace collapse", () => {
    const cards = buildProjectCards([
      project({ id: "PRJ-1", name: "Aurora" }),
      project({ id: "PRJ-2", name: "  aurora  " }),
    ]);
    expect(cards.map((card) => card.duplicateName)).toEqual([true, true]);
  });

  it("does not mark a unique name as duplicate", () => {
    const cards = buildProjectCards([project({ id: "PRJ-1", name: "Aurora" })]);
    expect(cards[0].duplicateName).toBe(false);
  });

  it("disambiguates multiple unnamed projects with the fallback label", () => {
    const cards = buildProjectCards([
      project({ id: "11111111-1111-1111-1111-111111111111", name: "  " }),
      project({ id: "22222222-2222-2222-2222-222222222222", name: "" }),
    ]);
    expect(cards.map((card) => card.displayName)).toEqual([
      UNNAMED_PROJECT_LABEL,
      UNNAMED_PROJECT_LABEL,
    ]);
    expect(cards.every((card) => card.duplicateName)).toBe(true);
    expect(cards[0].shortId).not.toBe(cards[1].shortId);
  });

  it("retains the full id on the card for technical disclosure", () => {
    const id = "2d9c9a40-7c73-4b9d-9c0e-71a4b6f2c8e1";
    const [card] = buildProjectCards([project({ id })]);
    expect(card.project.id).toBe(id);
    expect(card.shortId).not.toBe(id);
  });
});
