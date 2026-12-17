import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

interface ProjectRow {
  id: string;
  name: string;
  status: string;
  metadata?: { description?: string };
}

interface Call {
  url: string;
  method: string;
  body?: string;
}

let projects: ProjectRow[];
let postMode: "success" | "error" | "pending";
let releasePost: (() => void) | null;
let calls: Call[];

const CREATED_ID = "created-project-1";

function json(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function installFetch(): void {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();
      calls.push({ url, method, body: typeof init?.body === "string" ? init.body : undefined });

      if (url.endsWith("/api/me")) {
        return json({
          user: {
            uid: "project-create-test",
            email: "project-create-test@test.invalid",
            display_name: "Project Create Test",
          },
        });
      }
      if (url.endsWith("/solspire/workspace")) {
        return json({
          workspace: { id: "WS-CANONICAL", display_name: "Canonical", workspace_type: "canonical" },
        });
      }
      if (url.endsWith("/solspire/projects") && method === "POST") {
        if (postMode === "error") {
          return json({ detail: "Project creation failed on the server" }, 500);
        }
        if (postMode === "pending") {
          await new Promise<void>((resolve) => {
            releasePost = resolve;
          });
        }
        const body = JSON.parse(String(init?.body)) as {
          name: string;
          template_id?: string;
          metadata?: { description?: string };
        };
        const project: ProjectRow = {
          id: CREATED_ID,
          name: body.name,
          status: "active",
          metadata: body.metadata,
        };
        projects = [project, ...projects];
        return json({ ok: true, project, integration_health: {} });
      }
      if (url.endsWith("/solspire/projects") && method === "GET") {
        return json({ projects, count: projects.length });
      }
      return json({});
    }),
  );
}

function postCalls(): Call[] {
  return calls.filter((call) => call.method === "POST" && call.url.endsWith("/solspire/projects"));
}

async function renderSelection() {
  vi.resetModules();
  const canonical = await import("../../canonical");
  const { ProjectRail } = await import("./ProjectRail");
  return render(
    <canonical.AuthProvider>
      <canonical.ProjectProvider>
        <ProjectRail />
      </canonical.ProjectProvider>
    </canonical.AuthProvider>,
  );
}

beforeEach(() => {
  vi.stubEnv("VITE_ARKADIA_TEST_IDENTITY", "1");
  projects = [];
  postMode = "success";
  releasePost = null;
  calls = [];
  installFetch();
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
  window.localStorage.clear();
  window.sessionStorage.clear();
});

