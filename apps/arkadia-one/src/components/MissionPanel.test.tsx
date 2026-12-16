import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiError } from "../canonical";
import type {
  LabAgent,
  LabAuthorization,
  LabSession,
  LabSessionView,
  ProjectRef,
  WorkspaceRef,
} from "../canonical";
import type { IsolatedRuntimeHealth, MissionApi, RepositoryObservation } from "../lib/missionApi";
import { MissionPanel } from "./MissionPanel";

const project: ProjectRef = { id: "PRJ-1", name: "Real project", status: "active" };
const workspace: WorkspaceRef = { id: "WS-CANONICAL", displayName: "Canonical", workspaceType: "canonical" };

function makeSession(overrides: Partial<LabSession> = {}): LabSession {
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

function makeView(session: LabSession, overrides: Partial<LabSessionView> = {}): LabSessionView {
  return {
    session,
    runs: [],
    events: [],
    evidence: [],
    artifacts: [],
    ...overrides,
  };
}

function authorization(): LabAuthorization {
  return {
    authorization_id: "AUTH-1",
    originated_by: "human",
    scope_ref: "SES-1",
    operations_allowed: ["read", "list", "git_status"],
    duration_minutes: 60,
    merge: false,
    production: false,
    merge_prohibited: true,
    production_prohibited: true,
    created_at: "2026-01-01T00:00:00Z",
  };
}

function observation(): RepositoryObservation {
  return {
    schema: "arkadia.lab.repository/1",
    observed_at: "2026-01-01T00:00:00Z",
    repository: {
      branch: "main",
      head: "a".repeat(40),
      short_head: "a".repeat(12),
      remote: "https://example.invalid/repo.git",
      remote_redacted: true,
      status: "observed",
      reason: null,
      clean: false,
    },
    changes: {
      status: "observed",
      reason: null,
      files: [],
      count: 2,
      truncated: false,
    },
    diff: {
      unstaged: { status: "observed", reason: null, text: "+one\n", chars: 5, truncated: false },
      staged: { status: "empty", reason: null, text: "", chars: 0, truncated: false },
    },
    boundary: "read-only git observation",
  };
}

function integrationHealth(
  overrides: Partial<IsolatedRuntimeHealth["capabilities"]["isolated_execution"]["detail"]> = {},
  state: IsolatedRuntimeHealth["capabilities"]["isolated_execution"]["state"] = "AVAILABLE",
): IsolatedRuntimeHealth {
  return {
    contract: "solspire.integration-health.v1",
    project_id: project.id,
    capabilities: {
      isolated_execution: {
        capability: "isolated_execution",
        state,
        detail: {
          transport: "worker",
          worker_configured: true,
          worker_reachable: true,
          signature_configured: true,
          image_digest_configured: true,
          runtime_available: true,
          image_present: true,
          smoke_test_passed: true,
          work_root_writable: true,
          last_successful_health_check: "2026-01-01T00:00:00Z",
          worker_version: "1.0.0",
          reason: null,
          ...overrides,
        },
      },
    },
  };
}

interface FakeApi {
  api: MissionApi;
  registerAgent: ReturnType<typeof vi.fn>;
  createSession: ReturnType<typeof vi.fn>;
  authorizeSession: ReturnType<typeof vi.fn>;
  getSessionView: ReturnType<typeof vi.fn>;
  getGatewayView: ReturnType<typeof vi.fn>;
  executeReadOnly: ReturnType<typeof vi.fn>;
  observeRepository: ReturnType<typeof vi.fn>;
  getIntegrationHealth: ReturnType<typeof vi.fn>;
  reviewEvidence: ReturnType<typeof vi.fn>;
  setView: (view: LabSessionView) => void;
}

function makeFake(view: LabSessionView): FakeApi {
  let current = view;
  const registerAgent = vi.fn(async (role: string, displayName: string): Promise<LabAgent> => ({
    agent_id: "AGT-1",
    role,
    display_name: displayName,
    capabilities: ["READ", "OBSERVE"],
    tool_access: { tools: ["read", "list", "git_status"], write_allowed: false },
  }));
  const createSession = vi.fn(
    async (workspaceRef: string, agentId: string, objective: string, projectRef?: string | null) => {
      const created = makeSession({
        workspace_ref: workspaceRef,
        agent_id: agentId,
        objective,
        project_ref: projectRef ?? null,
      });
      current = makeView(created);
      return created;
    },
  );
  const authorizeSession = vi.fn(async () => {
    const authorized = makeSession({
      state: "AUTHORIZED",
      authorization_ref: "AUTH-1",
      objective: current.session.objective,
    });
    current = makeView(authorized);
    return { authorization: authorization(), session: authorized };
  });
  const getSessionView = vi.fn(async () => current);
  const getGatewayView = vi.fn(async () => ({ catalog: [] }));
  const executeReadOnly = vi.fn(async () => {
    const run = {
      run_id: "RUN-1",
      session_id: current.session.session_id,
      state: "VERIFYING",
      result_state: "IMPLEMENTED",
      evidence_refs: ["EVD-1"],
      artifact_refs: [],
      observations: [],
    };
    current = makeView(current.session, { runs: [run] });
    return run;
  });
  const observeRepository = vi.fn(async () => observation());
  const getIntegrationHealth = vi.fn(async () => integrationHealth());
  const reviewEvidence = vi.fn(async (_sessionId: string, evidenceId: string, decision: "APPROVED" | "REJECTED") => {
    const review = { decision, reviewer_ref: "uid-1", reviewed_at: "2026-12-16T18:00:00Z", rationale: "" };
    current = makeView(current.session, {
      ...current,
      evidence: (current.evidence ?? []).map((item) => item.evidence_id === evidenceId ? { ...item, review } : item),
    });
    return { evidence_id: evidenceId, review };
  });

  const api = {
    registerAgent,
    createSession,
    authorizeSession,
    getSessionView,
    getGatewayView,
    executeReadOnly,
    observeRepository,
    getIntegrationHealth,
    reviewEvidence,
  } as unknown as MissionApi;

  return {
    api,
    registerAgent,
    createSession,
    authorizeSession,
    getSessionView,
    getGatewayView,
    executeReadOnly,
    observeRepository,
    getIntegrationHealth,
    reviewEvidence,
    setView: (next) => {
      current = next;
    },
  };
}

async function renderPanel(
  fake: FakeApi,
  boundProject: ProjectRef | null = project,
  boundWorkspace: WorkspaceRef | null = workspace,
) {
  const result = render(
    <MissionPanel uid="uid-1" project={boundProject} workspace={boundWorkspace} api={fake.api} />,
  );
  await waitFor(() => expect(fake.getGatewayView).toHaveBeenCalled());
  if (boundProject?.id) {
    await waitFor(() => expect(fake.getIntegrationHealth).toHaveBeenCalledWith(boundProject.id));
  }
  return result;
}

interface CreateOptions {
  objective?: string;
  targets?: string;
  includeRead?: boolean;
  includeList?: boolean;
}

/**
 * Fill a valid mission and create it.
 *
 * The default enabled set is GIT_STATUS only, so READ/LIST are explicitly
 * enabled here. Agent registration happens inside the create action.
 */
async function createMission(fake: FakeApi, options: CreateOptions = {}) {
  fireEvent.change(screen.getByTestId("mission-objective"), {
    target: { value: options.objective ?? "Inspect the README" },
  });
  if (options.targets !== "") {
    fireEvent.change(screen.getByTestId("mission-targets"), {
      target: { value: options.targets ?? "README.md" },
    });
  }
  if (options.includeRead !== false) {
    fireEvent.click(screen.getByTestId("operation-read"));
  }
  if (options.includeList !== false) {
    fireEvent.click(screen.getByTestId("operation-list"));
  }
  await waitFor(() =>
    expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(false),
  );
  fireEvent.click(screen.getByTestId("mission-create"));
  await waitFor(() => expect(fake.createSession).toHaveBeenCalledTimes(1));
  await waitFor(() => expect(screen.getByTestId("mission-session")).toBeTruthy());
}

beforeEach(() => {
  window.localStorage.clear();
});

describe("project/workspace binding is enforced", () => {
  it("blocks creation and explains why when no project is selected", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake, null, workspace);
    expect(screen.getByTestId("binding-blocked").textContent).toContain("Select an existing project");
    expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByTestId("mission-create-hint").textContent).toContain(
      "Select an existing project",
    );
    expect(screen.getByTestId("mission-next-decision").textContent).toContain(
      "Select an existing project",
    );
  });

  it("blocks creation when the canonical workspace is missing", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake, project, null);
    expect(screen.getByTestId("binding-blocked").textContent).toContain("canonical workspace");
    expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(true);
  });

  it("creates the session with the selected project, canonical workspace and internal agent", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    expect(fake.registerAgent).toHaveBeenCalledTimes(1);
    expect(fake.createSession).toHaveBeenCalledWith(
      workspace.id,
      "AGT-1",
      "Inspect the README",
      project.id,
    );
    expect(screen.getByTestId("mission-session").textContent).toContain("PRJ-1");
    expect(screen.getByTestId("mission-session").textContent).toContain(workspace.id);
  });

  it("restores the mission's project binding when resuming without a selected project", async () => {
    window.localStorage.setItem(
      "arkadia_engineering_lab_mission_session:uid-1",
      JSON.stringify({ session_id: "SES-1" }),
    );
    const fake = makeFake(
      makeView(
        makeSession({ project_ref: project.id, state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" }),
      ),
    );
    const selectProject = vi.fn();
    render(
      <MissionPanel
        uid="uid-1"
        project={null}
        workspace={workspace}
        api={fake.api}
        projects={[project]}
        onSelectProject={selectProject}
      />,
    );
    await waitFor(() => expect(screen.getByTestId("mission-resume")).toBeTruthy());
    fireEvent.click(screen.getByTestId("mission-resume"));
    await waitFor(() => expect(selectProject).toHaveBeenCalledWith(project.id));
  });
});

