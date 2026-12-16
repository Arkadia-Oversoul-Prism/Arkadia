import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { CapabilitiesPanel } from "./CapabilitiesPanel";

function json(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubKnowledge() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/knowledge/status")) {
        return json({ total_notes: 3, total_projects: 1, total_edges: 2, total_timeline: 1, nodes_by_type: {}, relationships_by_type: {} });
      }
      if (url.endsWith("/api/knowledge/graph")) {
        return json({ nodes: [{ id: 1 }], edges: [{ relationship: "related", weight: 1 }] });
      }
      if (url.endsWith("/api/knowledge/search")) {
        return json({ fulltext: [{ uuid: "n1", title: "Retrieved note", content: "the body" }] });
      }
      return json({});
    }),
  );
}

describe("capability drawer", () => {
  it("reads Knowledge OS status and keeps result provenance", async () => {
    stubKnowledge();
    render(
      <CapabilitiesPanel capability="knowledge" projectId={null} projectName={null} onChange={() => undefined} onClose={() => undefined} />,
    );
    await waitFor(() => expect(screen.getByTestId("knowledge-status").textContent).toContain("3 notes"));
    fireEvent.change(screen.getByTestId("knowledge-search-input"), { target: { value: "continuity" } });
    fireEvent.click(screen.getByTestId("knowledge-search-submit"));
    await waitFor(() => expect(screen.getByTestId("knowledge-results")).toBeTruthy());
    expect(screen.getByText("Retrieved note")).toBeTruthy();
    expect(screen.getByText(/id n1 · mode fulltext/)).toBeTruthy();
    expect(screen.getByText(/related/)).toBeTruthy();
  });

  it("reports an unavailable Knowledge OS instead of empty success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/knowledge/search")) return json({ detail: "boom" }, 500);
        return json({ detail: "boom" }, 500);
      }),
    );
    render(
      <CapabilitiesPanel capability="knowledge" projectId={null} projectName={null} onChange={() => undefined} onClose={() => undefined} />,
    );
    await waitFor(() => expect(screen.getByTestId("knowledge-status").textContent).toContain("Unavailable"));
    fireEvent.change(screen.getByTestId("knowledge-search-input"), { target: { value: "x" } });
    fireEvent.click(screen.getByTestId("knowledge-search-submit"));
    await waitFor(() => expect(screen.getByTestId("knowledge-error")).toBeTruthy());
  });

  it("shows the unified canvas for Engineering and Weaver", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/canvas")) {
          return json({
            sections: {
              "engineering-lab": { counts: {}, sessions: [{ session_id: "S1", state: "AUTHORIZED" }], agents: [], automations: [] },
              arkana: { count: 0 },
              weaver: { sessions: [], runs: [{ state: "BLOCKED" }], orchestration: { poll: { mode: "poll" } } },
            },
            read_only: true,
          });
        }
        if (url.includes("/api/lab/engineering/repository")) {
          return json({ repository: { branch: "main", short_head: "abc", clean: true }, changes: { status: "empty", count: 0 } });
        }
        return json({});
      }),
    );
    const { unmount } = render(
      <CapabilitiesPanel capability="engineering" projectId={null} projectName={null} onChange={() => undefined} onClose={() => undefined} />,
    );
    await waitFor(() => expect(screen.getByTestId("engineering-repository")).toBeTruthy());
    expect(screen.getByTestId("engineering-sessions").textContent).toContain("AUTHORIZED");
    unmount();

    render(
      <CapabilitiesPanel capability="weaver" projectId={null} projectName={null} onChange={() => undefined} onClose={() => undefined} />,
    );
    await waitFor(() => expect(screen.getByTestId("weaver-status")).toBeTruthy());
    expect(screen.getByTestId("weaver-status").textContent).toContain("1 blocked");
  });

  it("requires a project before reading SolSpire and then shows the real context", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        json({
          project: { id: "PRJ-1", name: "Project", status: "active" },
          project_store: { tasks: [{ id: "T1", title: "Task", status: "open" }], files: [], events: [], repositories: [] },
          binding_state: { arkana: "PROJECT_CONTEXT_CAPABLE" },
        }),
      ),
    );
    const { unmount } = render(
      <CapabilitiesPanel capability="solspire" projectId={null} projectName={null} onChange={() => undefined} onClose={() => undefined} />,
    );
    expect(screen.getByTestId("solspire-no-project")).toBeTruthy();
    unmount();

    render(
      <CapabilitiesPanel capability="solspire" projectId="PRJ-1" projectName="Project" onChange={() => undefined} onClose={() => undefined} />,
    );
    await waitFor(() => expect(screen.getByTestId("solspire-runtime")).toBeTruthy());
    expect(screen.getByText("Task")).toBeTruthy();
    expect(screen.getByText("PROJECT_CONTEXT_CAPABLE")).toBeTruthy();
  });
});
