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

  const api = {
    registerAgent,
    createSession,
    authorizeSession,
    getSessionView,
    getGatewayView,
    executeReadOnly,
    observeRepository,
    getIntegrationHealth,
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
    setView: (next) => {
      current = next;
    },
  };
}

async function renderPanel(fake: FakeApi, boundProject: ProjectRef | null = project, boundWorkspace: WorkspaceRef | null = workspace) {
  const result = render(
    <MissionPanel uid="uid-1" project={boundProject} workspace={boundWorkspace} api={fake.api} />,
  );
  await waitFor(() => expect(fake.getGatewayView).toHaveBeenCalled());
  if (boundProject?.id) {
    await waitFor(() => expect(fake.getIntegrationHealth).toHaveBeenCalledWith(boundProject.id));
  }
  return result;
}

async function deployAndCreate(fake: FakeApi) {
  fireEvent.click(screen.getByTestId("mission-deploy-agent"));
  await waitFor(() => expect(fake.registerAgent).toHaveBeenCalledTimes(1));
  fireEvent.change(screen.getByTestId("mission-targets"), { target: { value: "README.md" } });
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
  });

  it("blocks creation when the canonical workspace is missing", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake, project, null);
    expect(screen.getByTestId("binding-blocked").textContent).toContain("canonical workspace");
    expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(true);
  });

  it("creates the session with the selected project and canonical workspace", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await deployAndCreate(fake);
    expect(fake.createSession).toHaveBeenCalledWith(
      workspace.id,
      "AGT-1",
      "Read-only inspection of the selected project",
      project.id,
    );
    expect(screen.getByTestId("mission-session").textContent).toContain("PRJ-1");
    expect(screen.getByTestId("mission-session").textContent).toContain(workspace.id);
  });
});

describe("authorization is separate and demonstrable", () => {
  it("shows the real backend refusal before authorization", async () => {
    const fake = makeFake(makeView(makeSession()));
    fake.executeReadOnly.mockRejectedValueOnce(
      new ApiError(
        "session must be AUTHORIZED or QUEUED to execute (currently PROPOSED); SESSION != AUTHORIZATION",
        { status: 400, kind: "BAD_REQUEST", path: "/api/lab/engineering/sessions/SES-1/execute" },
      ),
    );
    await renderPanel(fake);
    await deployAndCreate(fake);
    fireEvent.click(screen.getByTestId("mission-attempt"));
    await waitFor(() => expect(fake.executeReadOnly).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByTestId("mission-refusal")).toBeTruthy());
    expect(screen.getByTestId("mission-refusal").textContent).toContain("400");
    expect(screen.getByTestId("mission-refusal").textContent).toContain("SESSION != AUTHORIZATION");
    expect(fake.authorizeSession).not.toHaveBeenCalled();
    expect((screen.getByTestId("mission-execute") as HTMLButtonElement).disabled).toBe(true);
  });

  it("records a distinct human authorization naming only the permitted operations", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await deployAndCreate(fake);
    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalledTimes(1));
    expect(fake.authorizeSession).toHaveBeenCalledWith("SES-1", ["read", "list", "git_status"], 60);
    await waitFor(() =>
      expect((screen.getByTestId("mission-execute") as HTMLButtonElement).disabled).toBe(false),
    );
    expect(fake.executeReadOnly).not.toHaveBeenCalled();
  });
});

describe("only permitted read-only operations execute", () => {
  it("sends READ/LIST to bounded execution and GIT_STATUS to the authorized repository read", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await deployAndCreate(fake);
    fireEvent.click(screen.getByTestId("mission-authorize"));
    await waitFor(() => expect(fake.authorizeSession).toHaveBeenCalled());
    fireEvent.click(screen.getByTestId("mission-execute"));
    await waitFor(() => expect(fake.executeReadOnly).toHaveBeenCalledTimes(1));

    const [sessionId, objective, operations, acceptance] = fake.executeReadOnly.mock.calls[0];
    expect(sessionId).toBe("SES-1");
    expect(objective).toBe("Read-only inspection of the selected project");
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

  it("has no write operation control", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    expect(screen.getByTestId("operation-read")).toBeTruthy();
    expect(screen.getByTestId("operation-list")).toBeTruthy();
    expect(screen.getByTestId("operation-git_status")).toBeTruthy();
    expect(screen.queryByTestId("operation-write")).toBeNull();
  });
});

describe("actual server records are rendered", () => {
  it("renders the session response, events, evidence and artifacts", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await deployAndCreate(fake);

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
    await waitFor(() => expect(screen.getByTestId("mission-events").textContent).toContain("EVIDENCE_RECORDED"));
    expect(screen.getByTestId("mission-evidence-list").textContent).toContain("EVD-1");
    expect(screen.getByTestId("mission-evidence-list").textContent).toContain("server-returned evidence summary");
    expect(screen.getByTestId("mission-artifact-list").textContent).toContain("ART-1");
    expect(screen.getByTestId("mission-artifact-list").textContent).toContain("server-returned artifact");
    expect(screen.getByTestId("mission-run").textContent).toContain("RUN-1");
  });

  it("renders READY_FOR_REVIEW as a proposal, never acceptance or completion", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await deployAndCreate(fake);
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
    expect(screen.getByTestId("mission-terminal").textContent).not.toContain("Run succeeded");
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
      expect(screen.getByTestId("mission-providers").textContent).toContain("No dispatchable model provider"),
    );
    expect(screen.getByTestId("mission-providers").textContent).toContain("no worker output is fabricated");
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
    fireEvent.click(screen.getByTestId("mission-deploy-agent"));
    await waitFor(() => expect(fake.registerAgent).toHaveBeenCalled());
    fireEvent.change(screen.getByTestId("mission-targets"), { target: { value: "README.md" } });
    await waitFor(() =>
      expect((screen.getByTestId("mission-create") as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(screen.getByTestId("mission-create"));
    await waitFor(() => expect(screen.getByTestId("mission-error")).toBeTruthy());
    expect(screen.getByTestId("mission-error").textContent).toContain("503");
    expect(screen.getByTestId("mission-error").textContent).toContain("isolated project runtime unavailable");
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
  });
});

describe("blocked worker execution is not reported as success", () => {
  it("renders the blocked run, its failure kind, and a resumable error", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await deployAndCreate(fake);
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
  });

  it("still reads GIT_STATUS on the canonical API when READ/LIST execution fails", async () => {
    const fake = makeFake(makeView(makeSession()));
    await renderPanel(fake);
    await deployAndCreate(fake);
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
