/**
 * Arkadia One application shell.
 *
 * Identity and project context are the canonical providers. The shell only
 * chooses what to render: a sign-in threshold when no verified identity
 * exists, a real project/workspace selection when one does, and the mission
 * panel with an explicit blocked explanation whenever the binding is missing.
 */
import { useState, type FormEvent } from "react";
import { useAuth, useProjectContext } from "./canonical";
import { MissionPanel } from "./components/MissionPanel";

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

      {error ? <p className="error" data-testid="signin-error">{error}</p> : null}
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
    activeProject,
    selectProject,
  } = useProjectContext();

  return (
    <section className="panel" data-testid="project-selection">
      <div className="panel-head">
        <div>
          <p className="eyebrow">Project and workspace binding</p>
          <h2>Select an existing project</h2>
        </div>
        <span className="muted">{projectCount} project(s) reported</span>
      </div>

      {projects.state === "loading" ? <p className="muted" data-testid="projects-loading">Loading projects from the canonical contract…</p> : null}
      {projects.state === "auth-required" ? (
        <p className="blocked" data-testid="projects-auth-required">The backend did not accept this session. Sign in again.</p>
      ) : null}
      {projects.state === "forbidden" ? (
        <p className="blocked" data-testid="projects-forbidden">This identity is not authorized to read projects.</p>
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

      {projects.state === "ready" && projectRows.length === 0 ? (
        <p className="blocked" data-testid="projects-empty">
          This identity owns no projects. Create a real project in SolSpire first; Arkadia One does
          not fabricate one.
        </p>
      ) : null}

      {projectRows.length > 0 ? (
        <ul className="projects" data-testid="project-list">
          {projectRows.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                className={row.id === activeProjectId ? "project active" : "project"}
                onClick={() => selectProject(row.id)}
                data-testid={`project-row-${row.id}`}
              >
                <span>{row.name}</span>
                <code>{row.id}</code>
                <span className="muted">{row.status}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}

      <div className="binding" data-testid="workspace-state">
        {workspace.state === "loading" ? <p className="muted">Reading the canonical workspace…</p> : null}
        {workspace.state === "ready" && workspaceRef ? (
          <p>
            Canonical workspace <code>{workspaceRef.id}</code> ({workspaceRef.displayName} ·{" "}
            {workspaceRef.workspaceType}).
          </p>
        ) : null}
        {workspace.state === "ready" && !workspaceRef ? (
          <p className="blocked">The canonical workspace response did not include a workspace id. Mission creation is blocked.</p>
        ) : null}
        {workspace.state === "auth-required" ? <p className="blocked">The workspace read was refused as unauthenticated.</p> : null}
        {workspace.state === "unavailable" ? (
          <p className="blocked">The canonical workspace is unavailable. Mission creation is blocked rather than claiming a binding.</p>
        ) : null}
        {workspace.state === "forbidden" ? <p className="blocked">This identity is not authorized to read the canonical workspace.</p> : null}
      </div>

      {activeProject ? (
        <p className="muted" data-testid="active-project">
          Active project: <code>{activeProject.id}</code> — {activeProject.name}
        </p>
      ) : (
        <p className="blocked" data-testid="no-active-project">
          No project is selected. A mission cannot be created without a project and canonical
          workspace binding.
        </p>
      )}
    </section>
  );
}

export function ArkadiaOneApp() {
  const { user, loading, identityState, identityError, isAuthenticated, signOutNow, testIdentity } = useAuth();
  const { activeProject, workspaceRef } = useProjectContext();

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
        </div>
        <div className="identity">
          <span data-testid="signed-in-identity">{user.displayName ?? user.email ?? user.uid}</span>
          <code>{user.uid}</code>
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
      <MissionPanel uid={user.uid} project={activeProject} workspace={workspaceRef} />
    </main>
  );
}