describe("the ordinary workflow has no pre-authorization attempt", () => {
  it("does not expose agent deployment or an attempt-before-authorization control", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    expect(screen.queryByTestId("mission-deploy-agent")).toBeNull();
    expect(screen.queryByTestId("mission-attempt")).toBeNull();
    expect((screen.getByTestId("mission-objective") as HTMLInputElement).value).toBe("");
    expect((screen.getByTestId("mission-objective") as HTMLInputElement).placeholder).toContain(
      "e.g.",
    );
  });

  it("keeps execution disabled before authorization and explains why", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    expect((screen.getByTestId("mission-execute") as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByTestId("mission-execute-hint").textContent).toContain(
      "Record a separate human authorization",
    );
    expect(fake.executeReadOnly).not.toHaveBeenCalled();
    expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe(
      "AWAITING_AUTHORIZATION",
    );
  });
});

describe("authorization is separate and demonstrable", () => {
  it("records a distinct human authorization naming only the permitted operations", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalledTimes(1));
    expect(fake.authorizeSession).toHaveBeenCalledWith("SES-1", ["read", "list", "git_status"], 60);
    await waitFor(() =>
      expect((screen.getByTestId("mission-execute") as HTMLButtonElement).disabled).toBe(false),
    );
    expect(fake.executeReadOnly).not.toHaveBeenCalled();
    expect(screen.getByTestId("mission-authorization-recorded").textContent).toContain("AUTH-1");
  });

  it("does not let selection or mission creation imply authorization", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    expect(screen.getByTestId("mission-session").textContent).not.toContain("auth AUTH-1");
    expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe(
      "AWAITING_AUTHORIZATION",
    );
  });
});

