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

function installFetch(options: { failCreate?: boolean } = {}): Call[] {
  const calls: Call[] = [];
  let projects: Array<Record<string, unknown>> = [];

  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();
      calls.push({ url, method });
      if (url.endsWith("/api/me")) {
        return json({ user: { uid: "ao005-test-identity", email: "ao005-test-identity@test.invalid", display_name: "AO-005 Test Identity" } });
      }
      if (url.endsWith("/solspire/projects") && method === "POST") {
        if (options.failCreate) return json({ detail: "Project name must not be empty" }, 400);
        const body = JSON.parse(String(init?.body ?? "{}"));
        const created = {
          id: "PRJ-NEW",
          name: body.name,
          status: "active",
          metadata: body.metadata ?? {},
        };
        projects = [...projects, created];
        return json({ ok: true, project: created });
      }
      if (url.endsWith("/solspire/projects")) {
        return json({ projects, count: projects.length });
      }
      if (url.endsWith("/solspire/workspace")) {
        return json({ workspace: { id: "WS-CANONICAL", display_name: "Canonical", workspace_type: "canonical" } });
      }
      if (url.endsWith("/api/commune/threads")) return json({ threads: [] });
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
      if (url.endsWith("/api/lab/engineering/gateway")) return json({ catalog: [] });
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

describe("first-project onboarding", () => {
  it("creates a canonical project, refreshes the list and selects it without creating a mission", async () => {
    const calls = installFetch();
    const renderApp = await loadApp();
    renderApp();

    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    fireEvent.change(screen.getByTestId("project-create-name"), { target: { value: "Aurora" } });
    fireEvent.change(screen.getByTestId("project-create-description"), { target: { value: "Platform work" } });
    fireEvent.click(screen.getByTestId("project-create-submit"));

    await waitFor(() => expect(screen.getByTestId("project-row-PRJ-NEW")).toBeTruthy());
    expect(screen.getByTestId("project-row-PRJ-NEW").textContent).toContain("Aurora");
    await waitFor(() => expect(screen.getByTestId("active-project").textContent).toContain("Aurora"));

    const createCalls = calls.filter((c) => c.method === "POST" && c.url.endsWith("/solspire/projects"));
    expect(createCalls).toHaveLength(1);
    const missionCreates = calls.filter(
      (c) => c.method === "POST" && c.url.includes("/api/lab/engineering/sessions"),
    );
    expect(missionCreates).toHaveLength(0);
  });

  it("shows the backend error and does not display a project as created", async () => {
    installFetch({ failCreate: true });
    const renderApp = await loadApp();
    renderApp();

    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    fireEvent.change(screen.getByTestId("project-create-name"), { target: { value: "Aurora" } });
    fireEvent.click(screen.getByTestId("project-create-submit"));

    await waitFor(() => expect(screen.getByTestId("project-create-error")).toBeTruthy());
    expect(screen.getByTestId("project-create-error").textContent).toContain("Project name must not be empty");
    expect(screen.queryByTestId("project-row-PRJ-NEW")).toBeNull();
    expect(screen.queryByTestId("project-create-success")).toBeNull();
  });

  it("validates the name before issuing a request", async () => {
    const calls = installFetch();
    const renderApp = await loadApp();
    renderApp();

    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    fireEvent.click(screen.getByTestId("project-create-submit"));
    await waitFor(() => expect(screen.getByTestId("project-create-error")).toBeTruthy());
    expect(screen.getByTestId("project-create-error").textContent).toContain("Enter a project name");
    expect(calls.filter((c) => c.method === "POST" && c.url.endsWith("/solspire/projects"))).toHaveLength(0);
  });
});
