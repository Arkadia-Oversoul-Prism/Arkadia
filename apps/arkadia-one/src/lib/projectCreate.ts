/**
 * Canonical project creation.
 *
 * Reuses the existing SolSpire contract `POST /solspire/projects`
 * (`solspire/console_router.py::create_project`), which takes
 * `{name, template_id, metadata}` and returns `{ok, project, integration_health}`.
 * There is no frontend-owned project store: the created record is the canonical
 * SolSpire project, owner-bound to the authenticated uid by the backend.
 *
 * Creating a project grants nothing. It does not create a mission, authorize
 * execution or expand permissions.
 */
import { apiRequest, endpoints } from "../canonical";

export interface CreateProjectInput {
  name: string;
  description?: string;
}

export interface CreatedProject {
  id: string;
  name: string;
  status: string;
  description?: string;
}

export interface CreateProjectResult {
  project: CreatedProject;
}

export const PROJECT_NAME_MAX = 120;
export const PROJECT_DESCRIPTION_MAX = 500;

/** Validate the form before any request is issued. Returns an error or null. */
export function validateProjectInput(input: CreateProjectInput): string | null {
  const name = (input.name ?? "").trim();
  if (!name) return "A project name is required.";
  if (name.length > PROJECT_NAME_MAX) return `Project name must be ${PROJECT_NAME_MAX} characters or fewer.`;
  const description = (input.description ?? "").trim();
  if (description.length > PROJECT_DESCRIPTION_MAX) {
    return `Description must be ${PROJECT_DESCRIPTION_MAX} characters or fewer.`;
  }
  return null;
}

function readCreatedProject(payload: unknown): CreatedProject | null {
  if (typeof payload !== "object" || payload === null) return null;
  const record = payload as { project?: unknown };
  if (typeof record.project !== "object" || record.project === null) return null;
  const project = record.project as Record<string, unknown>;
  const id = project.id ?? project.project_id;
  if (typeof id !== "string" || !id) return null;
  const metadata = project.metadata;
  const description =
    typeof project.description === "string"
      ? project.description
      : typeof metadata === "object" && metadata !== null && typeof (metadata as { description?: unknown }).description === "string"
        ? ((metadata as { description: string }).description)
        : undefined;
  return {
    id,
    name: typeof project.name === "string" ? project.name : "",
    status: typeof project.status === "string" ? project.status : "unknown",
    description,
  };
}

/**
 * Create a canonical project. Throws an Error with the backend's own message on
 * failure; never resolves with a fabricated record.
 */
export async function createProject(input: CreateProjectInput): Promise<CreateProjectResult> {
  const validation = validateProjectInput(input);
  if (validation) throw new Error(validation);

  const name = input.name.trim();
  const description = (input.description ?? "").trim();
  const metadata: Record<string, unknown> = {};
  if (description) metadata.description = description;

  const payload = await apiRequest<unknown>(endpoints.solspireProjects, {
    method: "POST",
    body: JSON.stringify({ name, template_id: "enterprise", metadata }),
  });

  const project = readCreatedProject(payload);
  if (!project) {
    throw new Error("The backend did not return a created project record.");
  }
  return { project };
}
