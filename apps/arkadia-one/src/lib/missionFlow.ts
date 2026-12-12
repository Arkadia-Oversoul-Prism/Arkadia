/**
 * Pure mission-flow rules.
 *
 * These functions hold the boundaries the surface must not smooth over:
 * binding is required, authorization is separate, execution is read-only, and
 * only a server-recorded `COMPLETED` state is human acceptance. Keeping them
 * pure makes each rule executable in a test without a browser or a network.
 */
import type { LabSession, ProjectRef, WorkspaceRef } from "../canonical";
import { READ_ONLY_OPERATIONS, type BoundedReadOperation, type ReadOnlyOperation } from "./missionApi";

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
 * Build the bounded operations sent to the execute route.
 *
 * Only `read` and `list` can appear. GIT_STATUS is not a bounded-task
 * operation: it is the separately authorized repository observation.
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

/** The grant this mission records, in the canonical operation vocabulary. */
export function authorizationOperations(
  enabled: ReadonlyArray<ReadOnlyOperation>,
): string[] {
  return READ_ONLY_OPERATIONS.filter((operation) => enabled.includes(operation));
}

export function hasAuthorization(session: LabSession | null): boolean {
  return Boolean(session?.authorization_ref);
}

export function canCreateMission(args: {
  agentId: string | null;
  objective: string;
  targets: ReadonlyArray<string>;
  enabled: ReadonlyArray<ReadOnlyOperation>;
  project: ProjectRef | null;
  workspace: WorkspaceRef | null;
  session: LabSession | null;
  busy: boolean;
}): boolean {
  return (
    Boolean(args.agentId) &&
    args.objective.trim().length > 0 &&
    operationBlockReason(args.enabled, args.targets) === null &&
    bindingBlockReason(args.project, args.workspace) === null &&
    !args.session &&
    !args.busy
  );
}

/** The pre-authorization attempt is available while the session has no grant. */
export function canAttemptBeforeAuthorization(session: LabSession | null, busy: boolean): boolean {
  return Boolean(session) && !hasAuthorization(session) && !busy;
}

/** Authorization is a separate human act, available only once per session. */
export function canAuthorize(session: LabSession | null, busy: boolean): boolean {
  return Boolean(session) && !hasAuthorization(session) && !busy;
}

export function canExecute(args: {
  session: LabSession | null;
  run: unknown;
  busy: boolean;
  enabled: ReadonlyArray<ReadOnlyOperation>;
  targets: ReadonlyArray<string>;
  runtimeReady?: boolean;
}): boolean {
  const previous = args.run as
    | { result_state?: string; failure_kind?: string }
    | null
    | undefined;
  const retryableWorkerAttempt =
    Boolean(previous) &&
    previous?.result_state === "BLOCKED" &&
    (Boolean(previous?.failure_kind?.startsWith("worker_")) || previous?.failure_kind === "snapshot_invalid");
  const needsWorker = args.enabled.some((operation) => operation !== "git_status");
  return (
    Boolean(args.session) &&
    hasAuthorization(args.session) &&
    EXECUTABLE_SESSION_STATES.has(args.session?.state ?? "") &&
    operationBlockReason(args.enabled, args.targets) === null &&
    (!needsWorker || args.runtimeReady !== false) &&
    (!args.run || retryableWorkerAttempt) &&
    !args.busy
  );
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
