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
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { apiRequest, solspireProjectFiles, useAuth, useProjectContext } from "./canonical";
import { ProjectRail } from "./components/project/ProjectRail";
import { ConversationCanvas } from "./components/conversation/ConversationCanvas";
import { ProjectWorkspace } from "./components/project/ProjectWorkspace";
import { Inspector } from "./components/workspace/Inspector";
import { LeftRail } from "./components/workspace/LeftRail";
import { MobileTabBar } from "./components/workspace/MobileTabBar";
import { WorkspaceShell } from "./components/workspace/WorkspaceShell";
import { IconRail, type RailSection } from "./components/workspace/IconRail";
import { CommandPalette, type PaletteItem } from "./components/workspace/CommandPalette";
import { KnowledgeLens, EngineeringLens, WeaverLens } from "./components/capabilities/CapabilityLenses";
import { BrandMark } from "./components/ui/BrandMark";
import { Icon } from "./components/ui/Icon";
import { useWorkspace } from "./lib/useWorkspace";
import { parseArtifacts } from "./lib/artifacts";
import type { ProjectTab, WorkspaceView } from "./lib/workspaceView";

function SignIn() {
  const { signIn, signUp, identityError, identityState, firebaseConfigured } = useAuth();
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const creating = mode === "signup";

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      // Registration is the canonical Firebase identity path, not a second account
      // system: `signUp` is the same `createUserWithEmailAndPassword` the console
      // uses, so a visitor can create an account without leaving the product.
      if (creating) await signUp(email, password);
      else await signIn(email, password);
    } catch (caught) {
      const fallback = creating ? "Account creation failed." : "Sign-in failed.";
      setError(caught instanceof Error ? caught.message : fallback);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel auth" data-testid="auth-threshold">
      <div className="auth-brand">
        <BrandMark size={26} />
      </div>
      <p className="eyebrow">Authenticated access</p>
      <h1>Arkadia One</h1>
      <p className="muted">
        {creating
          ? "Create an account on the canonical Firebase identity, then continue into your workspace."
          : "Sign in with the canonical Firebase identity. There is no development authentication bypass in a production build, and protected mission operations are not reachable before the backend verifies the bearer token."}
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
          {busy ? (creating ? "Creating account…" : "Signing in…") : creating ? "Create account" : "Sign in"}
        </button>
      </form>

      {error ? (
        <p className="error" data-testid={creating ? "signup-error" : "signin-error"}>
          {error}
        </p>
      ) : null}

      <button
        type="button"
        className="ghost"
        onClick={() => {
          setMode(creating ? "signin" : "signup");
          setError(null);
        }}
        data-testid="auth-mode-toggle"
      >
        {creating ? "I already have an account" : "Create an account"}
      </button>
    </section>
  );
}

interface ProjectFileRow {
  id: string;
  name: string;
}

