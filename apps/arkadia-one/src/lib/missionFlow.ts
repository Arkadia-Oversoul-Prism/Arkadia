/**
 * Pure mission-flow rules.
 *
 * These functions hold the boundaries the surface must not smooth over:
 * binding is required, authorization is separate, execution is read-only, and
 * only a server-recorded `COMPLETED` state is human acceptance. Keeping them
 * pure makes each rule executable in a test without a browser or a network.
 */
import type { LabRunResult, LabSession, ProjectRef, WorkspaceRef } from "../canonical";
import {
  READ_ONLY_OPERATIONS,
  type BoundedOperation,
  type BoundedReadOperation,
  type ReadOnlyOperation,
} from "./missionApi";

export const OPERATION_LABELS: Record<ReadOnlyOperation, string> = {
  read: "READ",
  list: "LIST",
  git_status: "GIT_STATUS",
};

export const REVIEW_SESSION_STATES = new Set(["VERIFYING", "READY_FOR_REVIEW", "REVISION_REQUIRED"]);
export const EXECUTABLE_SESSION_STATES = new Set(["AUTHORIZED", "QUEUED"]);

/** Why mission creation is blocked, or null when the binding is real. */
export function bindingBlockReason(
  project: ProjectRef | null,
  workspace: WorkspaceRef | null,
): string | null {
  if (!project) {
    return "Select an existing project before creating a mission. Arkadia One does not create an unbound mission.";
  }
  if (!workspace) {
    return "The canonical workspace could not be read. Mission creation is blocked rather than claiming a binding the server would refuse.";
  }
  return null;
}

/** Why the chosen operation set is not executable, or null. */
export function operationBlockReason(
  enabled: ReadonlyArray<ReadOnlyOperation>,
  targets: ReadonlyArray<string>,
): string | null {
  if (enabled.length === 0) {
    return "Select at least one permitted read-only operation: READ, LIST or GIT_STATUS.";
  }
  const needsTargets = enabled.some((operation) => operation !== "git_status");
  if (needsTargets && targets.length === 0) {
    return "READ and LIST require at least one target path. GIT_STATUS alone needs no target.";
  }
  return null;
}

export interface OperationAvailability {
  available: boolean;
  reason: string | null;
}

/**
 * Per-operation availability from live backend reads.
 *
 * READ/LIST depend on the isolated runtime; GIT_STATUS depends only on the
 * canonical repository route. `undefined` means the probe has not settled, so
 * the operation is not yet offered rather than assumed available.
 */
export function operationAvailability(args: {
  runtimeReady?: boolean;
  gitStatusReady?: boolean;
  bindingReady?: boolean;
}): Record<ReadOnlyOperation, OperationAvailability> {
  if (args.bindingReady === false) {
    const reason = "Select a project and canonical workspace to check availability.";
    return {
      read: { available: false, reason },
      list: { available: false, reason },
      git_status: { available: false, reason },
    };
  }
  const runtimeReason =
    args.runtimeReady === true
      ? null
      : args.runtimeReady === false
        ? "The isolated runtime is unavailable; READ and LIST cannot execute."
        : "Checking isolated-runtime readiness…";
  const gitReason =
    args.gitStatusReady === true
      ? null
      : args.gitStatusReady === false
        ? "The canonical GIT_STATUS route is unavailable."
        : "Checking GIT_STATUS availability…";
  return {
    read: { available: args.runtimeReady === true, reason: runtimeReason },
    list: { available: args.runtimeReady === true, reason: runtimeReason },
    git_status: { available: args.gitStatusReady === true, reason: gitReason },
  };
}

export function unavailableOperationReason(
  enabled: ReadonlyArray<ReadOnlyOperation>,
  availability: Partial<Record<ReadOnlyOperation, OperationAvailability>> | undefined,
): string | null {
  if (!availability) return null;
  const unavailable = enabled.find((operation) => availability[operation]?.available === false);
  if (!unavailable) return null;
  const reason = availability[unavailable]?.reason;
  return `${OPERATION_LABELS[unavailable]} is unavailable.${reason ? ` ${reason}` : ""}`;
}

