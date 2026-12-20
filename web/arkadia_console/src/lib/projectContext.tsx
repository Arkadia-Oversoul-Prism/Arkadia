/**
 * The shared project-scoped context object.
 *
 * One object answers "which project am I in" for the whole console. Before this
 * module each surface held its own copy: `WorkspacePage` kept a local
 * `projectId` state, `ProjectsPage` derived a selection from its route section,
 * and the Engineering Lab had no project binding at all. Three copies of one
 * fact is how a conversation ends up scoped to a different project than the
 * session it produced.
 *
 * This is a *context*, not a store. It owns no persistence and no authority:
 *
 *  * the project list is a real read of `GET /solspire/projects` (the same
 *    contract `ProjectsPage` and the Solariun `projects` lens already read);
 *  * the canonical workspace is a real read of `GET /solspire/workspace`, which
 *    the Lab requires as `workspace_ref` whenever a `project_ref` is present
 *    (`api/lab_routes.py` refuses a mismatch with 409);
 *  * the active project is a *selection*, and selecting a project grants
 *    nothing. Authorization remains a separate human act recorded against a
 *    session, exactly as before.
 *
 * The object carries only what the real contracts publish. `Project.to_dict()`
 * (`solspire/project_manager.py`) yields id / name / status / created_at /
 * updated_at / metadata / conversations / owner_uid — there is no branch or
 * revision field on a project, so none is invented here. The repository
 * revision the Lab observes is a *session* fact (`repository_ref`) and stays
 * where the server reports it.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ApiError, apiRequest } from "./apiClient";
import { endpoints } from "./endpoints";
import { useAuth } from "../contexts/AuthContext";
import { useHydration, type Hydration } from "./useHydration";

/** One project, as the canonical contract publishes it. */
export interface ProjectRef {
  id: string;
  name: string;
  status: string;
  description?: string;
}

/** The canonical workspace bound to the authenticated subject. */
export interface WorkspaceRef {
  id: string;
  displayName: string;
  workspaceType: string;
}

/** The fields Arkadia One may send when creating a canonical project. */
export interface CreateProjectInput {
  name: string;
  description?: string;
  templateId?: string;
}

export interface ProjectContextValue {
  /** The project list read, with its own hydration state. */
  projects: Hydration<unknown>;
  /** The projects this identity can see, normalised. */
  projectRows: ProjectRef[];
  /** The count the contract reports, or the row count when it reports none. */
  projectCount: number;
  /** The canonical workspace read, with its own hydration state. */
  workspace: Hydration<unknown>;
  /** The canonical workspace, or null when it could not be read. */
  workspaceRef: WorkspaceRef | null;
  /** The active project id, or null when the console is unscoped. */
  activeProjectId: string | null;
  /** The active project record, or null. */
  activeProject: ProjectRef | null;
  /** Select a project, or clear the selection with null. */
  selectProject: (projectId: string | null) => void;
  /**
   * Create a canonical project and select it. The POST is the only write; the
   * returned project is the server's record, never a client-invented row. The
   * canonical list is refreshed after the POST, and the new project is shown
   * from the server response until that refresh lands.
   */
  createProject: (input: CreateProjectInput) => Promise<ProjectRef>;
  /** True when a project is selected and the canonical workspace is known. */
  canBindProject: boolean;
}

const ProjectContext = createContext<ProjectContextValue | null>(null);

/**
 * Session key for the remembered project selection.
 *
 * Session-scoped on purpose: a project selection is a working context, not a
 * preference. A new browser session starts unscoped, and the value is always
 * re-validated against the live project list before it is trusted.
 */
const ACTIVE_PROJECT_KEY = "arkadia.activeProjectId";

/** Persist the selection, tolerating storage being unavailable. */
function rememberProject(projectId: string | null): void {
  try {
    if (projectId) window.sessionStorage.setItem(ACTIVE_PROJECT_KEY, projectId);
    else window.sessionStorage.removeItem(ACTIVE_PROJECT_KEY);
  } catch {
    // Storage unavailable (private mode, disabled cookies): the selection still
    // works for this page's lifetime, it just does not survive a reload.
  }
}

export function rowDescription(row: Record<string, unknown>): string | undefined {
  if (typeof row.description === "string") return row.description;
  const metadata = row.metadata;
  if (typeof metadata === "object" && metadata !== null) {
    const value = (metadata as Record<string, unknown>).description;
    if (typeof value === "string") return value;
  }
  return undefined;
}

