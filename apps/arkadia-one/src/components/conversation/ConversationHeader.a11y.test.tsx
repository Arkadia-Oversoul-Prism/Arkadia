/**
 * Keyboard-focus and reduced-motion regression tests for the conversation
 * header and the activity pill.
 *
 * The header and pill are read-only status surfaces, so "operable by keyboard"
 * means: they are in the tab order, they can take focus, they expose an
 * accessible name, and the stylesheet gives them a visible focus ring and
 * disables their motion under prefers-reduced-motion.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ConversationCanvas } from "./ConversationCanvas";
import type { WorkspaceState } from "../../lib/useWorkspace";

afterEach(() => {
  vi.unstubAllGlobals();
});

function makeWorkspace(overrides: Partial<WorkspaceState> = {}): WorkspaceState {
  return {
    projectId: null,
    projectName: null,
    conversations: [],
    conversation: { id: "sess-1", title: "Test conversation", projectId: null, source: "knowledge", updatedAt: 1 },
    messages: [],
    state: "ready",
    error: null,
    sending: false,
    activity: "Ready",
    knowledgeNote: null,
    newConversation: vi.fn(async () => undefined),
    selectConversation: vi.fn(async () => undefined),
    send: vi.fn(async () => undefined),
    retry: vi.fn(async () => undefined),
    cancel: vi.fn(),
    refresh: vi.fn(async () => undefined),
    ...overrides,
  };
}

const css = readFileSync(resolve(__dirname, "../../conversation-header.css"), "utf8");

function ruleFor(selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`${escaped}\\s*\\{([^}]*)\\}`).exec(css);
  return match ? match[1] : "";
}

describe("conversation header and activity pill — keyboard focus", () => {
  it("puts the header and the pill in the tab order with accessible names", () => {
    render(<ConversationCanvas workspace={makeWorkspace()} />);
    const head = screen.getByTestId("conversation-head");
    const pill = screen.getByTestId("conversation-activity");
    expect(head.getAttribute("tabindex")).toBe("0");
    expect(pill.getAttribute("tabindex")).toBe("0");
    expect(head.getAttribute("aria-label")).toContain("Test conversation");
    expect(pill.getAttribute("aria-label")).toContain("Ready");
    expect(pill.getAttribute("role")).toBe("status");
  });

  it("can receive focus and keeps its state when focused", () => {
    render(<ConversationCanvas workspace={makeWorkspace({ activity: "Arkana" })} />);
    const head = screen.getByTestId("conversation-head");
    const pill = screen.getByTestId("conversation-activity");
    head.focus();
    expect(document.activeElement).toBe(head);
    pill.focus();
    expect(document.activeElement).toBe(pill);
    expect(pill.getAttribute("data-active")).toBe("true");
    // Read-only surfaces: keyboard events do not mutate state or send a turn.
    fireEvent.keyDown(pill, { key: "Enter" });
    fireEvent.keyDown(head, { key: " " });
    expect(pill.textContent).toContain("Arkana");
  });

  it("gives the header and the pill a visible focus indicator", () => {
    const headFocus = ruleFor(".conversation-head:focus-visible");
    const pillFocus = ruleFor(".conversation-activity:focus-visible");
    expect(headFocus).toMatch(/outline:\s*(?!none)[^;]+/);
    expect(pillFocus).toMatch(/outline:\s*(?!none)[^;]+/);
    // No bare outline: none without a replacement ring.
    expect(css).not.toMatch(/outline:\s*none/);
  });
});

describe("conversation header and activity pill — reduced motion", () => {
  it("disables animation and transition under prefers-reduced-motion", () => {
    const block = /@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{([\s\S]*?)\n\}/.exec(css);
    expect(block).toBeTruthy();
    const body = block![1];
    expect(body).toContain(".conversation-head");
    expect(body).toContain(".conversation-activity");
    expect(body).toContain(".conversation-activity-dot");
    expect(body).toMatch(/animation:\s*none/);
    expect(body).toMatch(/transition:\s*none/);
  });

  it("keeps the pill's motion to colour and border only", () => {
    const pill = ruleFor(".conversation-activity");
    expect(pill).toMatch(/transition:/);
    expect(pill).not.toMatch(/transform|animation/);
  });
});
