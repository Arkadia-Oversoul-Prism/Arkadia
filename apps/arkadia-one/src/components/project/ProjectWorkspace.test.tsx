import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ProjectWorkspace } from "./ProjectWorkspace";
import type { WorkspaceState } from "../../lib/useWorkspace";

function json(payload: unknown): Response {
  return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/knowledge/status")) {
        return json({ total_notes: 1, total_projects: 1, total_edges: 0, total_timeline: 0 });
      }
      if (url.endsWith("/api/knowledge/graph")) return json({ nodes: [], edges: [] });
      if (url.includes("/api/canvas")) {
        return json({
          sections: {
            "engineering-lab": { counts: {}, sessions: [], agents: [], automations: [] },
            arkana: { count: 0 },
            weaver: { sessions: [], runs: [], orchestration: { poll: { mode: "poll" } } },
          },
          read_only: true,
        });
      }
      if (url.includes("/api/lab/engineering/repository")) {
        return json({ repository: { branch: "main", short_head: "abc", clean: true }, changes: { status: "empty", count: 0 } });
      }
      if (url.endsWith("/runtime-context")) {
        return json({
          project: { id: "PRJ-1", name: "Aurora", status: "active" },
          project_store: { tasks: [{ id: "T1", title: "Task", status: "open" }], files: [], events: [], repositories: [] },
          binding_state: { arkana: "PROJECT_CONTEXT_CAPABLE" },
        });
      }
      if (url.includes("/events")) return json({ events: [{ id: "e1", event_type: "project_created", summary: "Project created", created_at: 1 }] });
      return json({});
    }),
  );
}

function workspace(): WorkspaceState {
  return {
    projectId: "PRJ-1",
    projectName: "Aurora",
    conversations: [],
    conversation: { id: "c1", title: "Evidence review", projectId: "PRJ-1", source: "project", updatedAt: 1 },
    messages: [{ id: "a1", role: "assistant", content: "```chart\n{\"chart\":\"bar\",\"series\":[{\"label\":\"A\",\"value\":3}]}\n```" }],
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
  };
}

function renderConsole(onTab = vi.fn()) {
  return {
    onTab,
    ...render(
      <ProjectWorkspace
        projectId="PRJ-1"
        projectName="Aurora"
        projectStatus="active"
        project={{ id: "PRJ-1", name: "Aurora", status: "active" }}
        workspaceRef={{ id: "WS-1", displayName: "Canonical", workspaceType: "canonical" }}
        uid="test-uid"
        projects={[]}
        onSelectProject={() => undefined}
        tab="overview"
        onTab={onTab}
        workspace={workspace()}
        isAuthenticated
      />,
    ),
  };
}

describe("project console", () => {
  it("exposes the project's own navigation with the required destinations", () => {
    stubFetch();
    renderConsole();
    const tabs = Array.from(document.querySelectorAll(".project-tab")).map((node) => node.textContent);
    expect(tabs).toEqual([
      "Overview",
      "Files",
      "Knowledge",
      "Engineering Lab",
      "Missions",
      "Artifacts",
      "Activity & Evidence",
    ]);
  });

  it("shows the project overview with canonical identity", async () => {
    stubFetch();
    renderConsole();
    expect(screen.getByTestId("project-overview-name").textContent).toContain("Aurora");
    expect(screen.getByTestId("project-overview-identity").textContent).toContain("PRJ-1");
    await waitFor(() => expect(screen.getByTestId("solspire-runtime").textContent).toContain("1 tasks"));
  });

  it("mounts a project tool only when it is selected, then keeps it mounted", async () => {
    stubFetch();
    const onTab = vi.fn();
    const view = renderConsole(onTab);
    expect(screen.queryByTestId("project-panel-knowledge")).toBeNull();

    fireEvent.click(screen.getByTestId("project-tab-knowledge"));
    expect(onTab).toHaveBeenCalledWith("knowledge");

    // The console is controlled by the shell, so the selected tab arrives as a prop.
    view.rerender(
      <ProjectWorkspace
        projectId="PRJ-1"
        projectName="Aurora"
        projectStatus="active"
        project={{ id: "PRJ-1", name: "Aurora", status: "active" }}
        workspaceRef={{ id: "WS-1", displayName: "Canonical", workspaceType: "canonical" }}
        uid="test-uid"
        projects={[]}
        onSelectProject={() => undefined}
        tab="knowledge"
        onTab={onTab}
        workspace={workspace()}
        isAuthenticated
      />,
    );
    expect(screen.getByTestId("project-panel-knowledge").hasAttribute("hidden")).toBe(false);
    expect(screen.getByTestId("knowledge-panel")).toBeTruthy();

    view.rerender(
      <ProjectWorkspace
        projectId="PRJ-1"
        projectName="Aurora"
        projectStatus="active"
        project={{ id: "PRJ-1", name: "Aurora", status: "active" }}
        workspaceRef={{ id: "WS-1", displayName: "Canonical", workspaceType: "canonical" }}
        uid="test-uid"
        projects={[]}
        onSelectProject={() => undefined}
        tab="files"
        onTab={onTab}
        workspace={workspace()}
        isAuthenticated
      />,
    );
    // The visited tab stays mounted but hidden, so its state survives a switch.
    expect(screen.getByTestId("project-panel-knowledge").hasAttribute("hidden")).toBe(true);
    expect(screen.getByTestId("project-panel-files").hasAttribute("hidden")).toBe(false);
  });

  it("keeps the governed mission surface mounted and hidden until selected", () => {
    stubFetch();
    renderConsole();
    expect(screen.getByTestId("project-panel-missions").hasAttribute("hidden")).toBe(true);
    expect(screen.getByTestId("arkadia-one-mission")).toBeTruthy();
  });

  it("renders the artifact canvas from the active conversation", () => {
    stubFetch();
    const onTab = vi.fn();
    const view = renderConsole(onTab);
    view.rerender(
      <ProjectWorkspace
        projectId="PRJ-1"
        projectName="Aurora"
        projectStatus="active"
        project={{ id: "PRJ-1", name: "Aurora", status: "active" }}
        workspaceRef={{ id: "WS-1", displayName: "Canonical", workspaceType: "canonical" }}
        uid="test-uid"
        projects={[]}
        onSelectProject={() => undefined}
        tab="artifacts"
        onTab={onTab}
        workspace={workspace()}
        isAuthenticated
      />,
    );
    expect(screen.getByTestId("artifacts-workspace")).toBeTruthy();
    expect(screen.getByTestId("artifact-provenance").textContent).toContain("Evidence review");
  });
});