export function parseTargets(raw: string): string[] {
  const seen = new Set<string>();
  return raw
    .split(/[,\n]/)
    .map((target) => target.trim())
    .filter((target) => {
      if (!target || seen.has(target)) return false;
      seen.add(target);
      return true;
    });
}

/**
 * Build the READ/LIST operations sent to the execute route.
 *
 * GIT_STATUS is built separately by `buildGitStatusOperation` so it can run as
 * a GIT_STATUS-only task on the canonical host git boundary.
 */
export function buildReadOperations(
  targets: ReadonlyArray<string>,
  enabled: ReadonlyArray<ReadOnlyOperation>,
): BoundedReadOperation[] {
  const kinds: Array<"read" | "list"> = [];
  if (enabled.includes("read")) kinds.push("read");
  if (enabled.includes("list")) kinds.push("list");
  return kinds.flatMap((kind) => targets.map((target) => ({ kind, target })));
}

/**
 * The GIT_STATUS operation sent to the execute route.
 *
 * It is kept separate from READ/LIST so a GIT_STATUS-only mission can run on
 * the canonical host git boundary without the isolated worker. It needs no
 * target; the backend observes the canonical workspace bound to the session.
 */
export function buildGitStatusOperation(): BoundedOperation {
  return { kind: "git_status", target: "" };
}

/** The grant this mission records, in the canonical operation vocabulary. */
export function authorizationOperations(
  enabled: ReadonlyArray<ReadOnlyOperation>,
): ReadOnlyOperation[] {
  return READ_ONLY_OPERATIONS.filter((operation) => enabled.includes(operation));
}

export function hasAuthorization(session: LabSession | null): boolean {
  return Boolean(session?.authorization_ref);
}

/**
 * Why mission creation is blocked, or null.
 *
 * Agent registration is an internal prerequisite, not a user-facing step, so
 * the caller may set `autoRegisterAgent` instead of pre-registering one.
 */
export function createMissionBlockReason(args: {
  objective: string;
  targets: ReadonlyArray<string>;
  enabled: ReadonlyArray<ReadOnlyOperation>;
  project: ProjectRef | null;
  workspace: WorkspaceRef | null;
  session: LabSession | null;
  busy: boolean;
  operationAvailability?: Partial<Record<ReadOnlyOperation, OperationAvailability>>;
}): string | null {
  if (args.busy) return "An operation is already in progress.";
  if (args.session) return "A mission already exists. Reset before creating another one.";
  return (
    bindingBlockReason(args.project, args.workspace) ??
    (args.objective.trim().length === 0
      ? "Enter a mission objective before creating the mission."
      : null) ??
    operationBlockReason(args.enabled, args.targets) ??
    unavailableOperationReason(args.enabled, args.operationAvailability)
  );
}

export function canCreateMission(args: {
  agentId: string | null;
  autoRegisterAgent?: boolean;
  objective: string;
  targets: ReadonlyArray<string>;
  enabled: ReadonlyArray<ReadOnlyOperation>;
  project: ProjectRef | null;
  workspace: WorkspaceRef | null;
  session: LabSession | null;
  busy: boolean;
  operationAvailability?: Partial<Record<ReadOnlyOperation, OperationAvailability>>;
}): boolean {
  return (
    (Boolean(args.agentId) || args.autoRegisterAgent === true) &&
    createMissionBlockReason(args) === null
  );
}

/**
 * The pre-authorization attempt is a regression seam, not a workflow step.
 *
 * The ordinary surface does not offer it: a user must never have to provoke a
 * backend refusal to discover that a session is not an authorization.
 */
