/**
 * Project activity and evidence.
 *
 * Two real reads, never a timeline the frontend invents:
 *  - `GET /solspire/projects/{id}/events` is the project's recorded activity;
 *  - the Lab session read model supplies the authorization and lifecycle the
 *    evidence belongs to. The evidence payload itself is server-side.
 */
import { endpoints, useHydration } from "../../canonical";
import { loadCanvas, loadProjectEvents, type CanvasRead, type ProjectActivityEvent } from "../../lib/capabilities";
import { EXECUTION_BOUNDARY_NOTE, statusFromSessionState, statusTone } from "../../lib/status";

function timeLabel(value: string | null): string {
  if (!value) return "time not reported";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "time not reported";
  return parsed.toISOString().replace("T", " ").slice(0, 16) + "Z";
}

export function ActivityEvidence({
  projectId,
  projectName,
  isAuthenticated,
}: {
  projectId: string | null;
  projectName: string | null;
  isAuthenticated: boolean;
}) {
  const events = useHydration<ProjectActivityEvent[]>(
    projectId ? `${endpoints.solspireProjects}/${encodeURIComponent(projectId)}/events` : "project-events",
    () => (projectId ? loadProjectEvents(projectId) : Promise.resolve([])),
    [projectId],
    isAuthenticated && Boolean(projectId),
  );
  const canvas = useHydration<CanvasRead>(
    endpoints.canvas,
    () => loadCanvas(projectId),
    [projectId],
    isAuthenticated,
  );

  if (!projectId) {
    return (
      <section className="lens" data-testid="activity-workspace">
        <header className="lens-head">
          <div>
            <p className="eyebrow">Recorded activity</p>
            <h2>Select a project</h2>
          </div>
        </header>
        <p className="muted">Activity and evidence are scoped to a project. Choose one in the rail.</p>
      </section>
    );
  }

  const sessions = canvas.data?.lab.sessions ?? [];

  return (
    <section className="lens" data-testid="activity-workspace" aria-label="Project activity and evidence">
      <header className="lens-head">
        <div>
          <p className="eyebrow">Recorded activity</p>
          <h2>{projectName || "Current project"}</h2>
        </div>
      </header>

      <div className="lens-block">
        <p className="lens-label">Project events</p>
        {events.state === "loading" || events.state === "idle" ? (
          <p className="muted">Reading the project activity stream…</p>
        ) : events.state === "ready" && events.data ? (
          events.data.length === 0 ? (
            <p className="muted" data-testid="activity-empty">
              No project events are recorded yet. Creating a project, uploading a file or recording a
              conversation turn writes an event; nothing is synthesised here.
            </p>
          ) : (
            <ol className="activity-timeline" data-testid="activity-timeline">
              {events.data.map((event) => (
                <li key={event.id} className="activity-entry">
                  <span className="activity-type">{event.type}</span>
                  <span className="activity-summary">{event.summary || "No summary recorded."}</span>
                  <span className="activity-time">{timeLabel(event.createdAt)}</span>
                </li>
              ))}
            </ol>
          )
        ) : (
          <p className="blocked" data-testid="activity-unavailable">
            Activity unavailable ({events.state}). The stream did not return a recognisable record.
          </p>
        )}
      </div>

      <div className="lens-block">
        <p className="lens-label">Evidence trail</p>
        {canvas.state === "loading" || canvas.state === "idle" ? (
          <p className="muted">Reading the Lab session read model…</p>
        ) : canvas.state === "ready" && canvas.data ? (
          sessions.length === 0 ? (
            <p className="muted" data-testid="evidence-empty">
              No Engineering Lab session is recorded. Selecting a project does not create one.
            </p>
          ) : (
            <ul className="evidence-list" data-testid="evidence-list">
              {sessions.map((session) => {
                const status = statusFromSessionState(session.state);
                return (
                  <li key={session.sessionId} className="evidence-entry">
                    <span className={`status-pill tone-${statusTone(status)}`}>{status}</span>
                    <code>{session.sessionId}</code>
                    {session.objective ? <p className="muted">{session.objective}</p> : null}
                    <p className="muted">
                      {session.authorizationRef
                        ? `Human authorization ${session.authorizationRef}`
                        : "No human authorization recorded for this session."}
                    </p>
                  </li>
                );
              })}
            </ul>
          )
        ) : (
          <p className="blocked" data-testid="evidence-unavailable">
            Evidence unavailable ({canvas.state}).
          </p>
        )}
        <p className="muted">{EXECUTION_BOUNDARY_NOTE}</p>
      </div>
    </section>
  );
}