function readProjectRows(data: unknown): ProjectRef[] {
  const payload = data as { projects?: unknown[] } | unknown[] | null;
  if (!payload) return [];
  const list = Array.isArray(payload)
    ? payload
    : Array.isArray((payload as { projects?: unknown[] }).projects)
      ? ((payload as { projects?: unknown[] }).projects as unknown[])
      : [];
  return list
    .filter((row): row is Record<string, unknown> => typeof row === "object" && row !== null)
    .map((row) => ({
      id: String(row.project_id ?? row.id ?? ""),
      name: String(row.name ?? row.title ?? "Untitled project"),
      status: String(row.status ?? "unknown"),
      description: rowDescription(row),
    }))
    .filter((row) => row.id);
}

/** Parse the canonical `{ project }` response of `POST /solspire/projects`. */
function readCreatedProject(data: unknown): ProjectRef {
  const payload = data as { project?: unknown } | null;
  const row = payload?.project;
  if (typeof row !== "object" || row === null) {
    throw new ApiError("The backend did not return the created project.", {
      kind: "UNKNOWN",
      path: endpoints.solspireProjects,
    });
  }
  const record = row as Record<string, unknown>;
  const id = typeof record.id === "string" ? record.id : "";
  const name = typeof record.name === "string" ? record.name : "";
  if (!id || !name.trim()) {
    throw new ApiError("The backend returned a project without a canonical id or name.", {
      kind: "UNKNOWN",
      path: endpoints.solspireProjects,
    });
  }
  return {
    id,
    name,
    status: typeof record.status === "string" ? record.status : "unknown",
    description: rowDescription(record),
  };
}

function readProjectCount(data: unknown, fallback: number): number {
  if (typeof data !== "object" || data === null) return fallback;
  const count = (data as { count?: unknown }).count;
  return typeof count === "number" ? count : fallback;
}

function readWorkspaceRef(data: unknown): WorkspaceRef | null {
  if (typeof data !== "object" || data === null) return null;
  const workspace = (data as { workspace?: unknown }).workspace;
  if (typeof workspace !== "object" || workspace === null) return null;
  const record = workspace as Record<string, unknown>;
  const id = record.id;
  if (typeof id !== "string" || !id) return null;
  return {
    id,
    displayName: typeof record.display_name === "string" ? record.display_name : "Workspace",
    workspaceType: typeof record.workspace_type === "string" ? record.workspace_type : "canonical",
  };
}