export function canAttemptBeforeAuthorization(session: LabSession | null, busy: boolean): boolean {
  return Boolean(session) && !hasAuthorization(session) && !busy;
}

/** Authorization is a separate human act, available only once per session. */
export function canAuthorize(session: LabSession | null, busy: boolean): boolean {
  return authorizeBlockReason(session, busy) === null;
}

export function authorizeBlockReason(session: LabSession | null, busy: boolean): string | null {
  if (busy) return "An operation is already in progress.";
  if (!session) return "Create the mission before recording an authorization.";
  if (hasAuthorization(session)) {
    return "A human authorization is already recorded for this mission.";
  }
  return null;
}

function previousRun(run: unknown): { result_state?: string; failure_kind?: string } | null {
  if (!run || typeof run !== "object") return null;
  return run as { result_state?: string; failure_kind?: string };
}

/** A blocked worker preflight is the only run that may be retried. */
export function isRetryableWorkerAttempt(run: unknown): boolean {
  const previous = previousRun(run);
  if (!previous) return false;
  return (
    previous.result_state === "BLOCKED" &&
    (Boolean(previous.failure_kind?.startsWith("worker_")) ||
      previous.failure_kind === "snapshot_invalid")
  );
}

export function executeBlockReason(args: {
  session: LabSession | null;
  run: unknown;
  busy: boolean;
  enabled: ReadonlyArray<ReadOnlyOperation>;
  targets: ReadonlyArray<string>;
  runtimeReady?: boolean;
  operationAvailability?: Partial<Record<ReadOnlyOperation, OperationAvailability>>;
}): string | null {
  if (args.busy) return "An operation is already in progress.";
  if (!args.session) return "Create the mission first.";
  if (!hasAuthorization(args.session)) {
    return "Record a separate human authorization before executing. A session is not an authorization.";
  }
  if (!EXECUTABLE_SESSION_STATES.has(args.session.state)) {
    return `The server reports ${args.session.state}; execution requires AUTHORIZED or QUEUED.`;
  }
  const operation = operationBlockReason(args.enabled, args.targets);
  if (operation) return operation;
  const unavailable = unavailableOperationReason(args.enabled, args.operationAvailability);
  if (unavailable) return unavailable;
  const needsWorker = args.enabled.some((operation) => operation !== "git_status");
  if (needsWorker && args.runtimeReady === false) {
    return "The isolated runtime is not available; READ and LIST execution is gated.";
  }
  if (args.run && !isRetryableWorkerAttempt(args.run)) {
    return "A run is already recorded for this mission. Review it or reset.";
  }
  return null;
}

export function canExecute(args: {
  session: LabSession | null;
  run: unknown;
  busy: boolean;
  enabled: ReadonlyArray<ReadOnlyOperation>;
  targets: ReadonlyArray<string>;
  runtimeReady?: boolean;
  operationAvailability?: Partial<Record<ReadOnlyOperation, OperationAvailability>>;
}): boolean {
  return executeBlockReason(args) === null;
}

/** True only for the server's human terminal state. */
export function isHumanAccepted(state: string | undefined): boolean {
  return state === "COMPLETED";
}

export function isReviewBoundary(state: string | undefined): boolean {
  return REVIEW_SESSION_STATES.has(state ?? "");
}

export interface TerminalReading {
  /** The state the server recorded, verbatim. */
  state: string;
  /** A surface label that never upgrades review into acceptance. */
  label: string;
  /** True only when the server recorded human acceptance. */
  accepted: boolean;
}