describe("only permitted read-only operations execute", () => {
  it("sends READ/LIST to bounded execution and GIT_STATUS to the authorized repository read", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalled());
    fireEvent.click(screen.getByTestId("mission-execute"));
    await waitFor(() => expect(fake.executeReadOnly).toHaveBeenCalledTimes(1));

    const [sessionId, objective, operations, acceptance] = fake.executeReadOnly.mock.calls[0];
    expect(sessionId).toBe("SES-1");
    expect(objective).toBe("Inspect the README");
    expect(operations).toEqual([
      { kind: "read", target: "README.md" },
      { kind: "list", target: "README.md" },
    ]);
    expect(operations.some((operation: { kind: string }) => operation.kind === "write")).toBe(false);
    expect(acceptance.length).toBeGreaterThan(0);

    await waitFor(() => expect(fake.observeRepository).toHaveBeenCalledWith("SES-1"));
    expect(screen.getByTestId("mission-repository").textContent).toContain("main");
    expect(screen.getByTestId("mission-repository").textContent).toContain("2 file(s)");
  });

  it("has no write operation control and explains target requirements", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    expect(screen.getByTestId("operation-read")).toBeTruthy();
    expect(screen.getByTestId("operation-list")).toBeTruthy();
    expect(screen.getByTestId("operation-git_status")).toBeTruthy();
    expect(screen.queryByTestId("operation-write")).toBeNull();
    const operations = screen.getByTestId("mission-operations").textContent ?? "";
    expect(operations).toContain("Requires at least one target path");
    expect(operations).toContain("Needs no target path");
  });

  it("offers a valid default configuration that does not dead-end on targets", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    fireEvent.change(screen.getByTestId("mission-objective"), {
      target: { value: "Observe the repository status only" },
    });
    await waitFor(() =>
      expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(screen.getByTestId("mission-create"));
    await waitFor(() => expect(fake.createSession).toHaveBeenCalledTimes(1));
    expect(fake.executeReadOnly).not.toHaveBeenCalled();
  });

  it("executes GIT_STATUS as a persisted run and restores the evidence on resume", async () => {
    const fake = makeFake(makeView(makeSession()));
    const first = await renderPanel(fake);
    fireEvent.change(screen.getByTestId("mission-objective"), {
      target: { value: "Observe the repository status only" },
    });
    await waitFor(() =>
      expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(screen.getByTestId("mission-create"));
    await waitFor(() => expect(fake.createSession).toHaveBeenCalledTimes(1));
    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalledTimes(1));

    const repo = observation();
    repo.changes.files = [
      { code: " M", label: "modified", path: "src/App.tsx", staged: false, unstaged: true },
    ];
    const run = {
      run_id: "RUN-GIT",
      session_id: "SES-1",
      state: "VERIFYING",
      result_state: "IMPLEMENTED",
      evidence_refs: ["EVD-GIT"],
      artifact_refs: [],
      observations: [{ kind: "git_status", ok: true, observation: repo }],
    };
    const evidence = {
      evidence_id: "EVD-GIT",
      run_ref: "RUN-GIT",
      state: "IMPLEMENTED",
      detail: { observations: [{ kind: "git_status", ok: true, observation: repo }] },
      provenance: { project_ref: project.id, session_id: "SES-1" },
    };
    fake.executeReadOnly.mockImplementationOnce(async () => {
      fake.setView(
        makeView(makeSession({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" }), {
          runs: [run],
          evidence: [evidence],
        }),
      );
      return run;
    });

    fireEvent.click(screen.getByTestId("mission-execute"));
    await waitFor(() => expect(fake.executeReadOnly).toHaveBeenCalledTimes(1));
    const [, , operations] = fake.executeReadOnly.mock.calls[0];
    expect(operations).toEqual([{ kind: "git_status", target: "" }]);
    await waitFor(() =>
      expect(screen.getByTestId("mission-repository").textContent).toContain("main"),
    );
    expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe(
      "AWAITING_REVIEW",
    );
    expect(screen.getByTestId("results-operations").textContent).toContain("git_status");
    expect(screen.getByTestId("results-operations").textContent).toContain("Branch main");
    expect(screen.getByTestId("results-inspected").textContent).toContain("src/App.tsx");

    first.unmount();
    await renderPanel(fake);
    await waitFor(() => expect(screen.getByTestId("mission-resume")).toBeTruthy());
    fireEvent.click(screen.getByTestId("mission-resume"));
    await waitFor(() =>
      expect(screen.getByTestId("mission-repository").textContent).toContain("main"),
    );
    expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe(
      "AWAITING_REVIEW",
    );
  });

  it("does not offer GIT_STATUS when the canonical route is unavailable", async () => {
    const fake = makeFake(makeView(makeSession()));
    fake.observeRepository.mockRejectedValueOnce(new Error("repository route unavailable"));
    await renderPanel(fake);
    await waitFor(() =>
      expect((screen.getByTestId("operation-git_status") as HTMLInputElement).disabled).toBe(true),
    );
    expect(screen.getByTestId("mission-operations").textContent).toContain(
      "canonical GIT_STATUS route is unavailable",
    );
    expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByTestId("mission-objective"), {
      target: { value: "Observe the repository status only" },
    });
    await waitFor(() =>
      expect(screen.getByTestId("mission-create-hint").textContent).toContain(
        "GIT_STATUS is unavailable",
      ),
    );
  });
});