export function ProjectProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth();
  // The active project is a *selection*, not a server fact — so remembering it
  // across a reload is not inventing state, it is remembering a choice the user
  // made. Without this, a refresh silently dropped the project and the next
  // conversation was scoped to nothing while the previous one was scoped to a
  // project: the exact "navigation silently discards active work" failure.
  //
  // It is session-scoped, not durable: a new browser session starts unscoped,
  // and the selection is re-validated against the live project list below, so a
  // remembered id that no longer exists (archived, or another identity's) is
  // dropped rather than trusted.
  const [activeProjectId, setActiveProjectId] = useState<string | null>(() => {
    if (typeof window === "undefined") return null;
    try {
      return window.sessionStorage.getItem(ACTIVE_PROJECT_KEY);
    } catch {
      return null;
    }
  });

  // The canonical POST response, held only until the refreshed list includes
  // the same id. It is an echo of a server record, not a second project store.
  const [createdProject, setCreatedProject] = useState<ProjectRef | null>(null);

  // A real sign-out must not leave the previous identity's project selected or
  // echoed. The initial unauthenticated render is not a sign-out, so only clear
  // after authentication has actually been established once.
  const hadAuthentication = useRef(false);
  useEffect(() => {
    if (isAuthenticated) {
      hadAuthentication.current = true;
      return;
    }
    if (!hadAuthentication.current) return;
    hadAuthentication.current = false;
    setCreatedProject(null);
    setActiveProjectId(null);
    rememberProject(null);
  }, [isAuthenticated]);

  // Both reads are owner-scoped and both re-run when the identity settles, so a
  // sign-in does not leave the console holding an unauthenticated empty list.
  // They are gated on the identity rather than issued optimistically: a read
  // spent before it is known can only 401, and every cold load of every surface
  // logged two of those.
  const projects = useHydration<unknown>(
    endpoints.solspireProjects,
    (p) => apiRequest<unknown>(p),
    [isAuthenticated],
    isAuthenticated,
  );
  const workspace = useHydration<unknown>(
    endpoints.solspireWorkspace,
    (p) => apiRequest<unknown>(p),
    [isAuthenticated],
    isAuthenticated,
  );

  const canonicalRows = useMemo(() => readProjectRows(projects.data), [projects.data]);
  const projectRows = useMemo(() => {
    if (createdProject && !canonicalRows.some((row) => row.id === createdProject.id)) {
      return [createdProject, ...canonicalRows];
    }
    return canonicalRows;
  }, [canonicalRows, createdProject]);
  const projectCount = useMemo(() => {
    const reported = readProjectCount(projects.data, canonicalRows.length);
    return createdProject ? Math.max(reported, projectRows.length) : reported;
  }, [projects.data, canonicalRows.length, createdProject, projectRows.length]);
  const workspaceRef = useMemo(() => readWorkspaceRef(workspace.data), [workspace.data]);

  useEffect(() => {
    if (createdProject && canonicalRows.some((row) => row.id === createdProject.id)) {
      setCreatedProject(null);
    }
  }, [canonicalRows, createdProject]);

  // A selection that is no longer in the list (archived, or belonging to a
  // previous identity) must not stay active: the console would otherwise scope
  // a conversation to a project the backend will refuse.
  useEffect(() => {
    if (projects.state !== "ready") return;
    if (activeProjectId && !projectRows.some((row) => row.id === activeProjectId)) {
      setActiveProjectId(null);
      // The remembered selection is stale too — clearing only the state would
      // resurrect it on the next reload.
      rememberProject(null);
    }
  }, [projects.state, projectRows, activeProjectId]);

  const selectProject = useCallback((projectId: string | null) => {
    setActiveProjectId(projectId);
    rememberProject(projectId);
  }, []);

  const createProject = useCallback(
    async (input: CreateProjectInput): Promise<ProjectRef> => {
      const name = input.name.trim();
      if (!name) {
        throw new ApiError("Project name is required.", {
          kind: "BAD_REQUEST",
          path: endpoints.solspireProjects,
        });
      }
      if (name.length > 200) {
        throw new ApiError("Project name must be 200 characters or fewer.", {
          kind: "BAD_REQUEST",
          path: endpoints.solspireProjects,
        });
      }
      const description = (input.description ?? "").trim();
      if (description.length > 1000) {
        throw new ApiError("Project description must be 1000 characters or fewer.", {
          kind: "BAD_REQUEST",
          path: endpoints.solspireProjects,
        });
      }
      const payload: Record<string, unknown> = {
        name,
        template_id: input.templateId?.trim() || "enterprise",
      };
      if (description) payload.metadata = { description };

      const response = await apiRequest<unknown>(endpoints.solspireProjects, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const project = readCreatedProject(response);
      setCreatedProject(project);
      setActiveProjectId(project.id);
      rememberProject(project.id);
      projects.reload();
      return project;
    },
    [projects.reload],
  );

  const activeProject = useMemo(
    () => projectRows.find((row) => row.id === activeProjectId) ?? null,
    [projectRows, activeProjectId],
  );

  const value = useMemo<ProjectContextValue>(
    () => ({
      projects,
      projectRows,
      projectCount,
      workspace,
      workspaceRef,
      activeProjectId,
      activeProject,
      selectProject,
      createProject,
      canBindProject: Boolean(activeProjectId) && workspaceRef !== null,
    }),
    [
      projects,
      projectRows,
      projectCount,
      workspace,
      workspaceRef,
      activeProjectId,
      activeProject,
      selectProject,
      createProject,
    ],
  );

  return <ProjectContext.Provider value={value}>{children}</ProjectContext.Provider>;
}

export function useProjectContext(): ProjectContextValue {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error("useProjectContext must be used within ProjectProvider");
  return ctx;
}

/**
 * The same context, tolerant of absence.
 *
 * The global Arkana overlay is mounted by the shell, and the shell is rendered
 * in tests (and in any future embedding) without a `ProjectProvider`. The
 * overlay must not crash the whole shell in that case: it degrades to "no
 * project selected", which is the honest state when no provider is present.
 *
 * This is additive — `useProjectContext` keeps its strict contract, so a
 * surface that *requires* the shared context still fails loudly if it is
 * mounted outside the provider.
 */
export function useOptionalProjectContext(): ProjectContextValue | null {
  return useContext(ProjectContext);
}
