import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { CommandPalette, fuzzyScore, type PaletteItem } from "./CommandPalette";
import { IconRail, RAIL_SECTIONS } from "./IconRail";
import { BrandGlyph, BrandMark } from "../ui/BrandMark";
import { WorkspaceShell } from "./WorkspaceShell";

afterEach(() => {
  window.localStorage.clear();
  vi.unstubAllGlobals();
});

describe("brand mark", () => {
  it("renders a glyph and wordmark that inherit currentColor", () => {
    const { container } = render(<BrandMark size={20} />);
    expect(screen.getByText("Arkadia")).toBeTruthy();
    const svg = container.querySelector("svg.brand-glyph");
    expect(svg).toBeTruthy();
    expect(svg?.getAttribute("width")).toBe("20");
    expect(svg?.getAttribute("aria-hidden")).toBe("true");
  });

  it("can render the glyph alone for the icon rail", () => {
    const { container } = render(<BrandGlyph size={22} />);
    expect(container.querySelector("svg.brand-glyph")).toBeTruthy();
    expect(screen.queryByText("Arkadia")).toBeNull();
  });
});

describe("icon rail", () => {
  it("shows only sections with a real backend today", () => {
    expect(RAIL_SECTIONS.map((entry) => entry.id)).toEqual([
      "arkana",
      "projects",
      "knowledge",
      "engineering",
      "integrations",
    ]);
  });

  it("marks the active section and routes clicks", () => {
    const onSection = vi.fn();
    render(
      <IconRail
        section="arkana"
        onSection={onSection}
        onOpenPalette={() => {}}
        onOpenSettings={() => {}}
        settingsActive={false}
        hasActiveProject
      />,
    );
    const arkana = screen.getByTestId("icon-rail-arkana");
    expect(arkana.getAttribute("aria-current")).toBe("page");
    fireEvent.click(screen.getByTestId("icon-rail-knowledge"));
    expect(onSection).toHaveBeenCalledWith("knowledge");
    expect(screen.getByTestId("icon-rail-settings")).toBeTruthy();
  });
});

describe("command palette", () => {
  const items: PaletteItem[] = [
    { id: "c1", label: "Workspace reconciliation", detail: "Project conversation", group: "Conversations", icon: "conversation", run: () => {} },
    { id: "p1", label: "Aurora Continuity", detail: "Project", group: "Projects", icon: "layers", run: () => {} },
    { id: "a1", label: "New conversation", detail: "Start a fresh thread", group: "Actions", icon: "plus", run: () => {} },
  ];

  it("scores direct and subsequence matches", () => {
    expect(fuzzyScore("aurora", "Aurora Continuity")).toBeGreaterThan(0);
    expect(fuzzyScore("wrec", "Workspace reconciliation")).toBeGreaterThan(0);
    expect(fuzzyScore("zzz", "Aurora Continuity")).toBe(-1);
  });

  it("filters, navigates with the keyboard and runs the active item", () => {
    const run = vi.fn();
    const onClose = vi.fn();
    render(
      <CommandPalette
        open
        onClose={onClose}
        items={[...items, { ...items[2], id: "a2", label: "Create project", run }]}
      />,
    );
    const input = screen.getByTestId("command-palette-input");
    fireEvent.change(input, { target: { value: "create" } });
    expect(screen.getByTestId("command-palette-item-a2")).toBeTruthy();
    expect(screen.queryByTestId("command-palette-item-p1")).toBeNull();
    fireEvent.keyDown(screen.getByTestId("command-palette"), { key: "Enter" });
    expect(run).toHaveBeenCalledTimes(1);
    expect(onClose).toHaveBeenCalled();
  });

  it("shows an honest empty state and closes on Escape", () => {
    const onClose = vi.fn();
    render(<CommandPalette open onClose={onClose} items={items} />);
    fireEvent.change(screen.getByTestId("command-palette-input"), { target: { value: "nothing-here" } });
    expect(screen.getByTestId("command-palette-empty")).toBeTruthy();
    fireEvent.keyDown(screen.getByTestId("command-palette"), { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });

  it("floats recently chosen items to the top", () => {
    window.localStorage.setItem("arkadia-one.palette.recent", JSON.stringify(["p1"]));
    render(<CommandPalette open onClose={() => {}} items={items} />);
    const options = screen.getAllByRole("option");
    expect(options[0].getAttribute("data-testid")).toBe("command-palette-item-p1");
  });
});

describe("signature settle", () => {
  it("replays the staggered settle when the project key changes", async () => {
    const { rerender } = render(
      <WorkspaceShell settleKey="p1" rail={<div>rail</div>} canvas={<div>canvas</div>} inspector={<div>insp</div>} />,
    );
    const shell = screen.getByTestId("workspace-shell");
    expect(shell.className).not.toContain("is-settling");
    rerender(
      <WorkspaceShell settleKey="p2" rail={<div>rail</div>} canvas={<div>canvas</div>} inspector={<div>insp</div>} />,
    );
    expect(shell.className).toContain("is-settling");
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(shell.className).not.toContain("is-settling");
  });
});