describe("actual server records are rendered", () => {
  it("renders the session response, events, evidence and artifacts", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);

    const ready = makeSession({
      state: "READY_FOR_REVIEW",
      authorization_ref: "AUTH-1",
    });
    fake.setView(
      makeView(ready, {
        runs: [
          {
            run_id: "RUN-1",
            session_id: "SES-1",
            state: "VERIFYING",
            result_state: "IMPLEMENTED",
            evidence_refs: ["EVD-1"],
            artifact_refs: ["ART-1"],
          },
        ],
        events: [
          {
            event_id: "EVT-1",
            session_id: "SES-1",
            run_id: "RUN-1",
            event_type: "EVIDENCE_RECORDED",
            sequence: 7,
            timestamp_utc: "2026-01-01T00:00:00Z",
          },
        ],
        evidence: [
          {
            evidence_id: "EVD-1",
            run_ref: "RUN-1",
            state: "IMPLEMENTED",
            summary: "server-returned evidence summary",
            timestamp_utc: "2026-01-01T00:00:00Z",
            provenance: { session_id: "SES-1" },
            detail: { observations: [] },
          },
        ],
        artifacts: [
          {
            artifact_id: "ART-1",
            session_id: "SES-1",
            run_id: "RUN-1",
            kind: "diff",
            title: "server-returned artifact",
            content: { note: "proposal" },
          },
        ],
      }),
    );
    fireEvent.click(screen.getByTestId("mission-refresh"));
    await waitFor(() =>
      expect(screen.getByTestId("mission-events").textContent).toContain("EVIDENCE_RECORDED"),
    );
    expect(screen.getByTestId("mission-evidence-list").textContent).toContain("EVD-1");
    expect(screen.getByTestId("mission-evidence-list").textContent).toContain(
      "server-returned evidence summary",
    );
    expect(screen.getByTestId("mission-artifact-list").textContent).toContain("ART-1");
    expect(screen.getByTestId("mission-artifact-list").textContent).toContain(
      "server-returned artifact",
    );
    expect(screen.getByTestId("mission-run").textContent).toContain("RUN-1");
  });

  it("renders READY_FOR_REVIEW as a proposal, never acceptance or completion", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    fake.setView(
      makeView(makeSession({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" }), {
        runs: [{ run_id: "RUN-1", state: "VERIFYING", result_state: "IMPLEMENTED" }],
        human_decision_required: true,
        reached_review_boundary: true,
      }),
    );
    fireEvent.click(screen.getByTestId("mission-refresh"));
    await waitFor(() => expect(screen.getByTestId("mission-terminal")).toBeTruthy());
    const terminal = screen.getByTestId("mission-terminal").textContent ?? "";
    expect(terminal).toContain("awaiting human review");
    expect(terminal).toContain("not an acceptance");
    expect(terminal).toContain("not a completion");
    expect(terminal).toContain("human_decision_required = true");
    expect(screen.getByTestId("mission-run").textContent).toContain("VERIFYING");
    expect(screen.getByTestId("mission-run").textContent).toContain("Server-recorded run state");
    expect(screen.getByTestId("mission-run-state-explanation").textContent).toContain("READY_FOR_REVIEW");
    expect(screen.getByTestId("mission-run-state-explanation").textContent).toContain("not human acceptance");
    expect(screen.getByTestId("mission-terminal").textContent).not.toContain("Run succeeded");
    expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe(
      "AWAITING_REVIEW",
    );
  });
});

