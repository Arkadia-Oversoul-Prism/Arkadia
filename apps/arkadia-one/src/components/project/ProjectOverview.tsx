/**
 * The project overview.
 *
 * Identity first, then the real coordination state the canonical runtime read
 * returns, then the project's own navigation. A project with no activity yet is
 * an invitation to work, not an error.
 */
import type { WorkspaceRef } from "../../canonical";
import { ProjectRuntimeLens } from "../capabilities/CapabilityLenses";
import { PROJECT_TABS, type ProjectTab } from "../../lib/workspaceView";

export function ProjectOverview({
  projectId,
  projectName,
  projectStatus,
  workspaceRef,
  onTab,
}: {
  projectId: string | null;
  projectName: string | null;
  projectStatus: string | null;
  workspaceRef: WorkspaceRef | null;
  onTab: (tab: ProjectTab) => void;
}) {
  if (!projectId) {
    return (
      <section className="project-overview is-empty" data-testid="project-overview">
        <p className="eyebrow">Project console</p>
        <h2>No project selected</h2>
        <p className="muted">
          A project is the canonical workspace for files, conversations, missions and evidence.
          Select one in the rail, or create your first project there.
        </p>
        <p className="muted">
          Selecting or creating a project never creates a mission, an Engineering Lab session or an
          authorization grant.
        </p>
      </section>
    );
  }

  return (
    <section className="project-overview" data-testid="project-overview">
      <header className="project-overview-head">
        <div>
          <p className="eyebrow">Project console</p>
          <h2 data-testid="project-overview-name">{projectName || projectId}</h2>
        </div>
        {projectStatus ? <span className="status-pill">{projectStatus}</span> : null}
      </header>

      <dl className="project-identity" data-testid="project-overview-identity">
        <div>
          <dt>Project id</dt>
          <dd>
            <code>{projectId}</code>
          </dd>
        </div>
        <div>
          <dt>Canonical workspace</dt>
          <dd>
            {workspaceRef ? (
              <>
                {workspaceRef.displayName} <code>{workspaceRef.id}</code> · {workspaceRef.workspaceType}
              </>
            ) : (
              <span className="inspector-unavailable">Workspace binding not readable.</span>
            )}
          </dd>
        </div>
      </dl>

      <div className="project-tab-guide">
        <p className="lens-label">Where to work</p>
        <ul className="project-guide-list">
          {PROJECT_TABS.filter((entry) => entry.id !== "overview").map((entry) => (
            <li key={entry.id}>
              <button
                type="button"
                className="project-guide-row"
                onClick={() => onTab(entry.id)}
                data-testid={`project-guide-${entry.id}`}
              >
                <span className="project-guide-label">{entry.label}</span>
                <span className="project-guide-summary">{entry.summary}</span>
                <span aria-hidden className="project-guide-arrow">
                  ›
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div className="project-runtime">
        <p className="lens-label">Coordination state</p>
        <ProjectRuntimeLens projectId={projectId} projectName={projectName} />
      </div>
    </section>
  );
}
