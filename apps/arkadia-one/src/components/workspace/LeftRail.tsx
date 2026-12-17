/**
 * The workspace rail: identity, new conversation, history, projects and the
 * contextual entry points to the four capabilities.
 *
 * The project list is the canonical `ProjectSelection` component, rendered once
 * so its selection semantics and test ids stay the single source of truth.
 */
import type { ReactNode } from "react";
import type { ConversationSummary } from "../../lib/conversation";
import type { WorkspaceState } from "../../lib/useWorkspace";

export type WorkspaceView = "conversation" | "mission" | "files";
export type CapabilityId = "knowledge" | "engineering" | "weaver" | "solspire";

const CAPABILITIES: Array<{ id: CapabilityId; label: string }> = [
  { id: "knowledge", label: "Knowledge OS" },
  { id: "engineering", label: "Engineering Lab" },
  { id: "weaver", label: "Weaver" },
  { id: "solspire", label: "SolSpire" },
];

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
        <span className="rail-conversation-title">{conversation.title}</span>
        <span className="rail-conversation-meta">
          {conversation.source === "project" ? "project" : "general"}
          {conversation.updatedAt ? ` · ${relativeTime(conversation.updatedAt)}` : ""}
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
  onCapability,
  onSignOut,
}: {
  userLabel: string;
  testIdentity: boolean;
  view: WorkspaceView;
  onView: (view: WorkspaceView) => void;
  workspace: WorkspaceState;
  projects: ReactNode;
  onCapability: (capability: CapabilityId) => void;
  onSignOut: () => void;
}) {
  return (
    <div className="rail">
      <div className="rail-brand">
        <span className="rail-orb" aria-hidden />
        <div>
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
        New conversation
      </button>

      <div className="rail-views" role="tablist" aria-label="Workspace view">
        <button
          type="button"
          role="tab"
          aria-selected={view === "conversation"}
          className={view === "conversation" ? "rail-view is-active" : "rail-view"}
          onClick={() => onView("conversation")}
          data-testid="rail-view-conversation"
        >
          Arkana
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={view === "files"}
          className={view === "files" ? "rail-view is-active" : "rail-view"}
          onClick={() => onView("files")}
          data-testid="rail-view-files"
        >
          Files
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={view === "mission"}
          className={view === "mission" ? "rail-view is-active" : "rail-view"}
          onClick={() => onView("mission")}
          data-testid="rail-view-mission"
        >
          Mission
        </button>
      </div>

      <section className="rail-section" aria-label="Recent conversations">
        <p className="rail-label">Recent conversations</p>
        {workspace.state === "loading" && workspace.conversations.length === 0 ? (
          <p className="rail-empty">Reading conversations…</p>
        ) : workspace.conversations.length === 0 ? (
          <p className="rail-empty">No conversations yet.</p>
        ) : (
          <ul className="rail-conversations" data-testid="rail-conversations">
            {workspace.conversations.slice(0, 12).map((conversation) => (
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
      </section>

      <section className="rail-section" aria-label="Capabilities">
        <p className="rail-label">Capabilities</p>
        <ul className="rail-capabilities">
          {CAPABILITIES.map((capability) => (
            <li key={capability.id}>
              <button
                type="button"
                className="rail-capability"
                onClick={() => onCapability(capability.id)}
                data-testid={`rail-capability-${capability.id}`}
              >
                {capability.label}
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="rail-section rail-settings" aria-label="Settings">
        <p className="rail-label">Settings</p>
        <p className="rail-identity" data-testid="rail-identity">
          {userLabel}
        </p>
        {testIdentity ? (
          <p className="blocked" data-testid="test-identity-banner">
            Disposable test identity (dev-mode) — not production authentication.
          </p>
        ) : null}
        <button type="button" className="ghost" onClick={onSignOut} data-testid="sign-out">
          Sign out
        </button>
      </section>
    </div>
  );
}
