/**
 * The application shell's layout contract.
 *
 * Two defects were found by inspecting the rendered application, and both are
 * structural, so they are pinned here against the real `Shell` rather than
 * described in prose:
 *
 * 1. The disposable-identity banner was `position: fixed` over the top of the
 *    window, so it covered the first 23px of the sticky header and intercepted
 *    pointer events on the "Ask Arkana" control. Measured in the browser: the
 *    control's box was `top: 14px` and the banner's `0..23px`. The banner is now
 *    a laid-out row, which costs its height and overlaps nothing.
 * 2. The sidebar was a plain flex child of a row as tall as the surface, so a
 *    long surface scrolled the only navigation column off the top of the window
 *    (`nav-home` at `-2329px` with the Solariun runtime contract expanded). It
 *    is now pinned.
 *
 * The rendered proof — three viewports, both revisions, screenshots and measured
 * boxes — is `render_check_surfaces.py`. These tests are the deterministic
 * companion that runs in CI without a browser.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";

import { SurfaceChromeProvider } from "../lib/surfaceChrome";
import { Shell } from "./Shell";

/** Mutable auth surface so the banner can be switched on and off per test. */
const authState = { testIdentity: true };
const projectContextState: { current: null | { projectRows: Array<{ id: string; name: string; status: string }>; selectProject: (id: string | null) => void } } = { current: null };

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    profile: null,
    isAuthenticated: false,
    identityState: "ready",
    loading: false,
    signOutNow: () => {},
    testIdentity: authState.testIdentity,
  }),
}));

vi.mock("../lib/testIdentity", () => ({ TEST_IDENTITY_ENABLED: true }));
vi.mock("../lib/projectContext", () => ({ useOptionalProjectContext: () => projectContextState.current }));

function renderShell(onNavigate: (id: import("../lib/surfaces").SurfaceId, section?: string) => void = () => {}) {
  return render(
    <SurfaceChromeProvider>
      <Shell current="solariun" onNavigate={onNavigate}>
        <p>surface content</p>
      </Shell>
    </SurfaceChromeProvider>,
  );
}

afterEach(() => {
  cleanup();
  authState.testIdentity = true;
  projectContextState.current = null;
});



describe("flagship shell navigation", () => {
  it("renders the icon rail and removes a collapsed panel from the accessibility tree", () => {
    renderShell();
    expect(screen.getByRole("navigation", { name: "Primary navigation (desktop)" })).toBeTruthy();
    expect(screen.getByRole("navigation", { name: "Primary navigation (mobile)" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "More destinations" })).toBeTruthy();

    const panel = document.querySelector("aside.arkadia-secondary-panel") as HTMLElement;
    fireEvent.click(screen.getByRole("button", { name: "Collapse navigation panel" }));
    expect(panel.getAttribute("aria-hidden")).toBe("true");
    expect(screen.getByRole("button", { name: "Expand navigation panel" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Expand navigation panel" }));
    expect(panel.getAttribute("aria-hidden")).toBeNull();
  });
});

describe("command palette", () => {
  it("opens with Ctrl+K, filters destinations, and navigates on Enter", () => {
    const onNavigate = vi.fn();
    renderShell(onNavigate);

    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    expect(screen.getByRole("dialog", { name: "Command palette" })).toBeTruthy();

    const input = screen.getByRole("combobox", { name: "Search destinations and projects" });
    fireEvent.change(input, { target: { value: "englab" } });
    expect(within(screen.getByRole("dialog", { name: "Command palette" })).getByRole("option", { name: /^Engineering Lab/ })).toBeTruthy();
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onNavigate).toHaveBeenCalledWith("engineering-lab");
    expect(screen.queryByRole("dialog", { name: "Command palette" })).toBeNull();
  });


  it("searches live projects and selects the real project before navigating", () => {
    const selectProject = vi.fn();
    const onNavigate = vi.fn();
    projectContextState.current = {
      projectRows: [{ id: "prj-atlas-01", name: "Atlas Initiative", status: "active" }],
      selectProject,
    };
    renderShell(onNavigate);

    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const dialog = screen.getByRole("dialog", { name: "Command palette" });
    const input = within(dialog).getByRole("combobox", { name: "Search destinations and projects" });
    fireEvent.change(input, { target: { value: "Atlas" } });

    fireEvent.click(within(dialog).getByRole("option", { name: /Atlas Initiative/ }));
    expect(selectProject).toHaveBeenCalledWith("prj-atlas-01");
    expect(onNavigate).toHaveBeenCalledWith("projects", "prj-atlas-01");
  });

  it("traps keyboard focus inside the modal and restores the trigger on close", () => {
    renderShell();
    const trigger = document.querySelector("button.arkadia-search-trigger") as HTMLButtonElement;
    trigger.focus();
    fireEvent.click(trigger);

    const dialog = screen.getByRole("dialog", { name: "Command palette" });
    const input = within(dialog).getByRole("combobox", { name: "Search destinations and projects" });
    const options = within(dialog).getAllByRole("option");
    const lastOption = options[options.length - 1];

    expect(document.activeElement).toBe(input);
    fireEvent.keyDown(input, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(lastOption);

    fireEvent.keyDown(lastOption, { key: "Tab" });
    expect(document.activeElement).toBe(input);

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Command palette" })).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it("closes with Escape", () => {
    renderShell();
    fireEvent.keyDown(window, { key: "k", metaKey: true });
    expect(screen.getByRole("dialog", { name: "Command palette" })).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Command palette" })).toBeNull();
  });
});

describe("shell identity banner", () => {
  it("is laid out in the document, not fixed over the header", () => {
    renderShell();

    const banner = screen.getByTestId("test-identity-banner");
    expect(banner.className).not.toMatch(/\bfixed\b/);
    expect(banner.className).toMatch(/\bshrink-0\b/);

    // Same parent as the navigation row: a laid-out sibling, not an overlay
    // lifted out of flow. The nav lives inside the row wrapper, so the banner's
    // parent must contain the row.
    const root = banner.parentElement as HTMLElement;
    expect(root.className).toMatch(/\bflex-col\b/);
    expect(root.querySelector("aside")).toBeTruthy();
    // The banner precedes the row that holds the navigation.
    expect(
      banner.compareDocumentPosition(root.querySelector("aside") as Node) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("is absent when the seam is off", () => {
    authState.testIdentity = false;
    renderShell();
    expect(screen.queryByTestId("test-identity-banner")).toBeNull();
  });
});

describe("shell navigation column", () => {
  it("keeps the one navigation column reachable on a long surface", () => {
    renderShell();

    const sidebar = document.querySelector("aside") as HTMLElement;
    expect(sidebar).toBeTruthy();
    // `sticky top-0` pins it to the scrollport; `self-start` stops the flex row
    // from stretching it to the surface's full height; the height cap makes it
    // scroll internally instead of overflowing a short viewport.
    expect(sidebar.className).toMatch(/\bsticky\b/);
    expect(sidebar.className).toMatch(/\btop-0\b/);
    expect(sidebar.className).toMatch(/\bself-start\b/);
    expect(sidebar.className).toMatch(/max-h-\[100dvh\]/);
    expect(sidebar.className).toMatch(/\boverflow-y-auto\b/);
  });

  it("renders exactly one navigation column and one main landmark", () => {
    renderShell();

    expect(document.querySelectorAll("aside")).toHaveLength(1);
    expect(document.querySelectorAll("main")).toHaveLength(1);
    expect(screen.getByRole("main")).toBeTruthy();
  });
});