describe("results phases are derived from server state", () => {
  it("shows awaiting authorization after creation and not started after authorization", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe(
      "AWAITING_AUTHORIZATION",
    );
    expect(screen.getByTestId("results-awaiting-authorization").textContent).toContain(
      "refused by the server",
    );

    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalled());
    await waitFor(() =>
      expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe("NOT_STARTED"),
    );
    expect(screen.getByTestId("mission-results-detail").textContent).toContain("authorized");
  });

  it("reports completion only when the server records COMPLETED", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    fake.setView(
      makeView(makeSession({ state: "COMPLETED", authorization_ref: "AUTH-1" }), {
        runs: [{ run_id: "RUN-1", state: "VERIFYING", result_state: "IMPLEMENTED" }],
      }),
    );
    fireEvent.click(screen.getByTestId("mission-refresh"));
    await waitFor(() =>
      expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe("COMPLETED"),
    );
    expect(screen.getByTestId("mission-terminal").textContent).toContain(
      "human-recorded acceptance",
    );
  });

  it("keeps empty, unavailable, failed and live evidence states distinct", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    expect(screen.getByTestId("mission-evidence-state").textContent).toContain("no evidence");

    fake.getSessionView.mockRejectedValueOnce(
      new ApiError("evidence unavailable", {
        status: 503,
        kind: "SERVER_ERROR",
        path: "/api/lab/engineering/sessions/SES-1",
      }),
    );
    fireEvent.click(screen.getByTestId("mission-refresh"));
    await waitFor(() =>
      expect(screen.getByTestId("mission-evidence-state").textContent).toContain("unavailable"),
    );

    fake.getSessionView.mockRejectedValueOnce(
      new ApiError("evidence read failed", {
        status: 400,
        kind: "BAD_REQUEST",
        path: "/api/lab/engineering/sessions/SES-1",
      }),
    );
    fireEvent.click(screen.getByTestId("mission-refresh"));
    await waitFor(() =>
      expect(screen.getByTestId("mission-evidence-state").textContent).toContain("failed"),
    );

    fake.setView(
      makeView(makeSession(), {
        evidence: [
          {
            evidence_id: "EVD-LIVE",
            run_ref: "RUN-1",
            state: "IMPLEMENTED",
            summary: "live evidence",
            timestamp_utc: "2026-01-01T00:00:00Z",
          },
        ],
      }),
    );
    fireEvent.click(screen.getByTestId("mission-refresh"));
    await waitFor(() =>
      expect(screen.getByTestId("mission-evidence-state").textContent).toContain("available"),
    );
    expect(screen.getByTestId("mission-evidence-list").textContent).toContain("EVD-LIVE");
  });
});

