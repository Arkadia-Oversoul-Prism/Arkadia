import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AuthProvider, ProjectProvider } from "./canonical";
import { ArkadiaOneApp } from "./ArkadiaOneApp";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
  window.localStorage.clear();
  window.sessionStorage.clear();
});

function json(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function unauthenticatedResponse(): Response {
  return json({ detail: "Authentication required" }, 401);
}

describe("unauthenticated access", () => {
  it("renders the sign-in threshold and no protected mission operations", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => unauthenticatedResponse()));

    render(
      <AuthProvider>
        <ProjectProvider>
          <ArkadiaOneApp />
        </ProjectProvider>
      </AuthProvider>,
    );

    await waitFor(() => expect(screen.getByTestId("auth-threshold")).toBeTruthy());
    expect(screen.getByTestId("auth-unconfigured").textContent).toContain("No development bypass");
    expect(screen.getByTestId("signin-submit")).toBeTruthy();
    expect((screen.getByTestId("signin-submit") as HTMLButtonElement).disabled).toBe(true);

    expect(screen.queryByTestId("arkadia-one-mission")).toBeNull();
    expect(screen.queryByTestId("mission-execute")).toBeNull();
    expect(screen.queryByTestId("mission-authorize")).toBeNull();
    expect(screen.queryByTestId("mission-create")).toBeNull();
  });
});

describe("authenticated shell", () => {
  it("selects a real project and unblocks the mission binding", async () => {
    vi.stubEnv("VITE_ARKADIA_TEST_IDENTITY", "1");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/me")) {
          return json({
            user: {
              uid: "ao005-test-identity",
              email: "ao005-test-identity@test.invalid",
              display_name: "AO-005 Test Identity",
              role: "Guest",
            },
          });
        }
        if (url.endsWith("/solspire/projects")) {
          return json({
            projects: [{ project_id: "PRJ-1", name: "Real project", status: "active" }],
            count: 1,
          });
        }
        if (url.endsWith("/solspire/workspace")) {
          return json({
            workspace: {
              id: "WS-CANONICAL",
              display_name: "Canonical",
              workspace_type: "canonical",
            },
            canonical: true,
            subject_binding: "ao005-test-identity",
          });
        }
        if (url.endsWith("/api/lab/engineering/gateway")) {
          return json({ catalog: [] });
        }
        return json({});
      }),
    );

    vi.resetModules();
    const canonical = await import("./canonical");
    const app = await import("./ArkadiaOneApp");
    render(
      <canonical.AuthProvider>
        <canonical.ProjectProvider>
          <app.ArkadiaOneApp />
        </canonical.ProjectProvider>
      </canonical.AuthProvider>,
    );

    await waitFor(() => expect(screen.getByTestId("signed-in-identity")).toBeTruthy());
    expect(screen.getByTestId("test-identity-banner")).toBeTruthy();
    await waitFor(() => expect(screen.getByTestId("project-row-PRJ-1")).toBeTruthy());
    expect(screen.getByTestId("arkadia-one-mission")).toBeTruthy();
    expect(screen.getByTestId("binding-blocked").textContent).toContain("Select an existing project");

    fireEvent.click(screen.getByTestId("project-row-PRJ-1"));
    await waitFor(() => expect(screen.getByTestId("active-project").textContent).toContain("PRJ-1"));
    await waitFor(() => expect(screen.queryByTestId("binding-blocked")).toBeNull());
    expect(screen.getByTestId("mission-binding").textContent).toContain("WS-CANONICAL");
  });
});