function AuthenticatedWorkspace() {
  const { user, testIdentity, signOutNow, isAuthenticated } = useAuth();
  const { activeProject, workspaceRef, projectRows, selectProject } = useProjectContext();
  const workspace = useWorkspace();
  const [view, setView] = useState<WorkspaceView>("conversation");
  const [projectTab, setProjectTab] = useState<ProjectTab>("overview");
  const [section, setSection] = useState<RailSection>("arkana");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [files, setFiles] = useState<ProjectFileRow[]>([]);

  const userLabel = user?.displayName ?? user?.email ?? "Authenticated account";
  const projectName = workspace.projectName;

  // Files for the palette: a real read of the active project's canonical list.
  useEffect(() => {
    if (!workspace.projectId) {
      setFiles([]);
      return;
    }
    let cancelled = false;
    apiRequest<{ files?: Array<{ id?: string; name?: string }> }>(solspireProjectFiles(workspace.projectId))
      .then((payload) => {
        if (cancelled) return;
        const rows = Array.isArray(payload?.files) ? payload.files : [];
        setFiles(
          rows
            .filter((row) => typeof row.id === "string")
            .map((row) => ({ id: String(row.id), name: String(row.name ?? "Untitled file") })),
        );
      })
      .catch(() => {
        if (!cancelled) setFiles([]);
      });
    return () => {
      cancelled = true;
    };
  }, [workspace.projectId]);

  // ⌘K / Ctrl+K opens the command palette.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((value) => !value);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const openProject = () => {
    setSection("projects");
    setView("project");
  };

  const goSection = (next: RailSection) => {
    setSection(next);
    if (next === "arkana") setView("conversation");
    if (next === "projects") setView("project");
  };

  const paletteItems = useMemo<PaletteItem[]>(() => {
    const items: PaletteItem[] = [];
    for (const conversation of workspace.conversations) {
      items.push({
        id: `conversation-${conversation.id}`,
        label: conversation.title,
        detail: conversation.source === "project" ? "Project conversation" : "General conversation",
        group: "Conversations",
        icon: "conversation",
        keywords: "chat arkana",
        run: () => {
          setSection("arkana");
          setView("conversation");
          void workspace.selectConversation(conversation.id);
        },
      });
    }
    for (const project of projectRows) {
      items.push({
        id: `project-${project.id}`,
        label: project.name || "Untitled project",
        detail: `Project · ${project.id}`,
        group: "Projects",
        icon: "layers",
        keywords: "solspire",
        run: () => {
          setSection("projects");
          selectProject(project.id);
        },
      });
    }
    for (const file of files) {
      items.push({
        id: `file-${file.id}`,
        label: file.name,
        detail: "Project file",
        group: "Files",
        icon: "file",
        keywords: "upload document",
        run: () => {
          setSection("projects");
          setProjectTab("files");
          setView("project");
        },
      });
    }
    for (const turn of workspace.messages) {
      if (turn.role !== "assistant") continue;
      for (const artifact of parseArtifacts(turn.id, turn.content).artifacts) {
        const artifactLabel =
          "title" in artifact && artifact.title
            ? artifact.title
            : artifact.kind === "code"
              ? artifact.path ?? `${artifact.language || "code"} snippet`
              : `${artifact.kind} artifact`;
        items.push({
          id: `artifact-${artifact.id}`,
          label: artifactLabel,
          detail: `${artifact.kind} artifact`,
          group: "Artifacts",
          icon: "spark",
          keywords: "solariun",
          run: () => {
            setSection("projects");
            setProjectTab("artifacts");
            setView("project");
          },
        });
      }
    }
    const sections: Array<{ id: RailSection; label: string; detail: string; icon: PaletteItem["icon"] }> = [
      { id: "arkana", label: "Arkana", detail: "Conversations and intelligence", icon: "conversation" },
      { id: "projects", label: "Projects", detail: "SolSpire project workspace", icon: "layers" },
      { id: "knowledge", label: "Knowledge OS", detail: "Sources, search and graph", icon: "graph" },
      { id: "engineering", label: "Engineering Lab", detail: "Weaver, agents and execution", icon: "shield" },
      { id: "integrations", label: "Integrations", detail: "Providers, tools and skills", icon: "activity" },
      { id: "settings", label: "Settings · Identity", detail: "Account and permissions", icon: "context" },
    ];
    for (const entry of sections) {
      items.push({
        id: `section-${entry.id}`,
        label: entry.label,
        detail: entry.detail,
        group: "Sections",
        icon: entry.icon,
        keywords: "go to navigate",
        run: () => goSection(entry.id),
      });
    }
    items.push({
      id: "action-new-conversation",
      label: "New conversation",
      detail: "Start a fresh Arkana thread",
      group: "Actions",
      icon: "plus",
      keywords: "create chat",
      run: () => {
        setSection("arkana");
        setView("conversation");
        void workspace.newConversation();
      },
    });
    items.push({
      id: "action-new-project",
      label: "Create project",
      detail: "Open the canonical project form",
      group: "Actions",
      icon: "plus",
      keywords: "new solspire",
      run: () => {
        setSection("projects");
        setView("project");
        setProjectTab("overview");
      },
    });
    items.push({
      id: "action-toggle-inspector",
      label: "Toggle context inspector",
      detail: "Show or hide the context panel",
      group: "Actions",
      icon: "context",
      keywords: "inspector panel",
      run: () => {
        document.querySelector<HTMLButtonElement>('[data-testid="workspace-toggle-inspector"]')?.click();
      },
    });
    return items;
  }, [workspace, projectRows, files, selectProject]);

  const sectionView = section === "knowledge" || section === "engineering" || section === "integrations" || section === "settings";

  return (
    <div className="workspace-root" data-testid="arkadia-one-shell">
      <WorkspaceShell
        settleKey={workspace.projectId}
        header={
          <header className="workspace-topbar">
            <div className="workspace-topbar-title">
              <p className="eyebrow">Arkadia One</p>
              <h1>
                {section === "knowledge"
                  ? "Knowledge OS"
                  : section === "engineering"
                    ? "Engineering Lab"
                    : section === "integrations"
                      ? "Integrations"
                      : section === "settings"
                        ? "Settings"
                        : view === "project"
                          ? projectName ?? "Project workspace"
                          : "Arkana"}
              </h1>
            </div>
            <div className="identity">
              <button
                type="button"
                className="topbar-palette-trigger ghost"
                onClick={() => setPaletteOpen(true)}
                data-testid="topbar-palette-trigger"
              >
                <Icon name="search" size={14} />
                <span>Search</span>
                <kbd>⌘K</kbd>
              </button>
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
        iconRail={
          <IconRail
            section={section}
            onSection={goSection}
            onOpenPalette={() => setPaletteOpen(true)}
            onOpenSettings={() => setSection("settings")}
            settingsActive={section === "settings"}
            hasActiveProject={Boolean(workspace.projectId)}
          />
        }
        rail={
          <LeftRail
            userLabel={userLabel}
            testIdentity={testIdentity}
            view={view}
            onView={(next) => {
              setSection(next === "project" ? "projects" : "arkana");
              setView(next);
            }}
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
              hidden={view !== "conversation" || sectionView}
              data-testid="conversation-view"
            >
              <ConversationCanvas workspace={workspace} />
            </div>
            <div
              className="view-stack"
              hidden={view !== "project" || sectionView}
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
            <div className="view-stack" hidden={section !== "knowledge"} data-testid="knowledge-view">
              <div className="section-surface">
                <KnowledgeLens />
              </div>
            </div>
            <div className="view-stack" hidden={section !== "engineering"} data-testid="engineering-view">
              <div className="section-surface">
                <EngineeringLens projectId={workspace.projectId} />
                <WeaverLens />
              </div>
            </div>
            <div className="view-stack" hidden={section !== "integrations"} data-testid="integrations-view">
              <div className="section-surface">
                <EngineeringLens projectId={workspace.projectId} />
              </div>
            </div>
            <div className="view-stack" hidden={section !== "settings"} data-testid="settings-view">
              <div className="section-surface settings-surface">
                <header className="lens-head">
                  <div>
                    <p className="eyebrow">Identity and access</p>
                    <h2>Settings</h2>
                  </div>
                </header>
                <div className="lens-block">
                  <p className="lens-label">Signed-in identity</p>
                  <p>
                    <strong data-testid="settings-identity">{userLabel}</strong>
                  </p>
                  <p className="muted">
                    Account id <code>{user?.uid}</code>
                  </p>
                  {testIdentity ? (
                    <p className="blocked">Disposable test identity (dev-mode) — not production authentication.</p>
                  ) : null}
                </div>
                <div className="lens-block">
                  <p className="lens-label">Authority</p>
                  <p className="muted">
                    Selecting a project grants no execution authority. Missions require explicit human
                    authorization, and execution is bounded to read-only operations (READ, LIST, GIT_STATUS).
                  </p>
                </div>
                <div className="lens-block">
                  <p className="lens-label">Session</p>
                  <button type="button" className="ghost" onClick={() => void signOutNow()} data-testid="settings-sign-out">
                    <Icon name="signout" size={14} />
                    <span>Sign out</span>
                  </button>
                </div>
              </div>
            </div>
          </>
        }
        inspector={
          <Inspector
            workspace={workspace}
            isAuthenticated={isAuthenticated}
            onOpenProject={(tab) => {
              if (tab) setProjectTab(tab);
              setSection("projects");
              setView("project");
            }}
          />
        }
        mobileNav={({ openNav, openInspector, navOpen, inspectorOpen }) => (
          <MobileTabBar
            view={view}
            onView={(next) => {
              setSection(next === "project" ? "projects" : "arkana");
              setView(next);
            }}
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
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} items={paletteItems} />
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