describe("reload/resume restores the server-confirmed mission", () => {
  it("re-reads the session, events and evidence and does not reconstruct authorization", async () => {
    const ready = makeSession({
      state: "READY_FOR_REVIEW",
      authorization_ref: "AUTH-1",
      objective: "resumed objective",
    });
    const view = makeView(ready, {
      runs: [{ run_id: "RUN-9", state: "VERIFYING", result_state: "IMPLEMENTED" }],
      events: [
        {
          event_id: "EVT-9",
          session_id: "SES-1",
          event_type: "RUN_FINISHED",
          sequence: 9,
          timestamp_utc: "2026-01-01T00:00:00Z",
        },
      ],
      evidence: [
        {
          evidence_id: "EVD-9",
          run_ref: "RUN-9",
          state: "IMPLEMENTED",
          summary: "resumed evidence",
          timestamp_utc: "2026-01-01T00:00:00Z",
        },
      ],
    });
    window.localStorage.setItem(
      "arkadia_engineering_lab_mission_session:uid-1",
      JSON.stringify({ session_id: "SES-1", objective: "local hint", targets: ["README.md"] }),
    );
    const fake = makeFake(view);
    await renderPanel(fake);
    await waitFor(() => expect(screen.getByTestId("mission-resume-offer")).toBeTruthy());
    fireEvent.click(screen.getByTestId("mission-resume"));
    await waitFor(() => expect(screen.getByTestId("mission-session")).toBeTruthy());
    expect(screen.getByTestId("mission-session").textContent).toContain("SES-1");
    expect(screen.getByTestId("mission-events").textContent).toContain("RUN_FINISHED");
    expect(screen.getByTestId("mission-evidence-list").textContent).toContain("resumed evidence");
    expect(screen.getByTestId("mission-terminal").textContent).toContain("awaiting human review");
    expect(fake.authorizeSession).not.toHaveBeenCalled();
    expect(screen.queryByTestId("mission-refusal")).toBeNull();
  });
});

