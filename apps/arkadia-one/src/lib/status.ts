/**
 * The workspace status vocabulary.
 *
 * One vocabulary for every surface, so a mission, a repository read, a
 * knowledge ingestion and a project lifecycle cannot describe the same
 * condition with different words. Each value is derived from a canonical
 * record; a record that could not be read is `Unavailable`, never `Ready`.
 */

export type WorkspaceStatus =
  | "Ready"
  | "Running"
  | "Awaiting approval"
  | "Blocked"
  | "Failed"
  | "Verified"
  | "Unavailable";

export type StatusTone = "neutral" | "active" | "attention" | "danger" | "success" | "muted";

const TONE: Record<WorkspaceStatus, StatusTone> = {
  Ready: "neutral",
  Running: "active",
  "Awaiting approval": "attention",
  Blocked: "danger",
  Failed: "danger",
  Verified: "success",
  Unavailable: "muted",
};

export function statusTone(status: WorkspaceStatus): StatusTone {
  return TONE[status];
}

/**
 * Map a canonical Engineering Lab session state to the shared vocabulary.
 *
 * `COMPLETED` is a human acceptance of the run, so it is `Verified` — and only
 * in that sense: merge and deployment remain separate human decisions.
 */
export function statusFromSessionState(state: string | null | undefined): WorkspaceStatus {
  switch ((state ?? "").toUpperCase()) {
    case "PROPOSED":
    case "REVISION_REQUIRED":
    case "VERIFYING":
    case "READY_FOR_REVIEW":
      return "Awaiting approval";
    case "AUTHORIZED":
      return "Ready";
    case "QUEUED":
    case "RUNNING":
      return "Running";
    case "BLOCKED":
      return "Blocked";
    case "FAILED":
    case "ERROR":
      return "Failed";
    case "COMPLETED":
      return "Verified";
    default:
      return "Unavailable";
  }
}

/** Map a hydration/read state to the shared vocabulary. */
export function statusFromReadState(state: string | null | undefined): WorkspaceStatus {
  switch (state) {
    case "ready":
      return "Ready";
    case "loading":
    case "idle":
      return "Running";
    case "auth-required":
    case "forbidden":
      return "Blocked";
    case "rate-limited":
      return "Blocked";
    case "error":
    case "unavailable":
      return "Unavailable";
    default:
      return "Unavailable";
  }
}

/** The bounded capability of the governed execution surface. */
export const EXECUTION_CAPABILITIES = ["READ", "LIST", "GIT_STATUS"] as const;

/** Truthful sentence describing what the surface may not do. */
export const EXECUTION_BOUNDARY_NOTE =
  "Execution is read-only: READ, LIST and GIT_STATUS. No write, commit, push, merge or deployment authority exists on this surface.";
