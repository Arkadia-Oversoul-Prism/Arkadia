import { afterEach, describe, expect, it, vi } from "vitest";
import { createProject, validateProjectInput } from "./projectCreate";

afterEach(() => {
  vi.unstubAllGlobals();
});

function json(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } });
}

describe("project creation validation", () => {
  it("requires a non-empty name", () => {
    expect(validateProjectInput({ name: "   " })).toContain("name is required");
    expect(validateProjectInput({ name: "" })).toContain("name is required");
  });

  it("accepts a valid name and optional description", () => {
    expect(validateProjectInput({ name: "Aurora" })).toBeNull();
    expect(validateProjectInput({ name: "Aurora", description: "Platform work" })).toBeNull();
  });

  it("rejects over-long values", () => {
    expect(validateProjectInput({ name: "x".repeat(121) })).toContain("120");
    expect(validateProjectInput({ name: "Aurora", description: "x".repeat(501) })).toContain("500");
  });
});

describe("createProject", () => {
  it("posts to the canonical SolSpire projects endpoint and returns the server record", async () => {
    const fetchMock = vi.fn(async () =>
      json({
        ok: true,
        project: { id: "PRJ-NEW", name: "Aurora", status: "active", metadata: { description: "Platform work" } },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await createProject({ name: "  Aurora  ", description: "Platform work" });
    expect(result.project.id).toBe("PRJ-NEW");
    expect(result.project.name).toBe("Aurora");
    expect(result.project.description).toBe("Platform work");

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toContain("/solspire/projects");
    expect(init.method).toBe("POST");
    const body = JSON.parse(String(init.body));
    expect(body.name).toBe("Aurora");
    expect(body.template_id).toBe("enterprise");
    expect(body.metadata.description).toBe("Platform work");
  });

  it("surfaces the backend error and never fabricates a project", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ detail: "Project name must not be empty" }, 400)));
    await expect(createProject({ name: "Aurora" })).rejects.toThrow("Project name must not be empty");
  });

  it("rejects a response without a project record", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ ok: true })));
    await expect(createProject({ name: "Aurora" })).rejects.toThrow("did not return a created project");
  });

  it("does not issue a request when validation fails", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    await expect(createProject({ name: "  " })).rejects.toThrow("name is required");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