describe("missing provider or backend conditions stay visible", () => {
  it("reports no dispatchable provider without fabricating worker output", async () => {
    const fake = makeFake(makeView(makeSession()));
    fake.getGatewayView.mockResolvedValueOnce({
      catalog: [
        {
          provider: "ollama",
          model: "local",
          config_class: "LOCAL",
          configured: false,
          status: "UNCONFIGURED",
          dispatchable: false,
          adapter_bound: false,
        },
      ],
    });
    await renderPanel(fake);
    await waitFor(() =>
      expect(screen.getByTestId("mission-providers").textContent).toContain(
        "No dispatchable model provider",
      ),
    );
    expect(screen.getByTestId("mission-providers").textContent).toContain(
      "no worker output is fabricated",
    );
    const diagnostics = screen.getByTestId("mission-technical-diagnostics") as HTMLDetailsElement;
    expect(diagnostics.open).toBe(false);
    expect(diagnostics.contains(screen.getByTestId("mission-providers"))).toBe(true);
    expect(screen.getByTestId("mission-runtime-summary")).toBeTruthy();
  });

  it("renders a backend 503 instead of a fabricated mission", async () => {
    const fake = makeFake(makeView(makeSession()));
    fake.createSession.mockRejectedValueOnce(
      new ApiError("isolated project runtime unavailable", {
        status: 503,
        kind: "SERVER_ERROR",
        path: "/api/lab/engineering/sessions",
      }),
    );
    await renderPanel(fake);
    fireEvent.change(screen.getByTestId("mission-objective"), {
      target: { value: "Inspect the README" },
    });
    fireEvent.change(screen.getByTestId("mission-targets"), {
      target: { value: "README.md" },
    });
    fireEvent.click(screen.getByTestId("operation-read"));
    await waitFor(() =>
      expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(screen.getByTestId("mission-create"));
    await waitFor(() => expect(screen.getByTestId("mission-error")).toBeTruthy());
    expect(screen.getByTestId("mission-error").textContent).toContain("503");
    expect(screen.getByTestId("mission-error").textContent).toContain(
      "isolated project runtime unavailable",
    );
    expect(screen.queryByTestId("mission-session")).toBeNull();
  });
});

describe("isolated runtime readiness is visible", () => {
  it("renders the canonical worker state and an unavailable reason", async () => {
    const fake = makeFake(makeView(makeSession()));
    fake.getIntegrationHealth.mockResolvedValueOnce(
      integrationHealth(
        {
          worker_reachable: false,
          runtime_available: false,
          smoke_test_passed: false,
          reason: "worker health request failed: URLError",
        },
        "UNAVAILABLE",
      ),
    );
    await renderPanel(fake);
    await waitFor(() =>
      expect(screen.getByTestId("runtime-health-reason").textContent).toContain(
        "worker health request failed",
      ),
    );
    expect(screen.getByTestId("mission-runtime-health").textContent).toContain("not reachable");
    expect(screen.getByTestId("mission-runtime-health").textContent).toContain("unavailable");
    const summary = screen.getByTestId("mission-runtime-summary").textContent;
    expect(summary).toContain("GIT_STATUS only");
    expect(summary).toContain("READ/LIST");
    expect(summary).toContain("READ and LIST execution is gated on the isolated runtime");
    expect(summary).toContain("GIT_STATUS is available on the canonical repository route");
  });
});

describe("blocked worker execution is not reported as success", () => {
  it("renders the blocked run, its failure kind, and a resumable error", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalled());
    fake.executeReadOnly.mockResolvedValueOnce({
      run_id: "RUN-BLOCKED",
      session_id: "SES-1",
      state: "BLOCKED",
      result_state: "BLOCKED",
      failure_kind: "worker_unavailable",
      summary: "sandbox unavailable: isolated runtime worker is unreachable",
      observations: [],
      evidence_refs: ["EVD-BLOCKED"],
      artifact_refs: [],
    });
    fireEvent.click(screen.getByTestId("mission-execute"));
    await waitFor(() => expect(screen.getByTestId("mission-error")).toBeTruthy());
    expect(screen.getByTestId("mission-error").textContent).toContain("Isolated runtime unavailable");
    expect(screen.getByTestId("mission-error").textContent).toContain("resumable");
    expect(screen.getByTestId("mission-run-failure").textContent).toBe("worker_unavailable");
    expect(screen.queryByText(/Bounded run complete/)).toBeNull();
    expect(screen.getByTestId("mission-results").getAttribute("data-phase")).toBe("BLOCKED");
    expect(screen.getByTestId("results-blocked").textContent).toContain("Nothing is presented as successful");
  });

  it("still reads GIT_STATUS on the canonical API when READ/LIST execution fails", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalled());
    fake.executeReadOnly.mockRejectedValueOnce(
      new ApiError("isolated runtime worker is unreachable", {
        status: 503,
        kind: "SERVER_ERROR",
        path: "/api/lab/engineering/sessions/SES-1/execute",
      }),
    );
    fireEvent.click(screen.getByTestId("mission-execute"));
    await waitFor(() => expect(fake.observeRepository).toHaveBeenCalledWith("SES-1"));
    expect(screen.getByTestId("mission-error").textContent).toContain("unreachable");
    expect(screen.getByTestId("mission-repository").textContent).toContain("main");
  });
});

