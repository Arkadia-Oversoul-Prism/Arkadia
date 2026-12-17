import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LeftRail } from "./LeftRail";
import type { WorkspaceState } from "../../lib/useWorkspace";

function workspace(overrides: Partial<WorkspaceState> = {}): WorkspaceState {
  return {
    projectId: null,
    projectName: null,
    conversations: [
      {
        id: "conv-1",
        title: "Evidence review",
        projectId: "PRJ-1",
        source: "project",
        updatedAt: Date.now() - 120_000,
      },
      {
        id: "conv-2",
        title: "General planning",
        projectId: null,
        source: "knowledge",
        updatedAt: Date.now() - 3_600_000,
      },
    ],
    conversation: null,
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

function renderRail(overrides: Partial<React.ComponentProps<typeof LeftRail>> = {}) {
  const props = {
    userLabel: "Tester",
    testIdentity: false,
    view: "conversation" as const,
    onView: vi.fn(),
    workspace: workspace(),
    projects: <div data-testid="projects-slot" />,
    projectName: null,
    hasActiveProject: false,
    onOpenProject: vi.fn(),
    onSignOut: vi.fn(),
    ...overrides,
  };
  return { props, ...render(<LeftRail {...props} />) };
}

describe("conversation-first rail", () => {
  it("orders identity, new conversation, search, history, projects and account", () => {
    renderRail();
    const labels = Array.from(document.querySelectorAll(".rail-label")).map((node) => node.textContent);
    expect(labels).toEqual([
      "Search conversations",
      "Recent conversations",
      "Projects",
      "Account",
    ]);
    expect(screen.getByTestId("rail-new-conversation")).toBeTruthy();
    expect(screen.getByTestId("rail-conversation-search")).toBeTruthy();
  });

  it("does not expose project tools in global navigation", () => {
    renderRail();
    expect(screen.queryByTestId("rail-capability-knowledge")).toBeNull();
    expect(screen.queryByTestId("rail-capability-engineering")).toBeNull();
    expect(screen.queryByTestId("rail-capability-weaver")).toBeNull();
    expect(screen.queryByTestId("rail-capability-solspire")).toBeNull();
    expect(document.body.textContent).not.toContain("Workspace tools");
  });

  it("filters the loaded conversations by title and reports the match count", () => {
    renderRail();
    expect(screen.getByTestId("rail-conversation-conv-1")).toBeTruthy();
    fireEvent.change(screen.getByTestId("rail-conversation-search"), { target: { value: "evidence" } });
    expect(screen.getByTestId("rail-conversation-conv-1")).toBeTruthy();
    expect(screen.queryByTestId("rail-conversation-conv-2")).toBeNull();
    expect(screen.getByTestId("rail-conversation-search-meta").textContent).toContain("1 match in 2");
  });

  it("says so when no conversation title matches instead of showing a stale list", () => {
    renderRail();
    fireEvent.change(screen.getByTestId("rail-conversation-search"), { target: { value: "zzz" } });
    expect(screen.getByTestId("rail-conversation-search-empty").textContent).toContain("zzz");
    expect(screen.queryByTestId("rail-conversations")).toBeNull();
  });

  it("selects a conversation and returns to the conversation view", () => {
    const { props } = renderRail({ view: "project" });
    fireEvent.click(screen.getByTestId("rail-conversation-conv-1"));
    expect(props.onView).toHaveBeenCalledWith("conversation");
    expect(props.workspace.selectConversation).toHaveBeenCalledWith("conv-1");
  });

  it("offers the project console only when a project is active", () => {
    const { unmount } = renderRail();
    expect(screen.queryByTestId("rail-open-project")).toBeNull();
    unmount();

    const onOpenProject = vi.fn();
    renderRail({
      hasActiveProject: true,
      projectName: "Aurora",
      onOpenProject,
    });
    fireEvent.click(screen.getByTestId("rail-open-project"));
    expect(onOpenProject).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("rail-open-project").textContent).toContain("Aurora");
  });
});
