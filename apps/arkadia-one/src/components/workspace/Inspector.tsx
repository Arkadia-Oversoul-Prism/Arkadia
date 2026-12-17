/**
 * The context inspector.
 *
 * Eight collapsible sections over live canonical reads: project identity, the
 * current conversation, the current work, workspace activity, engineering,
 * knowledge, authority and evidence. Every value is a real read; a read that
 * has not settled, or that the backend refused, renders as `Unavailable` rather
 * than as an empty success.
 */
import type { ReactNode } from "react";
import { useProjectContext, useHydration, endpoints } from "../../canonical";
import type { WorkspaceState } from "../../lib/useWorkspace";
import type { ProjectTab } from "../../lib/workspaceView";
import {
  loadCanvas,
  loadKnowledgeStatus,
  loadRepositoryObservation,
  type CanvasRead,
  type KnowledgeStatus,
} from "../../lib/capabilities";
import type { RepositoryObservation } from "../../lib/missionApi";
import {
  EXECUTION_BOUNDARY_NOTE,
  EXECUTION_CAPABILITIES,
  statusFromReadState,
  statusFromSessionState,
  statusTone,
  type WorkspaceStatus,
} from "../../lib/status";

function Value({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <span className="inspector-value" data-testid={testId}>
      {children}
    </span>
  );
}

function Unavailable({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <span className="inspector-unavailable" data-testid={testId}>
      {children}
    </span>
  );
}

function Status({ status, testId }: { status: WorkspaceStatus; testId?: string }) {
  return (
    <span className={`status-pill tone-${statusTone(status)}`} data-testid={testId}>
      {status}
    </span>
  );
}

function latestSession(canvas: CanvasRead | null) {
  if (!canvas || canvas.lab.sessions.length === 0) return null;
  return [...canvas.lab.sessions].sort((a, b) => (b.updatedAt ?? "").localeCompare(a.updatedAt ?? ""))[0];
}

function relativeTime(value: number): string {
  if (!value) return "time not reported";
  const diff = Date.now() - value;
  if (diff < 60_000) return "just now";
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)}m ago`;
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)}h ago`;
  return `${Math.floor(diff / 86_400_000)}d ago`;
}

