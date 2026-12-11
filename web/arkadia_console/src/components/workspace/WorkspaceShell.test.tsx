/**
 * The workspace layout, pinned against the empty-dock regression.
 *
 * `WorkspaceShell` renders the composer dock as a `position: sticky` element with
 * an opaque gradient. A surface that contributes no composer therefore used to
 * render an empty sticky strip that floated over its own scrolling content: the
 * Engineering Lab, Weaver and the SolSpire project workspace each measured a
 * 30px empty bar (`dockInnerChildren: 0`) painted across the canvas.
 *
 * These tests mount the real layout and assert the dock's presence, so the
 * regression cannot return silently.
 */
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";

import { WorkspaceShell } from "./WorkspaceShell";

afterEach(() => cleanup());

describe("WorkspaceShell composer dock", () => {
  it("renders no dock when the surface contributes no composer", () => {
    render(
      <WorkspaceShell>
        <p>canvas</p>
      </WorkspaceShell>,
    );

    expect(screen.queryByTestId("workspace-composer-dock")).toBeNull();
    expect(document.querySelector(".cg-composer-dock")).toBeNull();
  });

  it("renders the dock and its content when a composer is contributed", () => {
    render(
      <WorkspaceShell composer={<textarea data-testid="own-composer" />}>
        <p>canvas</p>
      </WorkspaceShell>,
    );

    expect(screen.getByTestId("workspace-composer-dock")).toBeTruthy();
    expect(screen.getByTestId("own-composer")).toBeTruthy();
  });

  it("negative control: the canvas and panels still render in both shapes", () => {
    render(
      <WorkspaceShell panels={<div data-testid="own-panels">panels</div>}>
        <p data-testid="own-canvas">canvas</p>
      </WorkspaceShell>,
    );

    expect(screen.getByTestId("own-canvas")).toBeTruthy();
    expect(screen.getByTestId("own-panels")).toBeTruthy();
    expect(screen.queryByTestId("workspace-composer-dock")).toBeNull();
  });
});
