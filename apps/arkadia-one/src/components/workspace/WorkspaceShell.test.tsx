import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { WorkspaceShell } from "./WorkspaceShell";

afterEach(() => {
  vi.unstubAllGlobals();
});

function renderShell() {
  return render(
    <WorkspaceShell
      header={<div>header</div>}
      rail={<div>rail content</div>}
      canvas={<div>canvas content</div>}
      inspector={<div>inspector content</div>}
    />,
  );
}

describe("workspace shell", () => {
  it("renders each region exactly once", () => {
    renderShell();
    expect(screen.getByTestId("workspace-shell")).toBeTruthy();
    expect(screen.getAllByTestId("workspace-rail")).toHaveLength(1);
    expect(screen.getAllByTestId("workspace-canvas")).toHaveLength(1);
    expect(screen.getAllByTestId("workspace-inspector")).toHaveLength(1);
    expect(screen.getByText("rail content")).toBeTruthy();
    expect(screen.getByText("canvas content")).toBeTruthy();
    expect(screen.getByText("inspector content")).toBeTruthy();
  });

  it("opens and closes the navigation sheet", () => {
    renderShell();
    const shell = screen.getByTestId("workspace-shell");
    expect(shell.className).not.toContain("nav-open");
    fireEvent.click(screen.getByTestId("workspace-open-nav"));
    expect(shell.className).toContain("nav-open");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(shell.className).not.toContain("nav-open");
  });

  it("opens and closes the inspector sheet, including with Escape", () => {
    renderShell();
    const shell = screen.getByTestId("workspace-shell");
    fireEvent.click(screen.getByTestId("workspace-toggle-inspector"));
    expect(shell.className).toContain("inspector-open");
    fireEvent.click(screen.getByTestId("workspace-close-inspector-backdrop"));
    expect(shell.className).not.toContain("inspector-open");

    fireEvent.click(screen.getByTestId("workspace-toggle-inspector"));
    expect(shell.className).toContain("inspector-open");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(shell.className).not.toContain("inspector-open");
  });

  it("keeps the canvas dominant and the inspector collapsible", () => {
    renderShell();
    const toggle = screen.getByTestId("workspace-toggle-inspector");
    expect(toggle.getAttribute("aria-controls")).toBe("workspace-inspector");
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
  });

  it("never leaves two sheets open at once", () => {
    renderShell();
    const shell = screen.getByTestId("workspace-shell");
    fireEvent.click(screen.getByTestId("workspace-open-nav"));
    expect(shell.className).toContain("nav-open");
    fireEvent.click(screen.getByTestId("workspace-toggle-inspector"));
    expect(shell.className).toContain("inspector-open");
    expect(shell.className).not.toContain("nav-open");
    fireEvent.click(screen.getByTestId("workspace-open-nav"));
    expect(shell.className).toContain("nav-open");
    expect(shell.className).not.toContain("inspector-open");
  });
});

describe("mobile shell", () => {
  it("renders the bottom navigation through the shell's own sheet handlers", () => {
    render(
      <WorkspaceShell
        rail={<div>rail content</div>}
        canvas={<div>canvas content</div>}
        inspector={<div>inspector content</div>}
        mobileNav={({ openNav, openInspector, navOpen, inspectorOpen }) => (
          <div>
            <button type="button" onClick={openNav} data-testid="mobile-open-nav">
              Menu {navOpen ? "open" : "closed"}
            </button>
            <button type="button" onClick={openInspector} data-testid="mobile-open-inspector">
              Context {inspectorOpen ? "open" : "closed"}
            </button>
          </div>
        )}
      />,
    );
    const shell = screen.getByTestId("workspace-shell");
    expect(screen.getByTestId("workspace-mobile-nav")).toBeTruthy();
    fireEvent.click(screen.getByTestId("mobile-open-nav"));
    expect(shell.className).toContain("nav-open");
    fireEvent.click(screen.getByTestId("mobile-open-inspector"));
    expect(shell.className).toContain("inspector-open");
    expect(shell.className).not.toContain("nav-open");
  });
});

describe("desktop rail collapse", () => {
  it("collapses and expands the rail without unmounting the canvas", () => {
    renderShell();
    const shell = screen.getByTestId("workspace-shell");
    expect(shell.className).not.toContain("rail-collapsed");
    fireEvent.click(screen.getByTestId("workspace-collapse-rail"));
    expect(shell.className).toContain("rail-collapsed");
    expect(screen.getByText("canvas content")).toBeTruthy();
    fireEvent.click(screen.getByTestId("workspace-collapse-rail"));
    expect(shell.className).not.toContain("rail-collapsed");
  });
});