function Group({
  title,
  status,
  defaultOpen = true,
  children,
}: {
  title: string;
  status?: WorkspaceStatus;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  return (
    <details className="inspector-section" open={defaultOpen}>
      <summary className="inspector-label">
        <span>{title}</span>
        {status ? <span className={`status-dot tone-${statusTone(status)}`} aria-label={status} /> : null}
      </summary>
      <div className="inspector-group-body">{children}</div>
    </details>
  );
}

export function Inspector({
  workspace,
  isAuthenticated,
  onOpenProject,
}: {
  workspace: WorkspaceState;
  isAuthenticated: boolean;
  onOpenProject: (tab?: ProjectTab) => void;
}) {
  const { activeProject, workspaceRef } = useProjectContext();
  const projectId = workspace.projectId;

  const canvas = useHydration<CanvasRead>(endpoints.canvas, () => loadCanvas(projectId), [projectId], isAuthenticated);
  const repository = useHydration<RepositoryObservation>(
    endpoints.labRepository,
    () => loadRepositoryObservation(),
    [projectId],
    isAuthenticated,
  );
  const knowledge = useHydration<KnowledgeStatus>(
    endpoints.knowledgeStatus,
    () => loadKnowledgeStatus(),
    [projectId],
    isAuthenticated,
  );

  const session = latestSession(canvas.data);
  const sessionStatus = session ? statusFromSessionState(session.state) : "Unavailable";
  const lastUser = [...workspace.messages].reverse().find((turn) => turn.role === "user");
  const assistantTurns = workspace.messages.filter((turn) => turn.role === "assistant").length;
  const newestConversation = [...workspace.conversations].sort((a, b) => b.updatedAt - a.updatedAt)[0];
  const runningSessions =
    canvas.data?.lab.sessions.filter((row) =>
      ["RUNNING", "QUEUED", "AUTHORIZED", "EXECUTING"].includes(row.state),
    ).length ?? 0;

  return (
    <div className="inspector" data-testid="inspector">
      <Group title="Project identity" status={activeProject ? "Ready" : "Unavailable"}>
        <div className="inspector-section">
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
            <Unavailable testId="inspector-project">
              No project selected. Conversations are general until a project is chosen.
            </Unavailable>
          )}
          <div className="inspector-actions">
            <button type="button" className="ghost" onClick={() => onOpenProject("overview")} data-testid="inspector-open-project">
              Project console
            </button>
          </div>
        </div>
      </Group>

      <Group title="Current conversation" status={workspace.state === "ready" ? "Ready" : statusFromReadState(workspace.state)}>
        <div className="inspector-section" data-testid="inspector-conversation">
          <Value testId="inspector-conversation-title">{workspace.conversation?.title ?? "New conversation"}</Value>
          <p className="inspector-detail">
            {workspace.projectId ? `Project-scoped · ${workspace.projectName ?? workspace.projectId}` : "General conversation"}
          </p>
          <p className="inspector-detail">
            {workspace.messages.length} turn(s) · {assistantTurns} Arkana repl{assistantTurns === 1 ? "y" : "ies"}
          </p>
          {workspace.conversation?.updatedAt ? (
            <p className="inspector-detail">Updated {relativeTime(workspace.conversation.updatedAt)}</p>
          ) : (
            <Unavailable>This conversation has no stored update time yet.</Unavailable>
          )}
        </div>
      </Group>

      <Group title="Current work" status={workspace.sending ? "Running" : "Ready"}>
        <div className="inspector-section">
          {lastUser ? (
            <p className="inspector-value" data-testid="inspector-task">
              {lastUser.content.slice(0, 160)}
            </p>
          ) : (
            <Unavailable testId="inspector-task">No task in this conversation.</Unavailable>
          )}
          <p className="inspector-detail" data-testid="inspector-activity">
            {workspace.sending ? `Arkana is working · ${workspace.activity}` : workspace.activity}
          </p>
          {workspace.error ? <p className="inspector-detail error">{workspace.error}</p> : null}
        </div>
      </Group>

      <Group title="Workspace activity" defaultOpen={false}>
        <div className="inspector-section" data-testid="inspector-workspace-activity">
          <ul className="inspector-list">
            <li>
              <span>Conversations loaded</span> <Value>{workspace.conversations.length}</Value>
            </li>
            <li>
              <span>Running Lab sessions</span>{" "}
              {canvas.state === "ready" ? <Value>{runningSessions}</Value> : <Unavailable>unavailable</Unavailable>}
            </li>
            <li>
              <span>Weaver runs</span>{" "}
              {canvas.state === "ready" && canvas.data ? (
                <Value>{canvas.data.weaver.runs}</Value>
              ) : (
                <Unavailable>unavailable</Unavailable>
              )}
            </li>
          </ul>
          {newestConversation ? (
            <p className="inspector-detail">
              Newest conversation: {newestConversation.title} · {relativeTime(newestConversation.updatedAt)}
            </p>
          ) : (
            <Unavailable>No conversation is recorded for this identity yet.</Unavailable>
          )}
          {workspace.knowledgeNote ? (
            <p className="inspector-detail" data-testid="inspector-knowledge-note">
              {workspace.knowledgeNote}
            </p>
          ) : null}
        </div>
      </Group>

      <Group title="Engineering" status={session ? sessionStatus : statusFromReadState(repository.state)}>
        <div className="inspector-section">
          <p className="inspector-label">Repository and branch</p>
          {repository.state === "ready" && repository.data ? (
            <div data-testid="inspector-repository">
              <Value>{repository.data.repository.branch ?? "branch not reported"}</Value>
              <p className="inspector-detail">
                <code>
                  {repository.data.repository.short_head ?? repository.data.repository.head ?? "head unknown"}
                </code>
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
          <p className="inspector-label">Lab session</p>
          {session ? (
            <div data-testid="inspector-mission">
              <Status status={sessionStatus} />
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
          <div className="inspector-actions">
            <button type="button" className="ghost" onClick={() => onOpenProject("engineering")} data-testid="inspector-open-engineering">
              Engineering Lab
            </button>
          </div>
        </div>
      </Group>

      <Group title="Knowledge" status={statusFromReadState(knowledge.state)} defaultOpen={false}>
        <div className="inspector-section" data-testid="inspector-knowledge">
          {knowledge.state === "ready" && knowledge.data ? (
            <ul className="inspector-list">
              <li>
                <span>Notes</span> <Value>{knowledge.data.notes}</Value>
              </li>
              <li>
                <span>Projects</span> <Value>{knowledge.data.projects}</Value>
              </li>
              <li>
                <span>Edges</span> <Value>{knowledge.data.edges}</Value>
              </li>
            </ul>
          ) : knowledge.state === "loading" || knowledge.state === "idle" ? (
            <p className="inspector-detail">Reading the Knowledge OS status…</p>
          ) : (
            <Unavailable>Knowledge OS status unavailable ({knowledge.state}).</Unavailable>
          )}
          {workspace.knowledgeNote ? (
            <p className="inspector-detail">{workspace.knowledgeNote}</p>
          ) : (
            <p className="inspector-detail">No ingestion report for the current conversation.</p>
          )}
          <div className="inspector-actions">
            <button type="button" className="ghost" onClick={() => onOpenProject("knowledge")} data-testid="inspector-open-knowledge">
              Search knowledge
            </button>
          </div>
        </div>
      </Group>

      <Group title="Authority" status={session?.authorizationRef ? "Verified" : "Awaiting approval"} defaultOpen={false}>
        <div className="inspector-section" data-testid="inspector-authority">
          {session?.authorizationRef ? (
            <Value testId="inspector-authorization">{session.authorizationRef}</Value>
          ) : (
            <Unavailable testId="inspector-authorization">No human authorization recorded.</Unavailable>
          )}
          <p className="inspector-detail">Capabilities: {EXECUTION_CAPABILITIES.join(" · ")}</p>
          <p className="inspector-detail">{EXECUTION_BOUNDARY_NOTE}</p>
          <div className="inspector-actions">
            <button type="button" className="ghost" onClick={() => onOpenProject("missions")} data-testid="inspector-open-missions">
              Missions
            </button>
          </div>
        </div>
      </Group>

      <Group title="Evidence" status={session ? sessionStatus : "Unavailable"} defaultOpen={false}>
        <div className="inspector-section" data-testid="inspector-evidence">
          {session ? (
            <ul className="inspector-list">
              <li>
                <span>Session</span> <Value>{session.sessionId}</Value>
              </li>
              <li>
                <span>Authorization</span>{" "}
                {session.authorizationRef ? (
                  <Value>{session.authorizationRef}</Value>
                ) : (
                  <Unavailable>none</Unavailable>
                )}
              </li>
              <li>
                <span>Weaver blocked / failed</span>{" "}
                {canvas.data ? (
                  <Value>
                    {canvas.data.weaver.blocked} / {canvas.data.weaver.failed}
                  </Value>
                ) : (
                  <Unavailable>unavailable</Unavailable>
                )}
              </li>
            </ul>
          ) : (
            <Unavailable>
              No evidence is recorded for this project yet. Evidence is written server-side by a
              bounded run; this surface never synthesises it.
            </Unavailable>
          )}
          <div className="inspector-actions">
            <button type="button" className="ghost" onClick={() => onOpenProject("activity")} data-testid="inspector-open-activity">
              Activity & evidence
            </button>
          </div>
        </div>
      </Group>
    </div>
  );
}
