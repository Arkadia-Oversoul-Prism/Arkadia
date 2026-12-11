/**
 * Canonical contracts consumed by Arkadia One.
 *
 * This module is deliberately a re-export, not a copy. Identity
 * (`AuthContext`), project/workspace context, the endpoint registry, the
 * authenticated transport, the mission lifecycle and the run/evidence
 * projection all come from `web/arkadia_console/src`. Arkadia One adds a
 * surface; it does not add a second provider, project database, mission store
 * or authorization system.
 */
export { AuthProvider, useAuth } from "../../../web/arkadia_console/src/contexts/AuthContext";
export type { AuthUser, IdentityState } from "../../../web/arkadia_console/src/contexts/AuthContext";

export {
  ProjectProvider,
  useProjectContext,
} from "../../../web/arkadia_console/src/lib/projectContext";
export type {
  ProjectRef,
  WorkspaceRef,
} from "../../../web/arkadia_console/src/lib/projectContext";

export { ApiError, apiRequest } from "../../../web/arkadia_console/src/lib/apiClient";
export { endpoints } from "../../../web/arkadia_console/src/lib/endpoints";

export {
  AGENT_ROLES,
  READ_ONLY_ROLES,
  SESSION_STATE_MEANING,
  authorizeSession,
  createSession,
  executeBounded,
  forgetMissionSession,
  getGatewayView,
  getSessionView,
  recallMissionSession,
  registerAgent,
  rememberMissionSession,
} from "../../../web/arkadia_console/src/components/lab/missionContract";
export type {
  AgentRole,
  LabAgent,
  LabAuthorization,
  LabDispatchResult,
  LabEvent,
  LabGatewayView,
  LabProviderStatus,
  LabRunResult,
  LabSession,
  LabSessionView,
  MissionSessionHint,
} from "../../../web/arkadia_console/src/components/lab/missionContract";
export type {
  LabArtifactRecord,
  LabEvidenceRecord,
  LabRunRecord,
  LabWorkEvent,
} from "../../../web/arkadia_console/src/components/lab/labRunTrace";
