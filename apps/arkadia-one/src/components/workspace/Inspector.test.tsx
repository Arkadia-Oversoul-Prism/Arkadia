import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { WorkspaceState } from "../../lib/useWorkspace";

function json(payload: unknown): Response {
  return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
}

let sessions: Array<Record<string, unknown>> = [];

beforeEach(() => {
  vi.stubEnv("VITE_ARKADIA_TEST_IDENTITY", "1");
  sessions = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/me")) {
        return json({ user: { uid: "inspector-test", email: "inspector@test.invalid", display_name: "Inspector" } });
      }
      if (url.endsWith("/solspire/projects")) return json({ projects: [], count: 0 });
      if (url.endsWith("/solspire/workspace")) {
        return json({ workspace: { id: "WS-1", display_name: "Canonical", workspace_type: "canonical" } });
      }
      if (url.endsWith("/api/knowledge/status")) {
        return json({ total_notes: 4, total_projects: 2, total_edges: 3, total_timeline: 1 });
      }
      if (url.includes("/api/canvas")) {
        return json({
          sections: {
            "engineering-lab": { counts: {}, sessions, agents: [], automations: [] },
            arkana: { count: 0 },
            weaver: { sessions: [], runs: [], orchestration: { poll: { mode: "poll" } } },
          },
          read_only: true,
        });
      }
      if (url.includes("/api/lab/engineering/repository")) {
        return json({
          repository: { branch: "main", short_head: "abc1234", clean: true },
          changes: { status: "empty", count: 0 },
        });
      }
      return json({});
    }),
  );
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
  window.localStorage.clear();
  window.sessionStorage.clear();
});

function workspace(): WorkspaceState {
  return {
    projectId: null,
    projectName: null,
    conversations: [
      { id: "c1", title: "Evidence review", projectId: null, source: "knowledge", updatedAt: Date.now() - 60_000 },
    ],
    conversation: { id: "c1", title: "Evidence review", projectId: null, source: "knowledge", updatedAt: Date.now() - 60_000 },
    messages: [
      { id: "u1", role: "user", content: "Summarise the evidence" },
      { id: "a1", role: "assistant", content: "Here it is." },
    ],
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

async function renderInspector(onOpenProject = vi.fn()) {
  vi.resetModules();
  const canonical = await import("../../canonical");
  const { Inspector: Current } = await import("./Inspector");
  return {
    onOpenProject,
    ...render(
      <canonical.AuthProvider>
        <canonical.ProjectProvider>
          <Current workspace={workspace()} isAuthenticated onOpenProject={onOpenProject} />
        </canonical.ProjectProvider>
      </canonical.AuthProvider>,
    ),
  };
}

describe("context inspector", () => {
  it("groups live state into the eight required sections", async () => {
    await renderInspector();
    await waitFor(() => expect(screen.getByTestId("inspector-repository")).toBeTruthy());
    const titles = Array.from(document.querySelectorAll(".inspector-section > summary")).map(
      (node) => node.textContent,
    );
    expect(titles).toEqual([
      "Project identity",
      "Current conversation",
      "Current work",
      "Workspace activity",
      "Engineering",
      "Knowledge",
      "Authority",
      "Evidence",
    ]);
  });

  it("reports the current conversation and the current work from the live workspace", async () => {
    await renderInspector();
    expect(screen.getByTestId("inspector-conversation-title").textContent).toBe("Evidence review");
    expect(screen.getByTestId("inspector-task").textContent).toContain("Summarise the evidence");
    expect(screen.getByTestId("inspector-conversation").textContent).toContain("2 turn(s)");
  });

  it("never presents a missing record as a successful operation", async () => {
    await renderInspector();
    expect(screen.getByTestId("inspector-project").textContent).toContain("No project selected");
    expect(screen.getByTestId("inspector-mission").textContent).toContain("No Engineering Lab session");
    expect(screen.getByTestId("inspector-authorization").textContent).toContain("No human authorization");
    expect(screen.getByTestId("inspector-evidence").textContent).toContain("No evidence is recorded");
  });

  it("derives an awaiting-approval authority status when a session has no grant", async () => {
    sessions = [{ session_id: "S-1", state: "PROPOSED", objective: "Read the tree" }];
    await renderInspector();
    await waitFor(() => expect(screen.getByTestId("inspector-mission").textContent).toContain("S-1"));
    expect(screen.getByTestId("inspector-mission").textContent).toContain("Awaiting approval");
    expect(screen.getByTestId("inspector-authorization").textContent).toContain("No human authorization");
  });

  it("states the read-only execution boundary", async () => {
    await renderInspector();
    const authority = screen.getByTestId("inspector-authority").textContent ?? "";
    expect(authority).toContain("READ · LIST · GIT_STATUS");
    expect(authority).toContain("No write, commit, push, merge or deployment authority");
  });

  it("routes a section action to the matching project tool", async () => {
    const { onOpenProject } = await renderInspector();
    fireEvent.click(screen.getByTestId("inspector-open-knowledge"));
    expect(onOpenProject).toHaveBeenCalledWith("knowledge");
    fireEvent.click(screen.getByTestId("inspector-open-missions"));
    expect(onOpenProject).toHaveBeenCalledWith("missions");
    fireEvent.click(screen.getByTestId("inspector-open-activity"));
    expect(onOpenProject).toHaveBeenCalledWith("activity");
  });
});