export function readTerminal(state: string | undefined): TerminalReading {
  const recorded = state ?? "UNKNOWN";
  if (isHumanAccepted(recorded)) {
    return {
      state: recorded,
      label: "COMPLETED — a human-recorded acceptance exists on the server.",
      accepted: true,
    };
  }
  if (isReviewBoundary(recorded)) {
    return {
      state: recorded,
      label: `${recorded} — awaiting human review. This is a proposal, not an acceptance and not a completion.`,
      accepted: false,
    };
  }
  if (recorded === "BLOCKED") {
    return {
      state: recorded,
      label: "BLOCKED — the substrate refused or could not complete the run. Review the recorded reason.",
      accepted: false,
    };
  }
  return {
    state: recorded,
    label: `${recorded} — recorded by the substrate. This surface does not upgrade it to acceptance.`,
    accepted: false,
  };
}

/** Plain-language explanation of each permitted operation. */
export const OPERATION_EXPLANATIONS: Record<ReadOnlyOperation, string> = {
  read: "Reads the contents of each target path. Requires at least one target path.",
  list: "Lists each target directory. Requires at least one target path.",
  git_status: "Observes the canonical workspace repository. Needs no target path.",
};

export type MissionEvidenceState =
  | "IDLE"
  | "LOADING"
  | "LIVE"
  | "EMPTY"
  | "UNAVAILABLE"
  | "FAILED";

export type MissionPhase =
  | "NOT_STARTED"
  | "AWAITING_AUTHORIZATION"
  | "RUNNING"
  | "BLOCKED"
  | "AWAITING_REVIEW"
  | "COMPLETED";

export interface MissionPhaseView {
  human_decision_required?: boolean;
  reached_review_boundary?: boolean;
}

export interface MissionResultsPhase {
  phase: MissionPhase;
  label: string;
  detail: string;
}

const BLOCKED_SESSION_STATES = new Set(["BLOCKED", "FAILED", "ABORTED", "EXPIRED"]);

/**
 * Read the results phase from server-recorded state only.
 *
 * `COMPLETED` is the only acceptance; a finished run is a proposal awaiting
 * human review. `NOT_STARTED` also covers an authorized mission whose
 * execution has not begun, because no result exists yet.
 */
export function readMissionPhase(
  session: LabSession | null,
  run: LabRunResult | null,
  view: MissionPhaseView | null = null,
): MissionResultsPhase {
  if (!session) {
    return {
      phase: "NOT_STARTED",
      label: "Not started",
      detail:
        "No mission has been created. Select a project, define the scope, then create the mission.",
    };
  }

  if (session.state === "COMPLETED") {
    return {
      phase: "COMPLETED",
      label: "Completed — human acceptance recorded",
      detail:
        "The server recorded human acceptance. Merge and deployment remain separate human decisions.",
    };
  }

  if (
    BLOCKED_SESSION_STATES.has(session.state) ||
    run?.state === "BLOCKED" ||
    run?.result_state === "BLOCKED"
  ) {
    return {
      phase: "BLOCKED",
      label: "Blocked",
      detail: `The server recorded ${session.state}${
        run?.failure_kind ? ` (${run.failure_kind})` : ""
      }. No successful execution, evidence or acceptance is claimed.`,
    };
  }

  if (
    session.state === "RUNNING" ||
    session.state === "QUEUED" ||
    run?.state === "RUNNING"
  ) {
    return {
      phase: "RUNNING",
      label: "Running",
      detail: "The server records a bounded run in progress. No result is claimed yet.",
    };
  }

  if (isReviewBoundary(session.state) || view?.reached_review_boundary) {
    return {
      phase: "AWAITING_REVIEW",
      label: "Awaiting human review",
      detail:
        "A run finished and awaits human review. This is a proposal, not an acceptance or a completion.",
    };
  }

  if (!hasAuthorization(session)) {
    return {
      phase: "AWAITING_AUTHORIZATION",
      label: "Awaiting authorization",
      detail:
        "The mission exists, but no human authorization is attached. The server refuses execution until a human records one.",
    };
  }

  if (run) {
    return {
      phase: "AWAITING_REVIEW",
      label: "Awaiting human review",
      detail:
        "A run was recorded. It is a proposal awaiting human review, not an acceptance or a completion.",
    };
  }

  return {
    phase: "NOT_STARTED",
    label: "Not started",
    detail:
      "The mission is authorized, but execution has not started. Execute the permitted read-only operations.",
  };
}

