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
  CreateProjectInput,
  ProjectRef,
  WorkspaceRef,
} from "../../../web/arkadia_console/src/lib/projectContext";

export { ApiError, apiRequest, getApiAuthToken } from "../../../web/arkadia_console/src/lib/apiClient";
export { API_BASE } from "../../../web/arkadia_console/src/lib/apiConfig";
export {
  endpoints,
  labSession,
  solspireProject,
  solspireProjectTasks,
  solspireProjectFiles,
  solspireProjectEvents,
  solspireProjectConversations,
  solspireProjectConversation,
  solspireProjectConversationMessages,
  solspireProjectRuntime,
} from "../../../web/arkadia_console/src/lib/endpoints";

export { useHydration } from "../../../web/arkadia_console/src/lib/useHydration";
export type {
  Hydration,
  HydrationState,
} from "../../../web/arkadia_console/src/lib/useHydration";

/** The canonical Arkana conversational contract (JSON + SSE). */
export { askArkana, streamArkana, sessionId } from "../../../web/arkadia_console/src/lib/arkana";
export type {
  ArkanaMessage,
  ArkanaReply,
  ArkanaTurn,
  StreamHandlers,
} from "../../../web/arkadia_console/src/lib/arkana";

/** The canonical project-conversation adapter over SolSpire + Knowledge OS. */
export {
  appendProjectTurn,
  archiveProjectConversation,
  renameProjectConversation,
  clearProjectConversation,
  updateProjectMessage,
  deleteProjectMessage,
  createProjectConversation,
  ensureProjectConversation,
  listProjectConversations,
} from "../../../web/arkadia_console/src/lib/projectConversation";
export type {
  AppendTurnResult,
  ProjectConversation,
  ProjectTurn,
} from "../../../web/arkadia_console/src/lib/projectConversation";

/** Provenance channels the Oracle reports alongside a reply. */
export { buildProvenance } from "../../../web/arkadia_console/src/components/arkana/arkanaProvenanceContract";
export type {
  ArkanaProvenance,
  ArkanaSourceRef,
} from "../../../web/arkadia_console/src/components/arkana/arkanaProvenanceContract";

/**
 * The canonical, dependency-free Markdown renderer. Reusing it keeps one
 * sanitising implementation (link protocol allow-list, no raw HTML) instead of
 * a second renderer in this app.
 */
export { default as MarkdownViewer } from "../../../web/arkadia_console/src/components/arkana/MarkdownViewer";

/** Knowledge OS search-result presentation helpers (pure, dependency-free). */
export {
  countSearchRecords,
  isKnowledgeSearchData,
  recordDetail,
  recordTitle,
} from "../../../web/arkadia_console/src/pages/knowledge/knowledgeContracts";
export type { KnowledgeSearchData } from "../../../web/arkadia_console/src/pages/knowledge/knowledgeContracts";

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
