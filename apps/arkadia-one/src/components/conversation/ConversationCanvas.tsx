/**
 * Arkana conversation canvas.
 *
 * Conversation-first: the reply is ordinary Markdown, and a typed artifact is
 * rendered only when the reply actually carried one. The composer is the only
 * place a turn is dispatched, and the scope badge states plainly whether the
 * turn is general or bound to a project.
 */
import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { MarkdownViewer } from "../../canonical";
import { ReadAloud } from "../../../../../web/arkadia_console/src/components/ReadAloud";
import { parseArtifacts } from "../../lib/artifacts";
import type { WorkspaceState, WorkspaceTurn } from "../../lib/useWorkspace";
import { ArtifactView } from "../artifacts/ArtifactRenderer";
import { BrandGlyph } from "../ui/BrandMark";
import { Icon } from "../ui/Icon";

const PROJECT_STARTERS = [
  "Summarise what this project is trying to achieve.",
  "Draft a structured decision record for the current trade-off.",
  "Search the Knowledge OS for related work and cite the sources.",
];

const GENERAL_STARTERS = [
  "What can Arkana help me with in this workspace?",
  "Draft a structured decision record for a trade-off I am weighing.",
  "Search the Knowledge OS for related work and cite the sources.",
];

function Sources({ turn }: { turn: WorkspaceTurn }) {
  const provenance = turn.provenance;
  if (!provenance) return null;
  const sources = provenance.sources ?? [];
  const refs = provenance.ragRefs ?? [];
  if (sources.length === 0 && refs.length === 0) return null;
  return (
    <details className="turn-sources" data-testid="turn-sources">
      <summary>
        <Icon name="graph" size={13} />
        <span>
          Sources · {sources.length} note(s)
          {refs.length ? ` · ${refs.length} ref(s)` : ""}
        </span>
      </summary>
      <ul>
        {sources.map((source, index) => (
          <li key={`s-${index}`}>
            <span className="source-title">{source.title ?? source.id ?? "Untitled source"}</span>
            {source.via ? <span className="source-via">{source.via}</span> : null}
            {source.excerpt ? <p className="source-excerpt">{source.excerpt.slice(0, 240)}</p> : null}
          </li>
        ))}
        {refs.map((ref, index) => (
          <li key={`r-${index}`}>
            <span className="source-title">{ref.label ?? ref.id ?? "Corpus reference"}</span>
            {ref.category ? <span className="source-via">{ref.category}</span> : null}
          </li>
        ))}
      </ul>
      {provenance.memory?.thread_id ? (
        <p className="muted">Knowledge OS thread {String(provenance.memory.thread_id)}</p>
      ) : null}
    </details>
  );
}

function AssistantTurn({
  turn,
  streaming,
  onCopy,
  onRegenerate,
}: {
  turn: WorkspaceTurn;
  streaming: boolean;
  onCopy: (content: string) => void;
  onRegenerate?: () => void;
}) {
  const parsed = useMemo(() => parseArtifacts(turn.id, turn.content), [turn.id, turn.content]);
  return (
    <article className="turn turn-assistant" data-testid="conversation-turn-assistant">
      <header className="turn-head">
        <span className="turn-avatar turn-avatar-assistant" aria-hidden>
          <Icon name="spark" size={13} />
        </span>
        <span className="turn-role">Arkana</span>
        {turn.status ? <span className="turn-status">{turn.status}</span> : null}
        {!streaming ? (
          <div className="turn-head-actions">
            {onRegenerate ? (
              <button
                type="button"
                className="turn-copy"
                onClick={onRegenerate}
                aria-label="Regenerate this Arkana response"
                data-testid="turn-regenerate"
              >
                Regenerate
              </button>
            ) : null}
            <button type="button" className="turn-copy" onClick={() => onCopy(turn.content)} aria-label="Copy Arkana response">
              Copy
            </button>
          </div>
        ) : null}
      </header>
      <div className="turn-body">
        {parsed.prose ? (
          <>
            <MarkdownViewer content={parsed.prose} presentationMode="denseConversation" />
            {!streaming ? (
              <div className="arkadia-read-aloud">
                <ReadAloud text={parsed.prose} label="Listen" testId={`read-aloud-${turn.id}`} />
              </div>
            ) : null}
          </>
        ) : null}
        {streaming ? (
          <span className="stream-caret" aria-hidden data-testid="conversation-streaming" />
        ) : null}
        {parsed.artifacts.length > 0 ? (
          <div className="turn-artifacts" data-testid="turn-artifacts">
            {parsed.artifacts.map((artifact) => (
              <ArtifactView key={artifact.id} artifact={artifact} />
            ))}
          </div>
        ) : null}
        <Sources turn={turn} />
        {turn.knowledge ? (
          <p className="muted turn-knowledge">
            Project thread · Knowledge OS ingestion: {turn.knowledge.status}
          </p>
        ) : null}
      </div>
    </article>
  );
}