export type MissionStepStatus = "complete" | "current" | "pending" | "blocked";

export interface MissionStep {
  id: number;
  title: string;
  status: MissionStepStatus;
  detail: string;
}

export interface MissionProgressInput {
  project: ProjectRef | null;
  workspace: WorkspaceRef | null;
  objective: string;
  targets: ReadonlyArray<string>;
  enabled: ReadonlyArray<ReadOnlyOperation>;
  session: LabSession | null;
  run: LabRunResult | null;
  evidenceState: MissionEvidenceState;
  busy: boolean;
  runtimeReady?: boolean;
  operationAvailability?: Partial<Record<ReadOnlyOperation, OperationAvailability>>;
  hasObservation?: boolean;
  view?: MissionPhaseView | null;
}

export interface MissionProgress {
  currentStep: number;
  steps: MissionStep[];
  phase: MissionResultsPhase;
  nextAction: string;
  blocker: string | null;
}

function operationSummary(enabled: ReadonlyArray<ReadOnlyOperation>): string {
  if (enabled.length === 0) return "no operations selected";
  return enabled.map((operation) => OPERATION_LABELS[operation]).join(", ");
}

/**
 * Derive the guided progression, the next action and the active blocker from
 * the same state the buttons use. The next action is built from the blocker
 * first, so it can never recommend a step the blocker forbids.
 */
