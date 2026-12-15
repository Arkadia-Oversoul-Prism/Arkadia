/**
 * Arkadia One application shell.
 *
 * Identity and project context are the canonical providers. The shell only
 * chooses what to render: a sign-in threshold when no verified identity
 * exists, a real project/workspace selection when one does, and the mission
 * panel with an explicit blocked explanation whenever the binding is missing.
 */
import { useMemo, useState, type FormEvent } from "react";
import { useAuth, useProjectContext } from "./canonical";
import { MissionPanel } from "./components/MissionPanel";
import {
  UNREPORTED_STATUS_LABEL,
  buildProjectCards,
} from "./lib/projectPresentation";

function SignIn() {
  const { signIn, identityError, identityState, firebaseConfigured } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel auth" data-testid="auth-threshold">
      <p className="eyebrow">Authenticated access</p>
      <h1>Arkadia One</h1>
      <p className="muted">
        Sign in with the canonical Firebase identity. There is no development authentication bypass
        in a production build, and protected mission operations are not reachable before the backend
        verifies the bearer token.
      </p>

      {!firebaseConfigured || identityState === "unconfigured" ? (
        <p className="blocked" data-testid="auth-unconfigured">
          Authentication is not configured on this deployment. No development bypass is available.
        </p>
      ) : null}

      {identityError ? (
        <p className="error" data-testid="auth-error">
          {identityError}
        </p>
      ) : null}

      <form onSubmit={onSubmit} className="stack">
        <label>
          <span className="eyebrow">Email</span>
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
            data-testid="signin-email"
          />
        </label>
        <label>
          <span className="eyebrow">Password</span>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            data-testid="signin-password"
          />
        </label>
        <button type="submit" disabled={busy || !firebaseConfigured} data-testid="signin-submit">
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>

      {error ? (
        <p className="error" data-testid="signin-error">
          {error}
        </p>
      ) : null}
    </section>
  );
}

function ProjectSelection() {
  const {
    projects,
    projectRows,
    projectCount,
    workspace,
    workspaceRef,
    activeProjectId,
    selectProject,
  } = useProjectContext();

  const cards = useMemo(() => buildProjectCards(projectRows), [projectRows]);
  const activeCard = cards.find((card) => card.project.id === activeProjectId) ?? null;
  const workspaceReady = workspace.state === "ready" && workspaceRef !== null;

  return (
    <section
      className="panel project-panel"
      data-testid="project-selection"
      aria-labelledby="project-selection-title"
    >
      <div className="panel-head">
        <div>
          <p className="eyebrow">Step 1 · Project and workspace</p>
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
        <p className="blocked" data-testid="projects-empty">
          This identity owns no projects. Create a real project in SolSpire first; Arkadia One does
          not fabricate one.
        </p>
      ) : null}

      {cards.length > 0 ? (
        <ul className="projects" data-testid="project-list">
          {cards.map((card) => {
            const selected = card.project.id === activeProjectId;
            return (
              <li
                key={card.project.id}
                className={selected ? "project-card selected" : "project-card"}
              >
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
                  {card.description ? (
                    <span className="project-description">{card.description}</span>
                  ) : null}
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
          {workspace.state === "loading" ? (
            <span className="muted">Reading the canonical workspace…</span>
          ) : null}
          {workspaceReady && workspaceRef ? (
            <span data-testid="workspace-binding">
              {workspaceRef.displayName} <code>{workspaceRef.id}</code> ·{" "}
              {workspaceRef.workspaceType}
            </span>
          ) : null}
          {workspace.state === "ready" && !workspaceRef ? (
            <span className="blocked">
              The canonical workspace response did not include a workspace id. Mission creation is
              blocked.
            </span>
          ) : null}
          {workspace.state === "auth-required" ? (
            <span className="blocked">The workspace read was refused as unauthenticated.</span>
          ) : null}
          {workspace.state === "unavailable" ? (
            <span className="blocked">
              The canonical workspace is unavailable. Mission creation is blocked rather than
              claiming a binding.
            </span>
          ) : null}
          {workspace.state === "forbidden" ? (
            <span className="blocked">
              This identity is not authorized to read the canonical workspace.
            </span>
          ) : null}
        </div>
      </div>

      {!activeCard ? (
        <p className="blocked" data-testid="no-active-project-note">
          No project is selected. A mission cannot be created without a project and canonical
          workspace binding.
        </p>
      ) : null}

      <p className="muted technical-note">
        Selecting a project grants nothing. Full project ids appear only under technical details;
        the short identifier is stable and disambiguates duplicate names.
      </p>
    </section>
  );
}

export function ArkadiaOneApp() {
  const { user, loading, identityState, identityError, isAuthenticated, signOutNow, testIdentity } =
    useAuth();
  const { activeProject, workspaceRef, projectRows, selectProject } = useProjectContext();

  if (loading || identityState === "loading") {
    return (
      <main className="app">
        <section className="panel" data-testid="auth-loading">
          <p className="eyebrow">Arkadia One</p>
          <p>Resolving the verified identity…</p>
        </section>
      </main>
    );
  }

  if (!isAuthenticated || !user) {
    return (
      <main className="app" data-testid="arkadia-one-shell">
        <SignIn />
        {identityError ? <p className="muted">{identityError}</p> : null}
      </main>
    );
  }

  return (
    <main className="app" data-testid="arkadia-one-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Arkadia One · authenticated</p>
          <h1>Project-to-evidence mission</h1>
          <p className="muted topbar-subtitle">
            Select a project, define a bounded read-only mission, authorize it explicitly, then
            inspect only what the server records.
          </p>
        </div>
        <div className="identity">
          <span data-testid="signed-in-identity">
            {user.displayName ?? user.email ?? "Authenticated account"}
          </span>
          <details className="technical identity-details" data-testid="identity-technical">
            <summary>Account details</summary>
            <dl>
              <div>
                <dt>Account id</dt>
                <dd>
                  <code data-testid="account-uid">{user.uid}</code>
                </dd>
              </div>
            </dl>
          </details>
          {testIdentity ? (
            <span className="blocked" data-testid="test-identity-banner">
              Disposable test identity (dev-mode) — not production authentication.
            </span>
          ) : null}
          <button type="button" className="ghost" onClick={() => void signOutNow()} data-testid="sign-out">
            Sign out
          </button>
        </div>
      </header>

      <ProjectSelection />
      <MissionPanel
        uid={user.uid}
        project={activeProject}
        workspace={workspaceRef}
        projects={projectRows}
        onSelectProject={selectProject}
      />
    </main>
  );
}