describe("next action follows the active blocker", () => {
  it("asks for an objective, then targets, before creation", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    expect(screen.getByTestId("mission-next-decision").textContent).toContain("mission objective");
    expect(screen.getByTestId("mission-next-blocker").textContent).toContain("mission objective");

    fireEvent.change(screen.getByTestId("mission-objective"), {
      target: { value: "Inspect the README" },
    });
    fireEvent.click(screen.getByTestId("operation-read"));
    await waitFor(() =>
      expect(screen.getByTestId("mission-next-decision").textContent).toContain("target"),
    );
    expect(screen.getByTestId("mission-next-blocker").textContent).toContain("target");
  });
});


describe("human evidence review", () => {
  it("requires confirmation and persists the decision without changing the session boundary", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await createMission(fake);
    const ready = makeSession({ state: "READY_FOR_REVIEW", authorization_ref: "AUTH-1" });
    fake.setView(makeView(ready, {
      runs: [{ run_id: "RUN-1", state: "VERIFYING", result_state: "IMPLEMENTED" }],
      evidence: [{
        evidence_id: "EVD-1",
        run_ref: "RUN-1",
        state: "IMPLEMENTED",
        summary: "read-only repository observation",
      }],
    }));
    fireEvent.click(screen.getByTestId("mission-refresh"));
    await waitFor(() => expect(screen.getByTestId("evidence-review-EVD-1").textContent).toContain("PENDING"));
    fireEvent.click(screen.getByText("Approve evidence"));
    expect(screen.getByText(/Confirm approved for EVD-1/)).toBeTruthy();
    expect(fake.reviewEvidence).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Confirm approved"));
    await waitFor(() => expect(fake.reviewEvidence).toHaveBeenCalledWith("SES-1", "EVD-1", "APPROVED"));
    await waitFor(() => expect(screen.getByTestId("evidence-review-EVD-1").textContent).toContain("APPROVED"));
    expect(screen.getByTestId("mission-terminal").textContent).toContain("awaiting human review");
    expect(screen.getByTestId("mission-run").textContent).toContain("VERIFYING");
  });
});
