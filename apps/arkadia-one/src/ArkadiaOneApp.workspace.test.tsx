import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
  window.localStorage.clear();
  window.sessionStorage.clear();
});

function json(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } });
}

interface Call {
  url: string;
  method: string;
}

function installFetch(): Call[] {
  const calls: Call[] = [];
  const conversations: Record<string, unknown> = {
    "PRJ-1": {
      id: "conv-1",
      project_id: "PRJ-1",
      title: "Project one conversation",
      status: "active",
      messages: [
        { role: "user", content: "message for project one", ts: 1 },
        { role: "arkana", content: "answer one", ts: 2 },
      ],
      created_at: 1,
      updated_at: 2,
    },
    "PRJ-2": {
      id: "conv-2",
      project_id: "PRJ-2",
      title: "Project two conversation",
      status: "active",
      messages: [
        { role: "user", content: "message for project two", ts: 3 },
        { role: "arkana", content: "answer two", ts: 4 },
      ],
      created_at: 3,
      updated_at: 4,
    },
  };

  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();
      calls.push({ url, method });
      if (url.endsWith("/api/me")) {
        return json({ user: { uid: "ao005-test-identity", email: "ao005-test-identity@test.invalid", display_name: "AO-005 Test Identity" } });
      }
      if (url.endsWith("/solspire/projects")) {
        return json({
          projects: [
            { project_id: "PRJ-1", name: "Project one", status: "active" },
            { project_id: "PRJ-2", name: "Project two", status: "active" },
          ],
          count: 2,
        });
      }
      if (url.endsWith("/solspire/workspace")) {
        return json({ workspace: { id: "WS-CANONICAL", display_name: "Canonical", workspace_type: "canonical" } });
      }
      if (url.endsWith("/api/commune/threads")) {
        return json({ threads: [] });
      }
      const projectConversationMatch = url.match(/\/solspire\/projects\/([^/]+)\/conversations$/);
      if (projectConversationMatch) {
        const projectId = decodeURIComponent(projectConversationMatch[1]);
        const conversation = conversations[projectId];
        return json({ conversations: conversation ? [conversation] : [], count: conversation ? 1 : 0 });
      }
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
      if (url.endsWith("/api/lab/engineering/gateway")) {
        return json({ catalog: [] });
      }
      return json({});
    }),
  );
  return calls;
}

async function loadApp(): Promise<() => ReturnType<typeof render>> {
  vi.stubEnv("VITE_ARKADIA_TEST_IDENTITY", "1");
  vi.resetModules();
  const canonical = await import("./canonical");
  const app = await import("./ArkadiaOneApp");
  return () =>
    render(
      <canonical.AuthProvider>
        <canonical.ProjectProvider>
          <app.ArkadiaOneApp />
        </canonical.ProjectProvider>
      </canonical.AuthProvider>,
    );
}

describe("unified workspace integration", () => {
  it("lands on conversation, preserves the mission view, and isolates project switches", async () => {
    const calls = installFetch();
    const renderApp = await loadApp();
    const view = renderApp();

    await waitFor(() => expect(screen.getByTestId("conversation-canvas")).toBeTruthy());
    expect(screen.getByTestId("workspace-rail")).toBeTruthy();
    expect(screen.getByTestId("workspace-inspector")).toBeTruthy();
    expect(screen.getByTestId("conversation-view").hasAttribute("hidden")).toBe(false);
    expect(screen.getByTestId("project-view").hasAttribute("hidden")).toBe(true);
    // Project tools are not global navigation: they belong to the project console.
    expect(screen.queryByTestId("rail-capability-knowledge")).toBeNull();
    expect(screen.queryByTestId("rail-capability-weaver")).toBeNull();

    await waitFor(() => expect(screen.getByTestId("project-row-PRJ-1")).toBeTruthy());
    fireEvent.click(screen.getByTestId("project-row-PRJ-1"));
    await waitFor(() => expect(screen.getByText("answer one")).toBeTruthy());

    fireEvent.click(screen.getByTestId("project-row-PRJ-2"));
    await waitFor(() => expect(screen.getByText("answer two")).toBeTruthy());
    // No leakage of the previous project's conversation.
    expect(screen.queryByText("answer one")).toBeNull();

    // Selecting projects and opening conversations never creates a mission.
    const missionCreates = calls.filter(
      (call) => call.method === "POST" && call.url.includes("/api/lab/engineering/sessions"),
    );
    expect(missionCreates).toHaveLength(0);

    // The project console owns its own navigation, and Missions is the existing
    // MVP panel — mounted on first visit, not a second implementation.
    fireEvent.click(screen.getByTestId("rail-open-project"));
    expect(screen.getByTestId("project-view").hasAttribute("hidden")).toBe(false);
    expect(screen.getByTestId("project-workspace")).toBeTruthy();
    expect(screen.getByTestId("project-panel-missions").hasAttribute("hidden")).toBe(true);
    fireEvent.click(screen.getByTestId("project-tab-missions"));
    expect(screen.getByTestId("project-panel-missions").hasAttribute("hidden")).toBe(false);
    expect(screen.getByTestId("arkadia-one-mission")).toBeTruthy();

    view.unmount();
  });

  it("restores the project binding and the server-confirmed conversation after a reload", async () => {
    installFetch();
    const renderApp = await loadApp();
    const first = renderApp();
    await waitFor(() => expect(screen.getByTestId("project-row-PRJ-2")).toBeTruthy());
    fireEvent.click(screen.getByTestId("project-row-PRJ-2"));
    await waitFor(() => expect(screen.getByText("answer two")).toBeTruthy());
    first.unmount();

    // Fresh mount in the same browser session.
    const second = renderApp();
    await waitFor(() => expect(screen.getByTestId("project-row-PRJ-2").getAttribute("aria-pressed")).toBe("true"));
    await waitFor(() => expect(screen.getByText("answer two")).toBeTruthy());
    expect(screen.queryByText("answer one")).toBeNull();
    second.unmount();
  });
});
