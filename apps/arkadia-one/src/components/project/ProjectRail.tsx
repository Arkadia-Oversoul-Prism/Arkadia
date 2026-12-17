/**
 * The rail's project section: selection, switching and first-project creation.
 *
 * Conversation-first means this is a compact list, not the full mission panel.
 * Every row is a canonical project record; selecting one binds the working
 * context and grants nothing — no mission, session or authorization is created.
 */
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useProjectContext } from "../../canonical";
import { UNREPORTED_STATUS_LABEL, buildProjectCards, shortProjectId } from "../../lib/projectPresentation";
import {
  PROJECT_DESCRIPTION_MAX,
  PROJECT_NAME_MAX,
  describeProjectCreationError,
  validateProjectDraft,
} from "../../lib/projectCreation";

export function ProjectRail() {
  const { projects, projectRows, projectCount, workspace, workspaceRef, activeProjectId, selectProject, createProject } =
    useProjectContext();

  const cards = useMemo(() => buildProjectCards(projectRows), [projectRows]);
  const activeCard = cards.find((card) => card.project.id === activeProjectId) ?? null;
  const workspaceReady = workspace.state === "ready" && workspaceRef !== null;

  const [formOpen, setFormOpen] = useState(false);
  const [draftName, setDraftName] = useState("");
  const [draftDescription, setDraftDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [creationError, setCreationError] = useState<string | null>(null);
  const [createdNotice, setCreatedNotice] = useState<string | null>(null);
  const nameRef = useRef<HTMLInputElement>(null);
  const submittingRef = useRef(false);

  useEffect(() => {
    if (formOpen) nameRef.current?.focus();
  }, [formOpen]);

  // A first-project workspace opens the creation form itself: an empty project
  // list is an onboarding moment, not a warning the user has to dismiss.
  const autoOpened = useRef(false);
  useEffect(() => {
    if (autoOpened.current) return;
    if (projects.state === "ready" && cards.length === 0) {
      autoOpened.current = true;
      setFormOpen(true);
    }
  }, [projects.state, cards.length]);

  function openForm(): void {
    setFormOpen(true);
    setCreationError(null);
    setCreatedNotice(null);
  }

  function closeForm(): void {
    if (submittingRef.current) return;
    setFormOpen(false);
    setCreationError(null);
    setDraftName("");
    setDraftDescription("");
  }

  async function submitCreation(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (submittingRef.current) return;
    const validation = validateProjectDraft(draftName, draftDescription);
    if (validation) {
      setCreationError(validation);
      nameRef.current?.focus();
      return;
    }
    submittingRef.current = true;
    setSubmitting(true);
    setCreationError(null);
    setCreatedNotice(null);
    try {
      const project = await createProject({ name: draftName, description: draftDescription });
      setFormOpen(false);
      setDraftName("");
      setDraftDescription("");
      setCreatedNotice(`Created “${project.name}” · #${shortProjectId(project.id)}. It is selected and ready.`);
    } catch (caught) {
      setCreationError(describeProjectCreationError(caught));
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <div className="rail-projects" data-testid="project-selection">
      <div className="rail-projects-head">
        <span className="muted" data-testid="project-count">
          {projectCount} project(s) reported
        </span>
        <button type="button" className="ghost rail-projects-refresh" onClick={() => projects.reload()} data-testid="projects-refresh">
          Refresh
        </button>
      </div>

      {!formOpen ? (
        <button type="button" className="rail-create-trigger" onClick={openForm} data-testid="project-create-open">
          <span aria-hidden="true">+</span> Create project
        </button>
      ) : (
        <form
          className="rail-create-form"
          data-testid="project-create-form"
          onSubmit={submitCreation}
          aria-label="Create a canonical project"
          aria-busy={submitting}
          noValidate
        >
          <label htmlFor="rail-project-create-name">Project name</label>
          <input
            id="rail-project-create-name"
            ref={nameRef}
            data-testid="project-create-name"
            value={draftName}
            onChange={(event) => {
              setDraftName(event.target.value);
              setCreationError(null);
            }}
            maxLength={PROJECT_NAME_MAX}
            autoComplete="off"
            aria-required="true"
            aria-invalid={creationError ? true : undefined}
          />
          <label htmlFor="rail-project-create-description">
            Description <span className="muted">(optional)</span>
          </label>
          <textarea
            id="rail-project-create-description"
            data-testid="project-create-description"
            value={draftDescription}
            onChange={(event) => {
              setDraftDescription(event.target.value);
              setCreationError(null);
            }}
            maxLength={PROJECT_DESCRIPTION_MAX}
            rows={2}
          />
          <p className="rail-create-hint">
            Canonical SolSpire project owned by your verified identity. No mission, session or
            authorization is created.
          </p>
          {creationError ? (
            <p className="rail-create-error" role="alert" data-testid="project-create-error">
              {creationError}
            </p>
          ) : null}
          <div className="rail-create-actions">
            <button type="button" className="ghost" onClick={closeForm} disabled={submitting} data-testid="project-create-cancel">
              Cancel
            </button>
            <button type="submit" disabled={submitting} data-testid="project-create-submit">
              {submitting ? "Creating…" : "Create"}
            </button>
          </div>
        </form>
      )}

      {createdNotice ? (
        <p className="rail-create-success" role="status" data-testid="project-create-success">
          {createdNotice}
        </p>
      ) : null}

      {projects.state === "loading" ? (
        <p className="muted" data-testid="projects-loading">
          Reading projects…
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
        <div className="rail-onboarding" data-testid="projects-onboarding">
          <p className="rail-onboarding-title">Your first project</p>
          <p className="muted">
            A project is the canonical workspace for files, conversations, missions and evidence.
            Name it above to begin; nothing is fabricated and no mission is created.
          </p>
        </div>
      ) : null}

      {cards.length > 0 ? (
        <ul className="rail-project-list" data-testid="project-list">
          {cards.map((card) => {
            const selected = card.project.id === activeProjectId;
            return (
              <li key={card.project.id}>
                <button
                  type="button"
                  className={`rail-project${selected ? " is-active" : ""}`}
                  aria-pressed={selected}
                  aria-label={`${selected ? "Deselect" : "Select"} project ${card.displayName}${
                    card.duplicateName ? ` (${card.shortId})` : ""
                  }`}
                  onClick={() => selectProject(selected ? null : card.project.id)}
                  data-testid={`project-row-${card.project.id}`}
                >
                  <span className="rail-project-name">
                    {card.displayName}
                    {card.duplicateName ? <code className="rail-project-short">#{card.shortId}</code> : null}
                  </span>
                  <span className="rail-project-meta">
                    <span className="status-pill">{card.statusLabel}</span>
                    <span className="rail-project-state">{selected ? "Selected" : "Select"}</span>
                  </span>
                  {card.description ? <span className="rail-project-description">{card.description}</span> : null}
                </button>
                <details className="technical rail-project-technical">
                  <summary>Technical</summary>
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

      <div className="rail-binding" data-testid="workspace-state">
        {activeCard ? (
          <>
            <p className="rail-binding-line">
              <span className="eyebrow">Selected</span>{" "}
              <span data-testid="active-project">
                {activeCard.displayName} <code>#{activeCard.shortId}</code>
              </span>{" "}
              <span className="status-pill" data-testid="active-project-status">
                {activeCard.statusLabel}
              </span>
            </p>
            {workspace.state === "loading" ? <p className="muted">Reading the canonical workspace…</p> : null}
            {workspaceReady && workspaceRef ? (
              <p className="rail-binding-line" data-testid="workspace-binding">
                Workspace <code>{workspaceRef.id}</code> · {workspaceRef.workspaceType}
              </p>
            ) : null}
            {workspace.state === "ready" && !workspaceRef ? (
              <p className="blocked">The canonical workspace response did not include a workspace id.</p>
            ) : null}
            {workspace.state === "unavailable" || workspace.state === "auth-required" || workspace.state === "forbidden" ? (
              <p className="blocked">The canonical workspace is unavailable; mission creation is blocked.</p>
            ) : null}
          </>
        ) : (
          <p className="rail-binding-line">
            <span className="eyebrow">Selected</span>{" "}
            <span className="blocked" data-testid="no-active-project">
              No project selected
            </span>{" "}
            <span className="rail-binding-status" data-testid="active-project-status">
              {UNREPORTED_STATUS_LABEL}
            </span>
          </p>
        )}
      </div>
    </div>
  );
}
