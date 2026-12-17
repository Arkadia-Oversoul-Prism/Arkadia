/**
 * Arkadia One application shell.
 *
 * Identity and project context are the canonical providers. The shell chooses
 * what to render: a sign-in threshold when no verified identity exists, and the
 * unified conversational workspace when one does.
 *
 * The workspace keeps the existing project-to-evidence MVP intact: Missions is
 * the same `MissionPanel` that shipped in the MVP, mounted once inside the
 * selected project's console. Conversation is the default landing surface, and
 * project tools live in the project console rather than in the global rail.
 */
import { useState, type FormEvent } from "react";
import { useAuth, useProjectContext } from "./canonical";
import { ProjectRail } from "./components/project/ProjectRail";
import { ConversationCanvas } from "./components/conversation/ConversationCanvas";
import { ProjectWorkspace } from "./components/project/ProjectWorkspace";
import { Inspector } from "./components/workspace/Inspector";
import { LeftRail } from "./components/workspace/LeftRail";
import { MobileTabBar } from "./components/workspace/MobileTabBar";
import { WorkspaceShell } from "./components/workspace/WorkspaceShell";
import { useWorkspace } from "./lib/useWorkspace";
import type { ProjectTab, WorkspaceView } from "./lib/workspaceView";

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
  const { user, testIdentity, signOutNow, isAuthenticated } = useAuth();
  const { activeProject, workspaceRef, projectRows, selectProject } = useProjectContext();
  const workspace = useWorkspace();
  const [view, setView] = useState<WorkspaceView>("conversation");
  const [projectTab, setProjectTab] = useState<ProjectTab>("overview");

  const userLabel = user?.displayName ?? user?.email ?? "Authenticated account";
  const projectName = workspace.projectName;

  const openProject = () => {
    setView("project");
  };

  return (
    <div className="workspace-root" data-testid="arkadia-one-shell">
      <WorkspaceShell
        header={
          <header className="workspace-topbar">
            <div className="workspace-topbar-title">
              <p className="eyebrow">Arkadia One · authenticated</p>
              <h1>{view === "project" ? projectName ?? "Project workspace" : "Arkana"}</h1>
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
            projects={<ProjectRail />}
            projectName={projectName}
            hasActiveProject={Boolean(workspace.projectId)}
            onOpenProject={openProject}
            onSignOut={() => void signOutNow()}
          />
        }
        canvas={
          <>
            <div
              className="view-stack"
              hidden={view !== "conversation"}
              data-testid="conversation-view"
            >
              <ConversationCanvas workspace={workspace} />
            </div>
            <div
              className="view-stack"
              hidden={view !== "project"}
              data-testid="project-view"
            >
              <ProjectWorkspace
                projectId={workspace.projectId}
                projectName={projectName}
                projectStatus={activeProject?.status ?? null}
                project={activeProject}
                workspaceRef={workspaceRef}
                uid={user?.uid ?? ""}
                projects={projectRows}
                onSelectProject={selectProject}
                tab={projectTab}
                onTab={setProjectTab}
                workspace={workspace}
                isAuthenticated={isAuthenticated}
              />
            </div>
          </>
        }
        inspector={
          <Inspector
            workspace={workspace}
            isAuthenticated={isAuthenticated}
            onOpenProject={(tab) => {
              if (tab) setProjectTab(tab);
              setView("project");
            }}
          />
        }
        mobileNav={({ openNav, openInspector, navOpen, inspectorOpen }) => (
          <MobileTabBar
            view={view}
            onView={setView}
            destinations={[
              { id: "conversation", label: "Arkana" },
              { id: "project", label: "Project", detail: projectName ?? undefined },
            ]}
            openNav={openNav}
            openInspector={openInspector}
            navOpen={navOpen}
            inspectorOpen={inspectorOpen}
            projectAvailable={Boolean(workspace.projectId)}
          />
        )}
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
