/**
 * Arkadia One application shell.
 *
 * Identity and project context are the canonical providers. The shell chooses
 * what to render: a sign-in threshold when no verified identity exists, and the
 * unified conversational workspace when one does.
 *
 * The workspace keeps the existing project-to-evidence MVP intact. The Mission
 * view is the same `MissionPanel` that shipped in the MVP, mounted once and
 * shown when the rail selects it. Conversation is the default landing surface.
 */
import { useState, type FormEvent } from "react";
import { useAuth, useProjectContext } from "./canonical";
import { MissionPanel } from "./components/MissionPanel";
import { ProjectSelection } from "./components/ProjectSelection";
import { ConversationCanvas } from "./components/conversation/ConversationCanvas";
import { FilesWorkspace } from "./components/files/FilesWorkspace";
import { CapabilitiesPanel } from "./components/capabilities/CapabilitiesPanel";
import { Inspector } from "./components/workspace/Inspector";
import { LeftRail, type CapabilityId, type WorkspaceView } from "./components/workspace/LeftRail";

import { WorkspaceShell } from "./components/workspace/WorkspaceShell";

type SolSpireView = "overview" | "files" | "mission";
import { useWorkspace } from "./lib/useWorkspace";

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
        Sign in with the canonical Firebase identity. There is no development authentication bypass in a production
        build, and protected mission operations are not reachable before the backend verifies the bearer token.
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

function AuthenticatedWorkspace() {
  const { user, testIdentity, signOutNow } = useAuth();
  const { activeProject, workspaceRef, projectRows, selectProject } = useProjectContext();
  const workspace = useWorkspace();
  const [view, setView] = useState<WorkspaceView>("conversation");
  const [solspireView, setSolspireView] = useState<SolSpireView>("overview");
  const [capability, setCapability] = useState<CapabilityId | null>(null);

  const userLabel = user?.displayName ?? user?.email ?? "Authenticated account";

  return (
    <div className="workspace-root" data-testid="arkadia-one-shell">
      <WorkspaceShell
        header={
          <header className="workspace-topbar">
            <div>
              <p className="eyebrow">Arkadia One · authenticated</p>
              <h1>Unified workspace</h1>
            </div>
            <div className="identity">
              <span data-testid="signed-in-identity">{userLabel}</span>
              <details className="technical identity-details" data-testid="identity-technical">
                <summary>Account details</summary>
                <dl>
                  <div>
                    <dt>Account id</dt>
                    <dd>
                      <code data-testid="account-uid">{user?.uid}</code>
                    </dd>
                  </div>
                </dl>
              </details>
            </div>
          </header>
        }
        rail={
          <LeftRail
            userLabel={userLabel}
            testIdentity={testIdentity}
            view={view}
            onView={setView}
            workspace={workspace}
            projects={<ProjectSelection />}
            onCapability={(next) => setCapability(next)}
            onSignOut={() => void signOutNow()}
          />
        }
        canvas={
          <>
            <div className="view-stack" hidden={view !== "conversation"} data-testid="conversation-view">
              <ConversationCanvas workspace={workspace} />
            </div>
            <section className="solspire-workspace" hidden={view !== "solspire"} data-testid="solspire-view">
              <nav className="solspire-subnav" aria-label="SolSpire workspace">
                <button type="button" className={solspireView === "overview" ? "is-active" : ""} onClick={() => setSolspireView("overview")}>Overview</button>
                <button type="button" className={solspireView === "files" ? "is-active" : ""} onClick={() => setSolspireView("files")}>Files</button>
                <button type="button" className={solspireView === "mission" ? "is-active" : ""} onClick={() => setSolspireView("mission")}>Mission</button>
              </nav>
              <div className="solspire-module" hidden={solspireView !== "overview"}>
                <section className="solspire-overview">
                  <p className="eyebrow">Project console</p>
                  <h2>{workspace.projectName || "Select a project"}</h2>
                  <p className="muted">One project workspace for its files, mission execution, knowledge and operational context.</p>
                  <div className="solspire-overview-actions">
                    <button type="button" onClick={() => setSolspireView("files")}>Open files</button>
                    <button type="button" className="ghost" onClick={() => setSolspireView("mission")}>Open mission</button>
                  </div>
                  <p className="solspire-project-ref">{workspace.projectId ? `Project · ${workspace.projectId}` : "Choose a project to begin."}</p>
                </section>
              </div>
              <div className="solspire-module" hidden={solspireView !== "files"}>
                <FilesWorkspace projectId={workspace.projectId} projectName={workspace.projectName ?? ""} />
              </div>
              <div className="solspire-module" hidden={solspireView !== "mission"}>
                <MissionPanel uid={user?.uid ?? ""} project={activeProject} workspace={workspaceRef} projects={projectRows} onSelectProject={selectProject} />
              </div>
            </section>
            {capability ? (
              <CapabilitiesPanel
                capability={capability}
                projectId={workspace.projectId}
                projectName={workspace.projectName}
                onChange={setCapability}
                onClose={() => setCapability(null)}
              />
            ) : null}
          </>
        }
        inspector={
          <Inspector workspace={workspace} isAuthenticated={Boolean(user)} onCapability={(next) => setCapability(next)} />
        }
      />
    </div>
  );
}

export function ArkadiaOneApp() {
  const { user, loading, identityState, identityError, isAuthenticated } = useAuth();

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

  return <AuthenticatedWorkspace />;
}