export function deriveMissionProgress(args: MissionProgressInput): MissionProgress {
  const binding = bindingBlockReason(args.project, args.workspace);
  const objectiveReady = args.objective.trim().length > 0;
  const operation =
    operationBlockReason(args.enabled, args.targets) ??
    unavailableOperationReason(args.enabled, args.operationAvailability);
  const authorized = hasAuthorization(args.session);
  const recordedPhase = readMissionPhase(args.session, args.run, args.view ?? null);
  const phase =
    args.hasObservation && authorized && recordedPhase.phase === "NOT_STARTED"
      ? {
          ...recordedPhase,
          detail:
            "A GIT_STATUS observation was recorded. No bounded run and no human acceptance exist.",
        }
      : recordedPhase;
  const needsWorker = args.enabled.some((operation) => operation !== "git_status");
  const runtimeBlocked =
    Boolean(args.session) && authorized && !args.run && needsWorker && args.runtimeReady === false;
  const hasResults =
    Boolean(args.run) ||
    Boolean(args.hasObservation) ||
    phase.phase === "AWAITING_REVIEW" ||
    phase.phase === "COMPLETED" ||
    phase.phase === "BLOCKED";
  const evidenceSettled = args.evidenceState !== "IDLE" && args.evidenceState !== "LOADING";

  const steps: MissionStep[] = [
    {
      id: 1,
      title: "Select project",
      status: binding === null ? "complete" : args.project ? "blocked" : "current",
      detail:
        binding ??
        `Selected ${args.project?.name?.trim() || args.project?.id || "project"} with the canonical workspace ${
          args.workspace?.displayName || args.workspace?.id || "workspace"
        }.`,
    },
    {
      id: 2,
      title: "Define objective and targets",
      status: binding !== null ? "pending" : objectiveReady ? "complete" : "current",
      detail:
        binding !== null
          ? "Waiting for a project and canonical workspace binding."
          : objectiveReady
            ? `Objective: ${args.objective.trim()}`
            : "Enter a mission objective. Targets are added in the next step.",
    },
    {
      id: 3,
      title: "Review permitted operations",
      status:
        binding !== null || !objectiveReady
          ? "pending"
          : operation !== null || !args.session
            ? "current"
            : "complete",
      detail:
        binding !== null || !objectiveReady
          ? "Waiting for the objective."
          : operation ??
            (!args.session
              ? `Create the project-bound mission with ${operationSummary(args.enabled)}.`
              : `Permitted operations: ${operationSummary(args.enabled)}.`),
    },
    {
      id: 4,
      title: "Review and record human authorization",
      status: !args.session ? "pending" : authorized ? "complete" : "current",
      detail: !args.session
        ? "Create the mission first."
        : authorized
          ? `Human authorization ${args.session.authorization_ref} is recorded.`
          : "Record a separate human authorization naming the permitted operations. Execution is refused until then.",
    },
    {
      id: 5,
      title: "Execute permitted operations",
      status: !authorized
        ? "pending"
        : runtimeBlocked || phase.phase === "BLOCKED"
          ? "blocked"
          : args.run || args.hasObservation
            ? "complete"
            : "current",
      detail: !authorized
        ? "Record a human authorization first."
        : runtimeBlocked
          ? "The isolated runtime is not available; READ and LIST execution is gated."
          : phase.phase === "BLOCKED"
            ? `The server recorded a blocked run${
                args.run?.failure_kind ? ` (${args.run.failure_kind})` : ""
              }.`
            : args.run
              ? `Run ${args.run.run_id} recorded with state ${args.run.state}.`
              : args.hasObservation
                ? "A GIT_STATUS observation is recorded; no bounded run exists."
                : "Execute the permitted read-only operations.",
    },
    {
      id: 6,
      title: "Inspect mission results and evidence",
      status: !hasResults ? "pending" : evidenceSettled ? "complete" : "current",
      detail: !hasResults
        ? "Results appear after a server-recorded run."
        : evidenceSettled
          ? `Server-recorded evidence state: ${args.evidenceState}.`
          : "Reading server-recorded evidence…",
    },
  ];

  const active = steps.find((step) => step.status === "current" || step.status === "blocked");
  const currentStep = active?.id ?? 6;

  let blocker: string | null = null;
  let nextAction: string;

  if (binding) {
    blocker = binding;
    nextAction = binding;
  } else if (!objectiveReady) {
    blocker = "Enter a mission objective.";
    nextAction = blocker;
  } else if (operation) {
    blocker = operation;
    nextAction = operation;
  } else if (!args.session) {
    nextAction =
      "Create the project-bound mission. Arkadia One registers the read-only agent internally.";
  } else if (!authorized) {
    nextAction =
      "Review the permitted operations and record a separate human authorization. Execution is refused until then.";
  } else if (phase.phase === "RUNNING") {
    nextAction = "Execution is running on the server. Wait for the recorded result.";
  } else if (phase.phase === "BLOCKED") {
    blocker = `The server recorded a blocked run${
      args.run?.failure_kind ? ` (${args.run.failure_kind})` : ""
    }.`;
    nextAction = `${blocker} Review the recorded reason; the mission stays authorized and can be retried when the runtime is available.`;
  } else if (phase.phase === "AWAITING_REVIEW") {
    nextAction =
      "Review the server-recorded results and evidence. This is a proposal, not an acceptance.";
  } else if (phase.phase === "COMPLETED") {
    nextAction =
      "Review the human-accepted result. Merge and deployment remain separate human decisions.";
  } else if (runtimeBlocked) {
    blocker = "The isolated runtime is not available; READ and LIST execution is gated.";
    nextAction = `${blocker} GIT_STATUS-only observation does not need the isolated runtime.`;
  } else if (args.hasObservation && !args.run) {
    nextAction =
      "Inspect the recorded GIT_STATUS observation. Human review and acceptance remain separate decisions.";
  } else if (!args.run) {
    nextAction = "Execute the permitted read-only operations.";
  } else {
    nextAction = "Inspect the recorded observations, git status, evidence and artifacts.";
  }

  if (args.busy && !blocker) {
    nextAction = "An operation is in progress…";
  }

  return { currentStep, steps, phase, nextAction, blocker };
}
