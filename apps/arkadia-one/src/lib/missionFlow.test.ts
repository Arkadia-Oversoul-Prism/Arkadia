import { describe, expect, it } from "vitest";
import type { LabSession, ProjectRef, WorkspaceRef } from "../canonical";
import {
  authorizationOperations,
  bindingBlockReason,
  buildReadOperations,
  canAttemptBeforeAuthorization,
  canAuthorize,
  canCreateMission,
  canExecute,
  operationBlockReason,
  parseTargets,
  readTerminal,
} from "./missionFlow";

const project: ProjectRef = { id: "PRJ-1", name: "Project", status: "active" };
const workspace: WorkspaceRef = { id: "WS-1", displayName: "Workspace", workspaceType: "canonical" };

function session(overrides: Partial<LabSession> = {}): LabSession {
  return {
    session_id: "SES-1",
    subject_ref: "uid-1",
    workspace_ref: workspace.id,
    agent_id: "AGT-1",
    state: "PROPOSED",
    objective: "inspect",
    ...overrides,
  };
}

describe("project and workspace binding", () => {
  it("blocks mission creation without a project", () => {
    expect(bindingBlockReason(null, workspace)).toContain("Select an existing project");
  });

  it("blocks mission creation without the canonical workspace", () => {
    expect(bindingBlockReason(project, null)).toContain("canonical workspace");
  });

  it("allows creation only when both are known", () => {
    expect(bindingBlockReason(project, workspace)).toBeNull();
  });

  it("is enforced by canCreateMission", () => {
    const base = {
      agentId: "AGT-1",
      objective: "inspect",
      targets: ["README.md"],
      enabled: ["read"] as const,
      session: null,
      busy: false,
    };
    expect(canCreateMission({ ...base, project: null, workspace })).toBe(false);
    expect(canCreateMission({ ...base, project, workspace: null })).toBe(false);
    expect(canCreateMission({ ...base, project, workspace })).toBe(true);
  });
});

describe("read-only operation catalog", () => {
  it("requires at least one operation", () => {
    expect(operationBlockReason([], ["README.md"])).toContain("at least one");
  });

  it("requires targets for READ and LIST but not for GIT_STATUS alone", () => {
    expect(operationBlockReason(["read"], [])).toContain("target");
    expect(operationBlockReason(["list"], [])).toContain("target");
    expect(operationBlockReason(["git_status"], [])).toBeNull();
  });

  it("never builds a write operation", () => {
    const operations = buildReadOperations(["README.md", "src"], ["read", "list", "git_status"]);
    expect(operations.map((operation) => operation.kind)).toEqual(["read", "read", "list", "list"]);
    expect(operations.some((operation) => (operation.kind as string) === "write")).toBe(false);
  });

  it("records exactly the selected permitted operations in the grant", () => {
    expect(authorizationOperations(["read", "list", "git_status"])).toEqual([
      "read",
      "list",
      "git_status",
    ]);
    expect(authorizationOperations(["git_status"])).toEqual(["git_status"]);
  });

  it("normalises and deduplicates targets", () => {
    expect(parseTargets("README.md, src/\nREADME.md, , app.ts")).toEqual([
      "README.md",
      "src/",
      "app.ts",
    ]);
  });
});

describe("session != authorization", () => {
  it("offers a pre-authorization attempt only before a grant is attached", () => {
    expect(canAttemptBeforeAuthorization(session(), false)).toBe(true);
    expect(canAttemptBeforeAuthorization(session({ authorization_ref: "AUTH-1" }), false)).toBe(false);
  });

  it("offers authorization as a separate act", () => {
    expect(canAuthorize(session(), false)).toBe(true);
    expect(canAuthorize(session({ authorization_ref: "AUTH-1" }), false)).toBe(false);
  });

  it("refuses execution before authorization", () => {
    expect(
      canExecute({ session: session(), run: null, busy: false, enabled: ["read"], targets: ["README.md"] }),
    ).toBe(false);
  });

  it("allows execution only after the server reports a grant and an executable state", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    expect(
      canExecute({ session: authorized, run: null, busy: false, enabled: ["read"], targets: ["README.md"] }),
    ).toBe(true);
    expect(
      canExecute({
        session: session({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" }),
        run: null,
        busy: false,
        enabled: ["read"],
        targets: ["README.md"],
      }),
    ).toBe(false);
    expect(
      canExecute({ session: authorized, run: { run_id: "RUN-1" }, busy: false, enabled: ["read"], targets: ["README.md"] }),
    ).toBe(false);
  });

  it("gates execution until the isolated runtime reports AVAILABLE", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    const base = { session: authorized, run: null, busy: false, enabled: ["read"] as const, targets: ["README.md"] };
    expect(canExecute({ ...base, runtimeReady: false })).toBe(false);
    expect(canExecute({ ...base, runtimeReady: true })).toBe(true);
  });

  it("does not require the isolated worker for a GIT_STATUS-only observation", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    expect(
      canExecute({
        session: authorized,
        run: null,
        busy: false,
        enabled: ["git_status"],
        targets: [],
        runtimeReady: false,
      }),
    ).toBe(true);
  });

  it("allows a retry only after a blocked worker preflight attempt", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    const base = { session: authorized, busy: false, enabled: ["read"] as const, targets: ["README.md"] };
    expect(
      canExecute({
        ...base,
        run: { run_id: "RUN-1", result_state: "BLOCKED", failure_kind: "worker_unavailable" },
      }),
    ).toBe(true);
    expect(
      canExecute({
        ...base,
        run: { run_id: "RUN-2", result_state: "BLOCKED" },
      }),
    ).toBe(false);
  });
});

describe("terminal state reading", () => {
  it("never upgrades READY_FOR_REVIEW to acceptance", () => {
    const reading = readTerminal("READY_FOR_REVIEW");
    expect(reading.accepted).toBe(false);
    expect(reading.label).toContain("awaiting human review");
    expect(reading.label).toContain("not an acceptance");
    expect(reading.label).toContain("not a completion");
  });

  it("treats VERIFYING as a review boundary, not a completion", () => {
    expect(readTerminal("VERIFYING").accepted).toBe(false);
  });

  it("reads only the server's COMPLETED state as human acceptance", () => {
    expect(readTerminal("COMPLETED").accepted).toBe(true);
    expect(readTerminal("COMPLETED").label).toContain("human-recorded acceptance");
  });

  it("renders BLOCKED as blocked", () => {
    expect(readTerminal("BLOCKED").accepted).toBe(false);
    expect(readTerminal("BLOCKED").label).toContain("BLOCKED");
  });
});
