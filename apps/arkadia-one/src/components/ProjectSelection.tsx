/**
 * Canonical project selection and first-project onboarding.
 *
 * Selecting a project grants nothing: it establishes the working context that
 * a mission and a project-scoped conversation bind to. The canonical workspace
 * is read alongside the project list because the Lab refuses a project without
 * its workspace.
 *
 * When the identity owns no projects, the empty state offers a real creation
 * form backed by the canonical `POST /solspire/projects` contract. A project is
 * shown as created only after the backend confirms it; the list is then
 * re-read from the server and the new project is selected. Creating or
 * selecting a project never creates a mission or authorizes execution.
 */
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useProjectContext } from "../canonical";
import { UNREPORTED_STATUS_LABEL, buildProjectCards } from "../lib/projectPresentation";
import {
  PROJECT_DESCRIPTION_MAX,
  PROJECT_NAME_MAX,
  createProject,
  validateProjectInput,
} from "../lib/projectCreate";

function ProjectCreateForm({
  onCreated,
}: {
  onCreated: (projectId: string) => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setError(null);
    setSuccess(null);
    const validation = validateProjectInput({ name, description });
    if (validation) {
      setError(validation);
      return;
    }
    setBusy(true);
    try {
      const result = await createProject({ name, description });
      setSuccess(`Created “${result.project.name || result.project.id}”.`);
      setName("");
      setDescription("");
      onCreated(result.project.id);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Project creation failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="project-create" onSubmit={onSubmit} data-testid="project-create-form" noValidate>
      <h3>Create your first project</h3>
      <p>
        A project is the canonical SolSpire workspace for conversations, missions and evidence. Creating one does not
        authorize any execution.
      </p>
      <label>
        <span>Project name</span>
        <input
          type="text"
          value={name}
          onChange={(event) => setName(event.target.value)}
          maxLength={PROJECT_NAME_MAX}
          required
          aria-required="true"
          aria-invalid={error ? true : undefined}
          placeholder="e.g. Aurora Platform"
          data-testid="project-create-name"
          disabled={busy}
        />
      </label>
      <label>
        <span>Description (optional)</span>
        <textarea
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          maxLength={PROJECT_DESCRIPTION_MAX}
          placeholder="What is this project for?"
          data-testid="project-create-description"
          disabled={busy}
        />
      </label>
      {error ? (
        <p className="project-create-error" role="alert" data-testid="project-create-error">
          {error}
        </p>
      ) : null}
      {success ? (
        <p className="project-create-success" role="status" data-testid="project-create-success">
          {success}
        </p>
      ) : null}
      <div className="project-create-actions">
        <button type="submit" disabled={busy} data-testid="project-create-submit">
          {busy ? "Creating…" : "Create project"}
        </button>
      </div>
    </form>
  );
}

export function ProjectSelection() {
  const { projects, projectRows, projectCount, workspace, workspaceRef, activeProjectId, selectProject } =
    useProjectContext();

  const cards = useMemo(() => buildProjectCards(projectRows), [projectRows]);
  const activeCard = cards.find((card) => card.project.id === activeProjectId) ?? null;
  const workspaceReady = workspace.state === "ready" && workspaceRef !== null;

  // A newly created project is selected only once the refreshed canonical list
  // actually contains it, so the stale-selection guard cannot clear it first.
  const pendingSelection = useRef<string | null>(null);
  const onCreated = (projectId: string) => {
    pendingSelection.current = projectId;
    projects.reload();
  };
  useEffect(() => {
    const pending = pendingSelection.current;
    if (!pending) return;
    if (projectRows.some((row) => row.id === pending)) {
      pendingSelection.current = null;
      selectProject(pending);
    }
  }, [projectRows, selectProject]);

  return (
    <section className="panel project-panel" data-testid="project-selection" aria-labelledby="project-selection-title">
      <div className="panel-head">
        <div>
          <p className="eyebrow">Project and workspace</p>
          <h2 id="project-selection-title">Select an existing project</h2>
        </div>
        <span className="muted" data-testid="project-count">
          {projectCount} project(s) reported
        </span>
      </div>

      {projects.state === "loading" ? (
        <p className="muted" data-testid="projects-loading">
          Loading projects from the canonical contract…
        </p>
      ) : null}
      {projects.state === "auth-required" ? (
        <p className="blocked" data-testid="projects-auth-required">
          The backend did not accept this session. Sign in again.
        </p>
      ) : null}
      {projects.state === "forbidden" ? (
        <p className="blocked" data-testid="projects-forbidden">
          This identity is not authorized to read projects.
        </p>
      ) : null}
      {projects.state === "unavailable" ? (
        <p className="blocked" data-testid="projects-unavailable">
          Projects are unavailable because the backend is unreachable. No project list is invented.
        </p>
      ) : null}
      {projects.state === "error" ? (
        <p className="error" data-testid="projects-error">
          Project read failed: {projects.error?.message ?? "failure detail unavailable"}.
        </p>
      ) : null}

      {projects.state === "ready" && cards.length === 0 ? (
        <ProjectCreateForm onCreated={onCreated} />
      ) : null}

      {cards.length > 0 ? (
        <ul className="projects" data-testid="project-list">
          {cards.map((card) => {
            const selected = card.project.id === activeProjectId;
            return (
              <li key={card.project.id} className={selected ? "project-card selected" : "project-card"}>
                <button
                  type="button"
                  className="project-select"
                  aria-pressed={selected}
                  aria-label={`${selected ? "Deselect" : "Select"} project ${card.displayName}${
                    card.duplicateName ? ` (${card.shortId})` : ""
                  }`}
                  onClick={() => selectProject(selected ? null : card.project.id)}
                  data-testid={`project-row-${card.project.id}`}
                >
                  <span className="project-heading">
                    <span className="project-name">{card.displayName}</span>
                    {card.duplicateName ? (
                      <code className="project-short-id" title="Short stable identifier">
                        #{card.shortId}
                      </code>
                    ) : null}
                  </span>
                  <span className="project-meta">
                    <span className="status-pill">{card.statusLabel}</span>
                    <span className={selected ? "selected-badge" : "select-hint"}>
                      {selected ? "Selected" : "Select"}
                    </span>
                  </span>
                  {card.description ? <span className="project-description">{card.description}</span> : null}
                </button>
                <details className="technical">
                  <summary>Technical details</summary>
                  <dl>
                    <div>
                      <dt>Project id</dt>
                      <dd>
                        <code>{card.project.id}</code>
                      </dd>
                    </div>
                    <div>
                      <dt>Lifecycle status</dt>
                      <dd>{card.statusLabel}</dd>
                    </div>
                  </dl>
                </details>
              </li>
            );
          })}
        </ul>
      ) : null}

      <div className="binding-summary" data-testid="workspace-state">
        <div className="binding-item">
          <span className="eyebrow">Selected project</span>
          {activeCard ? (
            <span data-testid="active-project">
              {activeCard.displayName} · <code>#{activeCard.shortId}</code>
            </span>
          ) : (
            <span className="blocked" data-testid="no-active-project">
              No project selected
            </span>
          )}
        </div>
        <div className="binding-item">
          <span className="eyebrow">Project lifecycle status</span>
          <span data-testid="active-project-status">
            {activeCard ? activeCard.statusLabel : UNREPORTED_STATUS_LABEL}
          </span>
        </div>
        <div className="binding-item">
          <span className="eyebrow">Canonical workspace</span>
          {workspace.state === "loading" ? <span className="muted">Reading the canonical workspace…</span> : null}
          {workspaceReady && workspaceRef ? (
            <span data-testid="workspace-binding">
              {workspaceRef.displayName} <code>{workspaceRef.id}</code> · {workspaceRef.workspaceType}
            </span>
          ) : null}
          {workspace.state === "ready" && !workspaceRef ? (
            <span className="blocked">
              The canonical workspace response did not include a workspace id. Mission creation is blocked.
            </span>
          ) : null}
          {workspace.state === "auth-required" ? (
            <span className="blocked">The workspace read was refused as unauthenticated.</span>
          ) : null}
          {workspace.state === "unavailable" ? (
            <span className="blocked">
              The canonical workspace is unavailable. Mission creation is blocked rather than claiming a binding.
            </span>
          ) : null}
          {workspace.state === "forbidden" ? (
            <span className="blocked">This identity is not authorized to read the canonical workspace.</span>
          ) : null}
        </div>
      </div>

      {!activeCard ? (
        <p className="blocked" data-testid="no-active-project-note">
          No project is selected. A mission cannot be created without a project and canonical workspace binding.
        </p>
      ) : null}

      <p className="muted technical-note">
        Selecting a project grants nothing. Full project ids appear only under technical details; the short identifier
        is stable and disambiguates duplicate names.
      </p>
    </section>
  );
}
