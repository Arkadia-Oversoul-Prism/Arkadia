/**
 * Arkadia One's thin API layer.
 *
 * Every path is composed from the canonical endpoint registry and every
 * request goes through the canonical authenticated transport. The two
 * additions are request *shapes* the console's mission contract does not
 * expose yet:
 *
 *  * a bounded read/list task (the console helper only emits `read`), and
 *  * the GIT_STATUS repository observation with the session id attached, so
 *    the backend can enforce the session-scoped `git_status` grant.
 *
 * Neither creates a route, a store or an authority path.
 */
import {
  apiRequest,
  authorizeSession,
  createSession,
  endpoints,
  getGatewayView,
  getSessionView,
  registerAgent,
} from "../canonical";
import type { LabEvidenceRecord, LabRunResult } from "../canonical";

export const READ_ONLY_OPERATIONS = ["read", "list", "git_status"] as const;
export type ReadOnlyOperation = (typeof READ_ONLY_OPERATIONS)[number];

export interface BoundedOperation {
  kind: ReadOnlyOperation;
  target: string;
}

export type BoundedReadOperation = BoundedOperation;

export interface RepositoryChange {
  code: string;
  label: string;
  path: string;
  original_path?: string | null;
  staged: boolean;
  unstaged: boolean;
}

export interface RepositoryObservationSection {
  status: "observed" | "empty" | "unavailable";
  reason: string | null;
  files?: RepositoryChange[];
  count?: number | null;
  truncated?: boolean;
  text?: string;
  chars?: number;
}

export interface IsolatedRuntimeHealth {
  contract: string;
  project_id: string;
  capabilities: {
    isolated_execution: {
      capability: string;
      state: "AVAILABLE" | "UNAVAILABLE" | "UNBOUND";
      detail: {
        transport?: string;
        worker_configured?: boolean;
        worker_reachable?: boolean;
        signature_configured?: boolean;
        image_digest_configured?: boolean;
        image_digest_matches?: boolean;
        key_id_matches?: boolean;
        runtime_available?: boolean;
        image_present?: boolean;
        smoke_test_passed?: boolean;
        work_root_writable?: boolean;
        state_store_writable?: boolean;
        last_successful_health_check?: string | null;
        worker_version?: string;
        reason?: string | null;
        [key: string]: unknown;
      };
    };
    [key: string]: unknown;
  };
}

export interface RepositoryObservation {
  schema: string;
  observed_at: string;
  repository: {
    branch: string | null;
    head: string | null;
    short_head: string | null;
    remote: string | null;
    remote_redacted: boolean;
    status: string | null;
    reason: string | null;
    clean: boolean | null;
  };
  changes: RepositoryObservationSection;
  diff: {
    unstaged: RepositoryObservationSection;
    staged: RepositoryObservationSection;
  };
  boundary: string;
}

function sessionAction(sessionId: string, action: "execute"): string {
  return `${endpoints.labSessions}/${encodeURIComponent(sessionId)}/${action}`;
}

/**
 * Execute one bounded read-only task on the existing Lab execute route.
 *
 * `requires_write` is a literal false and the operation kinds are the closed
 * read-only set. A GIT_STATUS-only task is executed on the canonical host git
 * boundary and persisted as a run plus evidence; READ/LIST continue to use the
 * isolated worker.
 */
export function executeReadOnly(
  sessionId: string,
  objective: string,
  operations: BoundedOperation[],
  acceptance: string[],
): Promise<LabRunResult> {
  return apiRequest<LabRunResult>(sessionAction(sessionId, "execute"), {
    method: "POST",
    body: JSON.stringify({
      objective,
      operations: operations.map((operation) => ({
        kind: operation.kind,
        target: operation.target,
        description: `${operation.kind} observation`,
      })),
      acceptance,
      requires_write: false,
    }),
  });
}

/**
 * Persist an authenticated human review decision for evidence in this session.
 * This decision does not accept the mission or expand execution authority.
 */
export function reviewEvidence(
  sessionId: string,
  evidenceId: string,
  decision: "APPROVED" | "REJECTED",
  rationale = "",
): Promise<LabEvidenceRecord> {
  return apiRequest<LabEvidenceRecord>(
    `${endpoints.labSessions}/${encodeURIComponent(sessionId)}/evidence/${encodeURIComponent(evidenceId)}/review`,
    { method: "POST", body: JSON.stringify({ decision, rationale }) },
  );
}

/**
 * Read the canonical workspace repository through the Lab's bounded read-only
 * git boundary. Passing `session_id` makes the backend require a usable human
 * grant that names `git_status` for this exact session.
 */
export function observeRepository(sessionId?: string): Promise<RepositoryObservation> {
  const query = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
  return apiRequest<RepositoryObservation>(`${endpoints.labRepository}${query}`);
}

export function getIntegrationHealth(projectId: string): Promise<IsolatedRuntimeHealth> {
  return apiRequest<IsolatedRuntimeHealth>(
    `${endpoints.solspireProjects}/${encodeURIComponent(projectId)}/integration-health`,
  );
}

export interface MissionApi {
  registerAgent: typeof registerAgent;
  createSession: typeof createSession;
  authorizeSession: typeof authorizeSession;
  getSessionView: typeof getSessionView;
  getGatewayView: typeof getGatewayView;
  executeReadOnly: typeof executeReadOnly;
  observeRepository: typeof observeRepository;
  reviewEvidence: typeof reviewEvidence;
  getIntegrationHealth: typeof getIntegrationHealth;
}

export const realMissionApi: MissionApi = {
  registerAgent,
  createSession,
  authorizeSession,
  getSessionView,
  getGatewayView,
  executeReadOnly,
  observeRepository,
  reviewEvidence,
  getIntegrationHealth,
};
