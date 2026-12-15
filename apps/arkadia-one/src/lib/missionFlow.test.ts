import { describe, expect, it } from "vitest";
import type { LabSession, ProjectRef, WorkspaceRef } from "../canonical";
import {
  OPERATION_EXPLANATIONS,
  authorizationOperations,
  authorizeBlockReason,
  bindingBlockReason,
  buildGitStatusOperation,
  buildReadOperations,
  canAttemptBeforeAuthorization,
  canAuthorize,
  canCreateMission,
  canExecute,
  createMissionBlockReason,
  deriveMissionProgress,
  executeBlockReason,
  operationAvailability,
  operationBlockReason,
  parseTargets,
  readMissionPhase,
  readTerminal,
  unavailableOperationReason,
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

  it("builds a GIT_STATUS-only operation with no target", () => {
    expect(buildGitStatusOperation()).toEqual({ kind: "git_status", target: "" });
  });

  it("makes GIT_STATUS available independently of the isolated runtime", () => {
    const availability = operationAvailability({ runtimeReady: false, gitStatusReady: true });
    expect(availability.git_status.available).toBe(true);
    expect(availability.read.available).toBe(false);
    expect(availability.list.available).toBe(false);
  });

  it("does not claim an operation is unavailable before the binding is known", () => {
    const availability = operationAvailability({ bindingReady: false });
    for (const operation of ["read", "list", "git_status"] as const) {
      expect(availability[operation].available).toBe(false);
      expect(availability[operation].reason).toContain("Select a project");
    }
  });

  it("blocks creation and execution when the selected operation is unavailable", () => {
    const availability = operationAvailability({ runtimeReady: true, gitStatusReady: false });
    expect(unavailableOperationReason(["git_status"], availability)).toContain(
      "GIT_STATUS is unavailable",
    );
    expect(
      createMissionBlockReason({
        objective: "observe",
        targets: [],
        enabled: ["git_status"],
        project,
        workspace,
        session: null,
        busy: false,
        operationAvailability: availability,
      }),
    ).toContain("GIT_STATUS is unavailable");
    expect(
      executeBlockReason({
        session: session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" }),
        run: null,
        busy: false,
        enabled: ["git_status"],
        targets: [],
        operationAvailability: availability,
      }),
    ).toContain("GIT_STATUS is unavailable");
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

describe("permission explanations", () => {
  it("explains which operations require a target path", () => {
    expect(OPERATION_EXPLANATIONS.read).toContain("Requires at least one target path");
    expect(OPERATION_EXPLANATIONS.list).toContain("Requires at least one target path");
    expect(OPERATION_EXPLANATIONS.git_status).toContain("Needs no target path");
  });
});

describe("action blockers", () => {
  it("explains every reason mission creation is disabled", () => {
    const base = {
      objective: "inspect",
      targets: ["README.md"],
      enabled: ["read"] as const,
      session: null,
      busy: false,
    };
    expect(createMissionBlockReason({ ...base, project: null, workspace })).toContain(
      "Select an existing project",
    );
    expect(createMissionBlockReason({ ...base, project, workspace: null })).toContain(
      "canonical workspace",
    );
    expect(createMissionBlockReason({ ...base, objective: "  ", project, workspace })).toContain(
      "mission objective",
    );
    expect(createMissionBlockReason({ ...base, targets: [], project, workspace })).toContain(
      "target",
    );
    expect(
      createMissionBlockReason({ ...base, session: session(), project, workspace }),
    ).toContain("already exists");
    expect(createMissionBlockReason({ ...base, project, workspace })).toBeNull();
  });

  it("does not require the user to pre-register an agent", () => {
    const base = {
      agentId: null,
      autoRegisterAgent: true,
      objective: "inspect",
      targets: ["README.md"],
      enabled: ["read"] as const,
      project,
      workspace,
      session: null,
      busy: false,
    };
    expect(canCreateMission(base)).toBe(true);
    expect(canCreateMission({ ...base, autoRegisterAgent: false })).toBe(false);
  });

  it("explains why authorization is unavailable", () => {
    expect(authorizeBlockReason(null, false)).toContain("Create the mission");
    expect(authorizeBlockReason(session(), false)).toBeNull();
    expect(authorizeBlockReason(session({ authorization_ref: "AUTH-1" }), false)).toContain(
      "already recorded",
    );
  });

  it("keeps execution blocked before authorization", () => {
    expect(
      executeBlockReason({
        session: session(),
        run: null,
        busy: false,
        enabled: ["read"],
        targets: ["README.md"],
      }),
    ).toContain("not an authorization");
  });

  it("keeps execution blocked when the isolated runtime is unavailable", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    expect(
      executeBlockReason({
        session: authorized,
        run: null,
        busy: false,
        enabled: ["read"],
        targets: ["README.md"],
        runtimeReady: false,
      }),
    ).toContain("runtime");
    expect(
      executeBlockReason({
        session: authorized,
        run: null,
        busy: false,
        enabled: ["git_status"],
        targets: [],
        runtimeReady: false,
      }),
    ).toBeNull();
  });
});

describe("results phases", () => {
  it("reports no mission as not started", () => {
    expect(readMissionPhase(null, null).phase).toBe("NOT_STARTED");
  });

  it("reports an unauthorized mission as awaiting authorization", () => {
    expect(readMissionPhase(session(), null).phase).toBe("AWAITING_AUTHORIZATION");
  });

  it("reports an authorized mission without a run as not started", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    const phase = readMissionPhase(authorized, null);
    expect(phase.phase).toBe("NOT_STARTED");
    expect(phase.detail).toContain("authorized");
  });

  it("reports a running run as running", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    expect(
      readMissionPhase(authorized, {
        run_id: "RUN-1",
        session_id: "SES-1",
        state: "RUNNING",
        result_state: "PENDING",
      }).phase,
    ).toBe("RUNNING");
  });

  it("reports a blocked run as blocked", () => {
    const authorized = session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" });
    expect(
      readMissionPhase(authorized, {
        run_id: "RUN-1",
        session_id: "SES-1",
        state: "BLOCKED",
        result_state: "BLOCKED",
        failure_kind: "worker_unavailable",
      }).phase,
    ).toBe("BLOCKED");
  });

  it("never reports a review boundary as completion", () => {
    const review = session({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" });
    const phase = readMissionPhase(review, {
      run_id: "RUN-1",
      session_id: "SES-1",
      state: "VERIFYING",
      result_state: "IMPLEMENTED",
    });
    expect(phase.phase).toBe("AWAITING_REVIEW");
    expect(phase.label).toContain("Awaiting human review");
    expect(phase.detail).toContain("not an acceptance");
  });

  it("reports completion only for the server's COMPLETED state", () => {
    expect(
      readMissionPhase(session({ state: "COMPLETED", authorization_ref: "AUTH-1" }), null).phase,
    ).toBe("COMPLETED");
  });
});

describe("guided progression", () => {
  function progress(overrides: Partial<Parameters<typeof deriveMissionProgress>[0]> = {}) {
    return deriveMissionProgress({
      project,
      workspace,
      objective: "Inspect the README",
      targets: ["README.md"],
      enabled: ["read"],
      session: null,
      run: null,
      evidenceState: "IDLE",
      busy: false,
      runtimeReady: true,
      ...overrides,
    });
  }

  it("starts at project selection and uses the binding blocker as the next action", () => {
    const result = progress({ project: null });
    expect(result.currentStep).toBe(1);
    expect(result.steps[0].status).toBe("current");
    expect(result.nextAction).toContain("Select an existing project");
    expect(result.nextAction).toBe(result.blocker);
  });

  it("blocks on a missing canonical workspace", () => {
    const result = progress({ workspace: null });
    expect(result.currentStep).toBe(1);
    expect(result.steps[0].status).toBe("blocked");
    expect(result.nextAction).toContain("canonical workspace");
  });

  it("asks for an objective before anything else", () => {
    const result = progress({ objective: "   " });
    expect(result.currentStep).toBe(2);
    expect(result.nextAction).toContain("mission objective");
    expect(result.nextAction).toBe(result.blocker);
  });

  it("explains missing targets instead of leaving creation unexplained", () => {
    const result = progress({ targets: [] });
    expect(result.currentStep).toBe(3);
    expect(result.nextAction).toContain("target");
    expect(result.nextAction).toBe(result.blocker);
  });

  it("does not recommend agent deployment", () => {
    const result = progress();
    expect(result.currentStep).toBe(3);
    expect(result.nextAction).toContain("Create the project-bound mission");
    expect(result.nextAction.toLowerCase()).not.toContain("deploy");
  });

  it("never recommends an unauthorized execution attempt", () => {
    const result = progress({ session: session() });
    expect(result.currentStep).toBe(4);
    expect(result.nextAction).toContain("human authorization");
    expect(result.nextAction.toLowerCase()).not.toContain("attempt");
  });

  it("asks for execution after authorization", () => {
    const result = progress({
      session: session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" }),
    });
    expect(result.currentStep).toBe(5);
    expect(result.nextAction).toContain("Execute");
  });

  it("reports the runtime blocker instead of execution when gated", () => {
    const result = progress({
      session: session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" }),
      runtimeReady: false,
    });
    expect(result.steps[4].status).toBe("blocked");
    expect(result.currentStep).toBe(5);
    expect(result.nextAction).toContain("runtime");
  });

  it("does not gate a GIT_STATUS-only mission on the isolated runtime", () => {
    const result = progress({
      session: session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" }),
      enabled: ["git_status"],
      targets: [],
      runtimeReady: false,
    });
    expect(result.steps[4].status).toBe("current");
    expect(result.nextAction).toContain("Execute");
  });

  it("reports a blocked run and its reason", () => {
    const result = progress({
      session: session({ state: "AUTHORIZED", authorization_ref: "AUTH-1" }),
      run: {
        run_id: "RUN-1",
        session_id: "SES-1",
        state: "BLOCKED",
        result_state: "BLOCKED",
        failure_kind: "worker_unavailable",
      },
    });
    expect(result.phase.phase).toBe("BLOCKED");
    expect(result.steps[4].status).toBe("blocked");
    expect(result.nextAction).toContain("blocked");
  });

  it("points at human review, not acceptance, after a run", () => {
    const result = progress({
      session: session({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" }),
      run: {
        run_id: "RUN-1",
        session_id: "SES-1",
        state: "VERIFYING",
        result_state: "IMPLEMENTED",
      },
      evidenceState: "LIVE",
    });
    expect(result.phase.phase).toBe("AWAITING_REVIEW");
    expect(result.nextAction).toContain("proposal");
  });

  it("marks evidence inspection complete once the server read settles", () => {
    const run = {
      run_id: "RUN-1",
      session_id: "SES-1",
      state: "VERIFYING",
      result_state: "IMPLEMENTED",
    };
    const loading = progress({
      session: session({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" }),
      run,
      evidenceState: "LOADING",
    });
    expect(loading.steps[5].status).toBe("current");
    const live = progress({
      session: session({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" }),
      run,
      evidenceState: "LIVE",
    });
    expect(live.steps[5].status).toBe("complete");
  });
});
