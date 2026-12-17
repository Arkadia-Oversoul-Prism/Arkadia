/**
 * The conversation-first workspace rail.
 *
 * Order is the product argument: identity, new conversation, conversation
 * search, conversation history, projects, account. Project tools are *not*
 * here — they belong to the selected project's console, so the rail never
 * competes with the work surface.
 *
 * Every conversation row and project is a canonical record. Search filters the
 * loaded records; it never synthesises a title or a history entry.
 */
import { useMemo, useState, type ReactNode } from "react";
import type { ConversationSummary } from "../../lib/conversation";
import type { WorkspaceState } from "../../lib/useWorkspace";
import type { WorkspaceView } from "../../lib/workspaceView";
import { Icon } from "../ui/Icon";

function relativeTime(value: number): string {
  if (!value) return "";
  const diff = Date.now() - value;
  if (diff < 60_000) return "just now";
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)}m ago`;
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)}h ago`;
  return `${Math.floor(diff / 86_400_000)}d ago`;
}

function ConversationRow({
  conversation,
  active,
  onSelect,
}: {
  conversation: ConversationSummary;
  active: boolean;
  onSelect: () => void;
}) {
  return (
    <li>
      <button
        type="button"
        className={`rail-conversation${active ? " is-active" : ""}`}
        aria-current={active ? "true" : undefined}
        onClick={onSelect}
        data-testid={`rail-conversation-${conversation.id}`}
      >
        <span className="rail-conversation-glyph" aria-hidden>
          <Icon name={conversation.source === "project" ? "folder" : "conversation"} size={14} />
        </span>
        <span className="rail-conversation-body">
          <span className="rail-conversation-title">{conversation.title}</span>
          <span className="rail-conversation-meta">
            {conversation.source === "project" ? "project" : "general"}
            {conversation.updatedAt ? ` · ${relativeTime(conversation.updatedAt)}` : ""}
          </span>
        </span>
      </button>
    </li>
  );
}

export function LeftRail({
  userLabel,
  testIdentity,
  view,
  onView,
  workspace,
  projects,
  projectName,
  hasActiveProject,
  onOpenProject,
  onSignOut,
}: {
  userLabel: string;
  testIdentity: boolean;
  view: WorkspaceView;
  onView: (view: WorkspaceView) => void;
  workspace: WorkspaceState;
  projects: ReactNode;
  projectName: string | null;
  hasActiveProject: boolean;
  onOpenProject: () => void;
  onSignOut: () => void;
}) {
  const [query, setQuery] = useState("");
  const trimmed = query.trim().toLowerCase();

  const matches = useMemo(() => {
    const rows = workspace.conversations;
    if (!trimmed) return rows.slice(0, 12);
    return rows
      .filter(
        (conversation) =>
          conversation.title.toLowerCase().includes(trimmed) ||
          (conversation.source === "project" ? "project" : "general").includes(trimmed),
      )
      .slice(0, 40);
  }, [workspace.conversations, trimmed]);

  return (
    <div className="rail">
      <div className="rail-brand">
        <span className="rail-orb" aria-hidden>
          <Icon name="spark" size={14} />
        </span>
        <div className="rail-brand-text">
          <p className="rail-brand-name">Arkadia One</p>
          <p className="rail-brand-sub">Human-governed workspace</p>
        </div>
      </div>

      <button
        type="button"
        className="rail-new"
        onClick={() => {
          onView("conversation");
          void workspace.newConversation();
        }}
        data-testid="rail-new-conversation"
      >
        <Icon name="plus" size={15} />
        <span>New conversation</span>
      </button>

      <section className="rail-section" aria-label="Conversation search">
        <label className="rail-search" htmlFor="rail-conversation-search">
          <span className="rail-label">Search conversations</span>
          <span className="rail-search-field">
            <Icon name="search" size={14} />
            <input
              id="rail-conversation-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Find a conversation…"
              data-testid="rail-conversation-search"
            />
          </span>
        </label>
        {trimmed ? (
          <p className="rail-search-meta" data-testid="rail-conversation-search-meta">
            {matches.length} match{matches.length === 1 ? "" : "es"} in{" "}
            {workspace.conversations.length} loaded conversation
            {workspace.conversations.length === 1 ? "" : "s"}
          </p>
        ) : null}
      </section>

      <section className="rail-section" aria-label="Recent conversations">
        <p className="rail-label">{trimmed ? "Matches" : "Recent conversations"}</p>
        {workspace.state === "loading" && workspace.conversations.length === 0 ? (
          <p className="rail-empty">Reading conversations…</p>
        ) : workspace.conversations.length === 0 ? (
          <p className="rail-empty">No conversations yet. Start one above.</p>
        ) : matches.length === 0 ? (
          <p className="rail-empty" data-testid="rail-conversation-search-empty">
            No conversation title matches “{query.trim()}”.
          </p>
        ) : (
          <ul className="rail-conversations" data-testid="rail-conversations">
            {matches.map((conversation) => (
              <ConversationRow
                key={conversation.id}
                conversation={conversation}
                active={workspace.conversation?.id === conversation.id}
                onSelect={() => {
                  onView("conversation");
                  void workspace.selectConversation(conversation.id);
                }}
              />
            ))}
          </ul>
        )}
      </section>

      <section className="rail-section" aria-label="Projects">
        <p className="rail-label">Projects</p>
        {projects}
        {hasActiveProject ? (
          <button
            type="button"
            className={`rail-project-open${view === "project" ? " is-active" : ""}`}
            onClick={onOpenProject}
            aria-pressed={view === "project"}
            data-testid="rail-open-project"
          >
            <span className="rail-project-open-glyph" aria-hidden>
              <Icon name="layers" size={14} />
            </span>
            <span className="rail-project-open-body">
              <span>Project workspace</span>
              <span className="rail-project-open-name">{projectName ?? "Selected project"}</span>
            </span>
            <Icon name="chevron" size={14} className="rail-project-open-arrow" />
          </button>
        ) : null}
      </section>

      <section className="rail-section rail-settings" aria-label="Account and settings">
        <p className="rail-label">Account</p>
        <div className="rail-account">
          <span className="rail-account-avatar" aria-hidden>
            {userLabel.slice(0, 1).toUpperCase()}
          </span>
          <p className="rail-identity" data-testid="rail-identity">
            {userLabel}
          </p>
        </div>
        {testIdentity ? (
          <p className="blocked" data-testid="test-identity-banner">
            Disposable test identity (dev-mode) — not production authentication.
          </p>
        ) : null}
        <button type="button" className="ghost rail-signout" onClick={onSignOut} data-testid="sign-out">
          <Icon name="signout" size={14} />
          <span>Sign out</span>
        </button>
      </section>
    </div>
  );
}
