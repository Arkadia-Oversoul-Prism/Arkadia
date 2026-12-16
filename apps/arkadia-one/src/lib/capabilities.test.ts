import { describe, expect, it } from "vitest";
import {
  readCanvas,
  readKnowledgeGraph,
  readKnowledgeStatus,
  readProjectRuntime,
  readRepositoryObservation,
} from "./capabilities";

describe("capability readers", () => {
  it("projects the unified canvas sections", () => {
    const canvas = readCanvas({
      subject_ref: "uid-1",
      surfaces: ["engineering-lab", "arkana", "weaver"],
      read_only: true,
      sections: {
        "engineering-lab": {
          counts: { sessions: 2, runs: 3 },
          sessions: [
            { session_id: "S1", state: "AUTHORIZED", objective: "read", project_ref: "PRJ-1", authorization_ref: "AUTH-1", updated_at: "2026-01-01" },
          ],
          agents: [{}, {}],
          automations: [{}],
          authority: { mode: "human" },
        },
        arkana: { count: 4, threads: [] },
        weaver: {
          sessions: [{}],
          runs: [{ run_id: "R1", state: "BLOCKED" }, { run_id: "R2", state: "FAILED" }],
          orchestration: { poll: { mode: "poll", updated_at: "2026-01-02" } },
        },
      },
    });
    expect(canvas.readOnly).toBe(true);
    expect(canvas.lab.counts.sessions).toBe(2);
    expect(canvas.lab.sessions[0]).toMatchObject({ sessionId: "S1", state: "AUTHORIZED", authorizationRef: "AUTH-1" });
    expect(canvas.weaver).toMatchObject({ runs: 2, blocked: 1, failed: 1, pollMode: "poll" });
    expect(canvas.arkana.threadCount).toBe(4);
  });

  it("refuses an unrecognised canvas instead of reporting empty success", () => {
    expect(() => readCanvas({})).toThrow();
    expect(() => readCanvas(null)).toThrow();
  });

  it("reads Knowledge OS status and graph", () => {
    const status = readKnowledgeStatus({
      total_notes: 12,
      total_projects: 2,
      total_edges: 7,
      total_timeline: 3,
      nodes_by_type: { note: 9, conversation: 3 },
      relationships_by_type: { related: 5 },
    });
    expect(status).toMatchObject({ notes: 12, projects: 2, edges: 7, timeline: 3 });
    expect(status.nodesByType[0]).toEqual({ type: "note", count: 9 });

    const nested = readKnowledgeStatus({
      status: "operational",
      vault: { notes: 41, projects: 0, chunks: 174 },
      graph: { edges: 0 },
      timeline: { events: 271 },
      nodes_by_type: { document: 36 },
      relationships_by_type: {},
    });
    expect(nested).toMatchObject({ notes: 41, projects: 0, edges: 0, timeline: 271 });

    const graph = readKnowledgeGraph({
      nodes: [{ id: 1 }, { id: 2 }],
      edges: [{ relationship: "related", weight: 2 }, { relationship: "related", weight: 1 }],
    });
    expect(graph.nodes).toBe(2);
    expect(graph.edges).toBe(2);
    expect(graph.relationships[0]).toEqual({ relationship: "related", weight: 3 });
  });

  it("reads project runtime context and binding state", () => {
    const runtime = readProjectRuntime({
      project: { id: "PRJ-1", name: "Project", status: "active" },
      project_store: {
        tasks: [{ id: "T1", title: "Task", status: "open" }],
        files: [{ id: "F1", name: "file.md" }],
        events: [{ id: "E1", event_type: "created" }],
        repositories: [{ id: "R1", name: "repo" }],
      },
      binding_state: { arkana: "PROJECT_CONTEXT_CAPABLE" },
    });
    expect(runtime.project?.id).toBe("PRJ-1");
    expect(runtime.tasks[0]).toMatchObject({ id: "T1", status: "open" });
    expect(runtime.bindingState.arkana).toBe("PROJECT_CONTEXT_CAPABLE");
  });

  it("validates the repository observation", () => {
    expect(() => readRepositoryObservation({})).toThrow();
    const observation = readRepositoryObservation({
      repository: { branch: "main", head: "abc", short_head: "abc", clean: true },
      changes: { status: "empty", count: 0 },
    });
    expect(observation.repository.branch).toBe("main");
  });
});