describe("rail project selection and creation", () => {
  it("shows the create action with no projects and blocks a blank name", async () => {
    await renderSelection();

    await waitFor(() => expect(screen.getByTestId("projects-onboarding")).toBeTruthy());
    // A first-project workspace opens the creation form itself.
    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    await waitFor(() => expect(screen.getByTestId("project-create-name")).toBe(document.activeElement));

    fireEvent.click(screen.getByTestId("project-create-submit"));
    await waitFor(() => expect(screen.getByTestId("project-create-error").textContent).toContain("Enter a project name"));
    expect(postCalls()).toHaveLength(0);
  });

  it("creates, refreshes, selects and describes a real canonical project", async () => {
    await renderSelection();
    await waitFor(() => expect(screen.getByTestId("projects-onboarding")).toBeTruthy());

    // A first-project workspace opens the creation form itself.
    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    fireEvent.change(screen.getByTestId("project-create-name"), {
      target: { value: "  Aurora Workspace  " },
    });
    fireEvent.change(screen.getByTestId("project-create-description"), {
      target: { value: "  A short description  " },
    });
    fireEvent.click(screen.getByTestId("project-create-submit"));

    await waitFor(() => expect(screen.getByTestId("project-create-success")).toBeTruthy());
    expect(screen.getByTestId("project-create-success").textContent).toContain("Aurora Workspace");
    expect(screen.getByTestId("project-create-success").textContent).toContain("selected");

    const created = postCalls();
    expect(created).toHaveLength(1);
    expect(JSON.parse(created[0].body ?? "{}")).toEqual({
      name: "Aurora Workspace",
      template_id: "enterprise",
      metadata: { description: "A short description" },
    });

    await waitFor(() => expect(screen.getByTestId(`project-row-${CREATED_ID}`)).toBeTruthy());
    expect(screen.getByTestId(`project-row-${CREATED_ID}`).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByTestId("active-project").textContent).toContain("Aurora Workspace");
    expect(screen.getByText("A short description")).toBeTruthy();
    expect(screen.getByTestId("project-count").textContent).toContain("1 project(s) reported");
    expect(screen.queryByTestId("project-create-name")).toBeNull();

    // Creating and selecting a project must not start a mission or a Lab session.
    expect(calls.filter((call) => call.method === "POST" && call.url.includes("/api/lab/engineering/sessions"))).toHaveLength(0);
  });

  it("keeps the form open and reports failure without a phantom project", async () => {
    postMode = "error";
    await renderSelection();
    await waitFor(() => expect(screen.getByTestId("projects-onboarding")).toBeTruthy());

    // A first-project workspace opens the creation form itself.
    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    fireEvent.change(screen.getByTestId("project-create-name"), { target: { value: "Failing Project" } });
    fireEvent.click(screen.getByTestId("project-create-submit"));

    await waitFor(() => expect(screen.getByTestId("project-create-error")).toBeTruthy());
    expect(screen.getByTestId("project-create-error").textContent).toContain("could not confirm");
    expect(screen.queryByTestId("project-create-success")).toBeNull();
    expect(screen.queryByTestId(`project-row-${CREATED_ID}`)).toBeNull();
    expect(screen.getByTestId("projects-onboarding")).toBeTruthy();
    expect(screen.getByTestId("project-create-name")).toBeTruthy();
    expect(postCalls()).toHaveLength(1);
  });

  it("guards against duplicate submission while a request is in flight", async () => {
    postMode = "pending";
    await renderSelection();
    await waitFor(() => expect(screen.getByTestId("projects-onboarding")).toBeTruthy());

    // A first-project workspace opens the creation form itself.
    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    fireEvent.change(screen.getByTestId("project-create-name"), { target: { value: "Slow Project" } });
    const submit = screen.getByTestId("project-create-submit");
    fireEvent.click(submit);
    fireEvent.click(submit);

    await waitFor(() => expect(screen.getByTestId("project-create-submit").textContent).toContain("Creating"));
    expect((screen.getByTestId("project-create-submit") as HTMLButtonElement).disabled).toBe(true);
    expect(postCalls()).toHaveLength(1);

    releasePost?.();
    await waitFor(() => expect(screen.getByTestId("project-create-success")).toBeTruthy());
    await waitFor(() => expect(screen.getByTestId(`project-row-${CREATED_ID}`).getAttribute("aria-pressed")).toBe("true"));
    expect(postCalls()).toHaveLength(1);
  });

  it("restores the created project and selection after a fresh mount", async () => {
    const view = await renderSelection();
    await waitFor(() => expect(screen.getByTestId("projects-onboarding")).toBeTruthy());
    // A first-project workspace opens the creation form itself.
    await waitFor(() => expect(screen.getByTestId("project-create-form")).toBeTruthy());
    fireEvent.change(screen.getByTestId("project-create-name"), { target: { value: "Restored Project" } });
    fireEvent.click(screen.getByTestId("project-create-submit"));
    await waitFor(() => expect(screen.getByTestId("project-create-success")).toBeTruthy());
    const first = screen.getByTestId(`project-row-${CREATED_ID}`);
    expect(first.getAttribute("aria-pressed")).toBe("true");

    // Unmount and mount the provider again in the same browser session.
    view.unmount();
    await renderSelection();
    await waitFor(() =>
      expect(screen.getByTestId(`project-row-${CREATED_ID}`).getAttribute("aria-pressed")).toBe("true"),
    );
    expect(screen.getByTestId("active-project").textContent).toContain("Restored Project");
    expect(postCalls()).toHaveLength(1);
  });

  it("drops a remembered project that the live list does not contain", async () => {
    window.sessionStorage.setItem("arkadia.activeProjectId", "another-identity-project");
    await renderSelection();
    await waitFor(() => expect(screen.getByTestId("projects-onboarding")).toBeTruthy());
    expect(screen.queryByTestId("active-project")).toBeNull();
    expect(screen.getByTestId("no-active-project")).toBeTruthy();
    expect(window.sessionStorage.getItem("arkadia.activeProjectId")).toBeNull();
  });
});