export function ConversationCanvas({ workspace }: { workspace: WorkspaceState }) {
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const { conversation, messages, sending, state, error, projectId, projectName } = workspace;
  const [managementError, setManagementError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  const copyText = async (content: string) => {
    try {
      await navigator.clipboard.writeText(content);
      setActionNotice("Copied to clipboard.");
      setManagementError(null);
    } catch {
      setManagementError("Clipboard access is unavailable in this browser.");
      setActionNotice(null);
    }
  };

  const shareConversation = async () => {
    const transcript = messages
      .map((turn) => `${turn.role === "user" ? "You" : "Arkana"}:\n${turn.content}`)
      .join("\n\n");
    const text = transcript || "An Arkadia conversation";
    try {
      if (navigator.share) {
        await navigator.share({ title: conversation?.title ?? "Arkadia conversation", text });
        setActionNotice("Share sheet opened.");
      } else {
        await copyText(text);
      }
    } catch (caught) {
      if (caught instanceof Error && caught.name === "AbortError") return;
      setManagementError("This conversation could not be shared from this browser.");
    }
  };

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    const message = draft.trim();
    if (!message || sending) return;
    setDraft("");
    void workspace.send(message);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  const scopeLabel = projectId ? `Project · ${projectName || projectId}` : "General conversation";

  return (
    <section className="conversation" data-testid="conversation-canvas" aria-label="Arkana conversation">
      <header
        className="conversation-head"
        data-testid="conversation-head"
        tabIndex={0}
        aria-label={`Conversation: ${conversation?.title ?? "New conversation"} — ${scopeLabel}`}
      >
        <div className="conversation-head-main">
          <span className="conversation-head-glyph" aria-hidden>
            <Icon name="conversation" size={16} />
          </span>
          <div className="min-w-0">
            <p className="eyebrow">{scopeLabel}</p>
            <h2 data-testid="conversation-title">{conversation?.title ?? "New conversation"}</h2>
          </div>
        </div>
        <div className="conversation-head-controls" data-testid="conversation-management">
          <label className="conversation-history-label">
            <span className="eyebrow">History</span>
            <select
              aria-label="Choose conversation"
              value={conversation?.id ?? ""}
              onChange={(event) => void workspace.selectConversation(event.target.value)}
              disabled={sending || state === "loading"}
              data-testid="conversation-history-select"
            >
              {workspace.conversations.map((item) => (
                <option key={item.id} value={item.id}>{item.title}</option>
              ))}
              {conversation && !workspace.conversations.some((item) => item.id === conversation.id) ? (
                <option value={conversation.id}>{conversation.title}</option>
              ) : null}
            </select>
          </label>
          <button
            type="button"
            className="ghost"
            onClick={() => void workspace.newConversation()}
            disabled={sending}
            data-testid="conversation-new"
          >
            + New
          </button>
          {conversation ? (
            <>
            <button type="button" className="ghost" onClick={() => void shareConversation()} disabled={messages.length === 0} data-testid="conversation-share">Share</button>
            <details className="conversation-actions">
              <summary aria-label="Conversation actions" title="Conversation actions">⋯</summary>
              <div className="conversation-actions-menu">
                <button type="button" onClick={() => {
                  const title = window.prompt("Rename conversation", conversation.title);
                  if (title?.trim()) void workspace.renameCurrent?.(title).catch((e) => setManagementError(e instanceof Error ? e.message : "Rename failed"));
                }}>Rename</button>
                {conversation.source === "project" ? <>
                  <button type="button" onClick={() => {
                    if (window.confirm("Clear every message in this conversation? The conversation itself will remain.")) {
                      void workspace.clearCurrent?.().catch((e) => setManagementError(e instanceof Error ? e.message : "Clear failed"));
                    }
                  }}>Clear messages</button>
                  <button type="button" onClick={() => {
                    if (window.confirm("Archive this conversation? Its history will be retained and hidden from the active list.")) {
                      void workspace.archiveCurrent?.().catch((e) => setManagementError(e instanceof Error ? e.message : "Archive failed"));
                    }
                  }}>Archive conversation</button>
                </> : null}
                {conversation.source !== "project" ? (
                  <button
                    type="button"
                    data-testid="conversation-delete"
                    onClick={() => {
                      if (window.confirm("Delete this conversation and its messages? This cannot be undone.")) {
                        void Promise.resolve(workspace.deleteCurrent?.()).catch((e) =>
                          setManagementError(e instanceof Error ? e.message : "Delete failed"),
                        );
                      }
                    }}
                  >
                    Delete conversation
                  </button>
                ) : null}
              </div>
            </details>
            </>
          ) : null}
        </div>
        <span
          className="conversation-activity"
          data-testid="conversation-activity"
          data-active={workspace.activity !== "Ready" ? "true" : "false"}
          role="status"
          tabIndex={0}
          aria-label={`Activity: ${workspace.activity}`}
          aria-live="polite"
        >
          <span className="conversation-activity-dot" aria-hidden />
          {workspace.activity}
        </span>
      </header>

      {managementError ? <p className="error" role="alert">{managementError}</p> : null}
      {actionNotice ? <p className="muted" role="status">{actionNotice}</p> : null}
      <div className="conversation-scroll" data-testid="conversation-scroll">
        {state === "loading" ? (
          <p className="muted" data-testid="conversation-loading">
            Reading the canonical conversation…
          </p>
        ) : null}

        {state === "error" ? (
          <div className="blocked conversation-error" role="alert" data-testid="conversation-error">
            <p>{error ?? "The conversation could not be read."}</p>
            <div className="row">
              <button type="button" className="ghost" onClick={() => void workspace.refresh()}>
                Try again
              </button>
              <button type="button" className="ghost" onClick={() => void workspace.newConversation()}>
                New conversation
              </button>
            </div>
          </div>
        ) : null}

        {state === "ready" && messages.length === 0 ? (
          <div className="conversation-empty" data-testid="conversation-empty">
            <span className="conversation-empty-mark" aria-hidden>
              <BrandGlyph size={22} />
            </span>
            <p className="eyebrow">{projectId ? "Project workspace" : "General workspace"}</p>
            <h3 data-testid="conversation-empty-title">
              {projectId ? (projectName || "This project") : "Start with Arkana"}
            </h3>
            <p className="muted conversation-empty-lede">
              {projectId
                ? "This conversation is bound to the active project. Arkana answers with the project's context, and structured replies render as inspectable artifacts."
                : "This is a general conversation. Select or create a project in the rail to bind the conversation to its work."}
            </p>
            <p className="conversation-empty-hint">Try one of these, or write your own below.</p>
            <div className="starters" data-testid="conversation-starters">
              {(projectId ? PROJECT_STARTERS : GENERAL_STARTERS).map((starter) => (
                <button
                  key={starter}
                  type="button"
                  className="starter"
                  data-testid="starter-prompt"
                  disabled={sending}
                  onClick={() => {
                    if (sending) return;
                    setDraft("");
                    void workspace.send(starter);
                  }}
                >
                  <span>{starter}</span>
                  <Icon name="arrow" size={14} />
                </button>
              ))}
            </div>
          </div>
        ) : null}

        <div className="turns" data-testid="conversation-turns">
          {messages.map((turn, index) =>
            turn.role === "user" ? (
              <article key={turn.id} className="turn turn-user" data-testid="conversation-turn-user">
                <header className="turn-head">
                  <span className="turn-avatar turn-avatar-user" aria-hidden>
                    <Icon name="conversation" size={12} />
                  </span>
                  <span className="turn-role">You</span>
                </header>
                <p className="turn-user-text">{turn.content}</p>
                <div className="turn-actions">
                  <button type="button" onClick={() => void copyText(turn.content)}>Copy</button>
                {projectId && conversation?.source === "project" ? (
                  <div className="turn-actions">
                    <button type="button" onClick={() => {
                      const content = window.prompt("Edit your message", turn.content);
                      if (content !== null && content.trim() && content !== turn.content) {
                        void workspace.editMessage?.(turn.id, content).catch((e) => setManagementError(e instanceof Error ? e.message : "Edit failed"));
                      }
                    }}>Edit</button>
                    <button type="button" onClick={() => {
                      if (window.confirm("Delete this message?")) {
                        void workspace.deleteMessage?.(turn.id).catch((e) => setManagementError(e instanceof Error ? e.message : "Delete failed"));
                      }
                    }}>Delete</button>
                  </div>
                ) : null}
                </div>
              </article>
            ) : (
              <AssistantTurn
                key={turn.id}
                turn={turn}
                streaming={sending && index === messages.length - 1}
                onCopy={(content) => void copyText(content)}
                onRegenerate={
                  !sending && index === messages.length - 1 && workspace.regenerate
                    ? () => void workspace.regenerate?.()
                    : undefined
                }
              />
            ),
          )}
        </div>

        {error && state === "ready" ? (
          <div className="error conversation-inline-error" role="alert" data-testid="conversation-send-error">
            <p>{error}</p>
            <button type="button" className="ghost" onClick={() => void workspace.retry()} data-testid="composer-retry">
              Retry
            </button>
          </div>
        ) : null}

        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={submit} data-testid="conversation-composer">
        <div className="composer-shell">
          <label className="composer-label" htmlFor="arkana-composer-input">
            <span>Message Arkana</span>
            <span className="composer-scope" data-testid="composer-scope">
              {projectId ? "Project-scoped" : "General"}
            </span>
          </label>
          <textarea
            id="arkana-composer-input"
            ref={inputRef}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder={
              projectId
                ? "Ask about this project, or request a document, diagram or decision record…"
                : "Ask Arkana anything. Use ```chart, ```diagram, ```timeline, ```decision or ```brief for a typed artifact."
            }
            rows={1}
            data-testid="composer-input"
            aria-describedby="composer-hint"
          />
          <div className="composer-actions">
            <p id="composer-hint" className="muted composer-hint">
              Enter sends · Shift+Enter adds a line. Arkana cannot execute writes, commits or deployments.
            </p>
            <div className="composer-buttons">
              {sending ? (
                <button type="button" className="ghost" onClick={() => workspace.cancel()} data-testid="composer-cancel">
                  <Icon name="stop" size={13} />
                  <span>Stop</span>
                </button>
              ) : null}
              <button type="submit" disabled={!draft.trim() || sending} data-testid="composer-send">
                <span>{sending ? "Sending…" : "Send"}</span>
                <Icon name="send" size={14} />
              </button>
            </div>
          </div>
        </div>
      </form>
    </section>
  );
}
