/**
 * Contract tests for the Files and Activity panel stylesheet.
 *
 * The panels are styled by files-activity.css on top of the flagship tokens.
 * These tests lock in the two accessibility guarantees the stylesheet owns:
 * a visible keyboard focus ring on the interactive controls, and motion
 * disabled under prefers-reduced-motion.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "./files-activity.css"), "utf8");

describe("files and activity panel stylesheet", () => {
  it("gives the interactive controls a visible focus indicator", () => {
    expect(css).toMatch(/\.file-row-open:focus-visible/);
    expect(css).toMatch(/\.file-delete:focus-visible/);
    expect(css).toMatch(/\.files-search input:focus-visible/);
    expect(css).toMatch(/\.files-actions button:focus-visible/);
    expect(css).toMatch(/outline:\s*2px solid var\(--gold\)/);
    expect(css).not.toMatch(/outline:\s*none/);
  });

  it("disables animation and transition under prefers-reduced-motion", () => {
    const block = /@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{([\s\S]*?)\n\}/.exec(css);
    expect(block).toBeTruthy();
    const body = block![1];
    expect(body).toContain(".files-workspace");
    expect(body).toContain(".lens");
    expect(body).toMatch(/animation:\s*none/);
    expect(body).toMatch(/transition:\s*none/);
  });

  it("uses the flagship tokens and one type family", () => {
    expect(css).toContain("var(--font-sans)");
    expect(css).toContain("var(--line-subtle)");
    expect(css).toContain("var(--text-strong)");
    expect(css).not.toMatch(/#[0-9a-fA-F]{3,6}\b/);
  });
});
