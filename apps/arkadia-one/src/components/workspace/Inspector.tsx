/**
 * The contextual inspector.
 *
 * It reports live state about the work in front of the user — project, task,
 * repository, capability context, agent activity, mission lifecycle,
 * authorization and evidence. Every value is a real read; a read that has not
 * settled, or that the backend refused, is shown as unavailable rather than as
 * an empty success.
 *
 * Sections are grouped and collapsible so the inspector prioritises the current
 * work instead of presenting one long diagnostic column.
 */
import type { ReactNode } from "react";
import { useProjectContext, useHydration, endpoints } from "../../canonical";
import type { CapabilityId } from "./LeftRail";
import type { WorkspaceState } from "../../lib/useWorkspace";
import { loadCanvas, loadRepositoryObservation, type CanvasRead } from "../../lib/capabilities";
import type { RepositoryObservation } from "../../lib/missionApi";

function Value({ children }: { children: ReactNode }) {
  return <span className="inspector-value">{children}</span>;
}

function Unavailable({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <span className="inspector-unavailable" data-testid={testId}>
      {children}
    </span>
  );
}

function latestSession(canvas: CanvasRead | null) {
  if (!canvas || canvas.lab.sessions.length === 0) return null;
  return [...canvas.lab.sessions].sort((a, b) => (b.updatedAt ?? "").localeCompare(a.updatedAt ?? ""))[0];
}

function Group({
  title,
  defaultOpen = true,
  children,
}: {
  title: string;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  return (
    <details className="inspector-section" open={defaultOpen}>
      <summary className="inspector-label">{title}</summary>
      <div className="inspector-group-body">{children}</div>
    </details>
  );
}

export function Inspector({
  workspace,
  isAuthenticated,
  onCapability,
}: {
  workspace: WorkspaceState;
  isAuthenticated: boolean;
  onCapability: (capability: CapabilityId) => void;
}) {
  const { activeProject, workspaceRef } = useProjectContext();
  const projectId = workspace.projectId;
  const canvasPath =
    projectId && /^\d+$/.test(projectId)
      ? `${endpoints.canvas}?project_id=${encodeURIComponent(projectId)}`
      : endpoints.canvas;

  const canvas = useHydration<CanvasRead>(
    canvasPath,
    () => loadCanvas(projectId),
    [projectId],
    isAuthenticated,
  );
  const repository = useHydration<RepositoryObservation>(
    endpoints.labRepository,
    () => loadRepositoryObservation(),
    [projectId],
    isAuthenticated,
  );

  const session = latestSession(canvas.data);
  const lastUser = [...workspace.messages].reverse().find((turn) => turn.role === "user");
  const runningSessions =
    canvas.data?.lab.sessions.filter((row) => ["RUNNING", "QUEUED", "AUTHORIZED", "EXECUTING"].includes(row.state))
      .length ?? 0;

  return (
    <div className="inspector" data-testid="inspector">
      <Group title="Scope">
        <div className="inspector-section">
          <p className="inspector-label">Active project</p>
          {activeProject ? (
            <div data-testid="inspector-project">
              <Value>{activeProject.name || activeProject.id}</Value>
              <p className="inspector-detail">
                <code>{activeProject.id}</code> · {activeProject.status}
              </p>
              {workspaceRef ? (
                <p className="inspector-detail">
                  Workspace <code>{workspaceRef.id}</code> · {workspaceRef.workspaceType}
                </p>
              ) : (
                <Unavailable>The canonical workspace is not readable.</Unavailable>
              )}
            </div>
          ) : (
            <Unavailable testId="inspector-project">No project selected.</Unavailable>
          )}
        </div>

        <div className="inspector-section">
          <p className="inspector-label">Current task</p>
          {lastUser ? (
            <p className="inspector-value" data-testid="inspector-task">
              {lastUser.content.slice(0, 160)}
            </p>
          ) : (
            <Unavailable testId="inspector-task">No task in this conversation.</Unavailable>
          )}
          <p className="inspector-detail">
            {workspace.sending ? "Arkana is working…" : workspace.activity}
          </p>
        </div>
      </Group>

      <Group title="Execution">
        <div className="inspector-section">
          <p className="inspector-label">Repository and branch</p>
          {repository.state === "ready" && repository.data ? (
            <div data-testid="inspector-repository">
              <Value>{repository.data.repository.branch ?? "branch not reported"}</Value>
              <p className="inspector-detail">
                <code>{repository.data.repository.short_head ?? repository.data.repository.head ?? "head unknown"}</code>
                {repository.data.repository.clean === true
                  ? " · clean"
                  : repository.data.repository.clean === false
                    ? " · changes present"
                    : ""}
              </p>
            </div>
          ) : repository.state === "loading" || repository.state === "idle" ? (
            <p className="inspector-detail">Reading the repository…</p>
          ) : (
            <Unavailable testId="inspector-repository">
              Repository observation unavailable ({repository.state}).
            </Unavailable>
          )}
        </div>

        <div className="inspector-section">
          <p className="inspector-label">Mission lifecycle</p>
          {session ? (
            <div data-testid="inspector-mission">
              <Value>{session.state}</Value>
              <p className="inspector-detail">
                <code>{session.sessionId}</code>
              </p>
              {session.objective ? <p className="inspector-detail">{session.objective}</p> : null}
            </div>
          ) : (
            <Unavailable testId="inspector-mission">
              No Engineering Lab session is recorded. Selecting a project does not create one.
            </Unavailable>
          )}
        </div>

        <div className="inspector-section">
          <p className="inspector-label">Authorization</p>
          {session?.authorizationRef ? (
            <Value data-testid="inspector-authorization">{session.authorizationRef}</Value>
          ) : (
            <Unavailable testId="inspector-authorization">No human authorization recorded.</Unavailable>
          )}
        </div>
      </Group>

      <Group title="Capabilities" defaultOpen={false}>
        <div className="inspector-section">
          <p className="inspector-label">Capability context</p>
          {canvas.state === "ready" && canvas.data ? (
            <ul className="inspector-list" data-testid="inspector-capabilities">
              <li>
                <span>Engineering sessions</span> <Value>{canvas.data.lab.sessions.length}</Value>
              </li>
              <li>
                <span>Weaver runs</span> <Value>{canvas.data.weaver.runs}</Value>
              </li>
              <li>
                <span>Arkana threads</span> <Value>{canvas.data.arkana.threadCount}</Value>
              </li>
            </ul>
          ) : canvas.state === "loading" || canvas.state === "idle" ? (
            <p className="inspector-detail">Reading the unified canvas…</p>
          ) : (
            <Unavailable testId="inspector-capabilities">
              Capability context unavailable ({canvas.state}).
            </Unavailable>
          )}
          <div className="inspector-actions">
            <button type="button" className="ghost" onClick={() => onCapability("knowledge")} data-testid="inspector-open-knowledge">
              Knowledge
            </button>
            <button type="button" className="ghost" onClick={() => onCapability("engineering")} data-testid="inspector-open-engineering">
              Lab
            </button>
            <button type="button" className="ghost" onClick={() => onCapability("weaver")} data-testid="inspector-open-weaver">
              Weaver
            </button>
            <button type="button" className="ghost" onClick={() => onCapability("solspire")} data-testid="inspector-open-solspire">
              SolSpire
            </button>
          </div>
        </div>

        <div className="inspector-section">
          <p className="inspector-label">Agent activity</p>
          {canvas.state === "ready" && canvas.data ? (
            <ul className="inspector-list" data-testid="inspector-agents">
              <li>
                <span>Running sessions</span> <Value>{runningSessions}</Value>
              </li>
              <li>
                <span>Registered agents</span> <Value>{canvas.data.lab.agents}</Value>
              </li>
              <li>
                <span>Automations</span> <Value>{canvas.data.lab.automations}</Value>
              </li>
            </ul>
          ) : (
            <Unavailable>Agent activity unavailable.</Unavailable>
          )}
        </div>
      </Group>

      <Group title="Evidence" defaultOpen={false}>
        <div className="inspector-section">
          <p className="inspector-label">Evidence and verification</p>
          <div data-testid="inspector-evidence">
            {workspace.knowledgeNote ? <p className="inspector-detail">{workspace.knowledgeNote}</p> : null}
            {canvas.data ? (
              <p className="inspector-detail">
                Weaver: {canvas.data.weaver.blocked} blocked · {canvas.data.weaver.failed} failed ·{" "}
                {canvas.data.weaver.pollMode ?? "n/a"} mode
              </p>
            ) : null}
            {!workspace.knowledgeNote && !canvas.data ? (
              <Unavailable>No evidence has been recorded for this conversation yet.</Unavailable>
            ) : null}
          </div>
        </div>
      </Group>
    </div>
  );
}
