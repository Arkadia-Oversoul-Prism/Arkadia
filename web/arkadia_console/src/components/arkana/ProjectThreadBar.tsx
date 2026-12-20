/**
 * ProjectThreadBar — the conversation lifecycle for the active project.
 *
 * Before this, the workspace attached *one* project thread and could never
 * reach another: `ensureProjectConversation` reused whichever conversation it
 * found first, so a project accumulated turns in a single thread with no way to
 * start a new one, rename it, empty it, or retire it.
 *
 * The four actions are deliberately distinct because the backend models them as
 * distinct states:
 *
 *  - **New** creates another conversation in the same project.
 *  - **Rename** changes the title only.
 *  - **Clear** empties the turns and keeps the conversation — its id, title and
 *    creation time survive, so it holds its place. It is not a delete.
 *  - **Delete** archives the conversation, which removes it from the working
 *    list while keeping the record.
 *
 * Every call returns the server's record, so the bar renders what the server
 * holds rather than an optimistic local edit.
 */
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../lib/apiClient";
import {
  archiveProjectConversation,
  clearProjectConversation,
  createProjectConversation,
  listProjectConversations,
  renameProjectConversation,
  type ProjectConversation,
} from "../../lib/projectConversation";
import { Panel } from "../ui";

type Busy = "load" | "create" | "rename" | "clear" | "delete" | null;

function describe(caught: unknown): string {
  return caught instanceof ApiError ? caught.message : "The request failed.";
}

export function ProjectThreadBar({
  projectId,
  activeConversationId,
  onSelect,
}: {
  projectId: string;
  activeConversationId: string | null;
  /** Receives the conversation the workspace should now be reading and writing. */
  onSelect: (conversation: ProjectConversation) => void;
}) {
  const [conversations, setConversations] = useState<ProjectConversation[]>([]);
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [draftTitle, setDraftTitle] = useState("");
  const [confirmClear, setConfirmClear] = useState(false);

  const reload = useCallback(async () => {
    setBusy("load");
    setError(null);
    try {
      setConversations(await listProjectConversations(projectId));
    } catch (caught) {
      setError(describe(caught));
    } finally {
      setBusy(null);
    }
  }, [projectId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const active = conversations.find((row) => row.id === activeConversationId) ?? null;

  const run = async (kind: Exclude<Busy, null>, action: () => Promise<void>) => {
    setBusy(kind);
    setError(null);
    setNotice(null);
    try {
      await action();
    } catch (caught) {
      setError(describe(caught));
    } finally {
      setBusy(null);
    }
  };

  const create = () =>
    void run("create", async () => {
      const conversation = await createProjectConversation(projectId, "New conversation");
      setConversations((prev) => [conversation, ...prev]);
      onSelect(conversation);
      setNotice("Started a new conversation.");
    });

  const rename = () =>
    void run("rename", async () => {
      if (!active) return;
      const title = draftTitle.trim();
      if (!title) {
        setError("A conversation needs a title.");
        return;
      }
      const updated = await renameProjectConversation(projectId, active.id, title);
      setConversations((prev) => prev.map((row) => (row.id === updated.id ? updated : row)));
      setRenaming(false);
      setNotice("Conversation renamed.");
    });

  const clear = () =>
    void run("clear", async () => {
      if (!active) return;
      const updated = await clearProjectConversation(projectId, active.id);
      setConversations((prev) => prev.map((row) => (row.id === updated.id ? updated : row)));
      setConfirmClear(false);
      onSelect(updated);
      setNotice("Conversation cleared — the conversation itself was kept.");
    });

  const remove = () =>
    void run("delete", async () => {
      if (!active) return;
      // Archival, not erasure: the route is DELETE but the record survives with
      // status 'archived', so the copy and the notice say "archived".
      await archiveProjectConversation(projectId, active.id);
      const remaining = conversations.filter((row) => row.id !== active.id);
      setConversations(remaining);
      if (remaining[0]) onSelect(remaining[0]);
      setNotice("Conversation archived.");
    });

  return (
    <Panel data-testid="project-thread-bar">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-[11px] uppercase tracking-widest text-white/40">
          Conversation
        </span>
        <select
          value={activeConversationId ?? ""}
          onChange={(event) => {
            const next = conversations.find((row) => row.id === event.target.value);
            if (next) onSelect(next);
          }}
          data-testid="thread-select"
          aria-label="Select a conversation"
          className="min-w-0 flex-1 rounded border border-line bg-ink/60 px-2 py-1.5 text-sm text-white/85 outline-none focus:border-emerald/50"
        >
          {conversations.length === 0 && <option value="">No conversations yet</option>}
          {conversations.map((row) => (
            <option key={row.id} value={row.id}>
              {row.title} · {row.messages.length} turn{row.messages.length === 1 ? "" : "s"}
            </option>
          ))}
        </select>

        <button
          type="button"
          onClick={create}
          disabled={busy !== null}
          data-testid="thread-new"
          className="rounded border border-emerald/40 bg-emerald/10 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-emerald disabled:opacity-40"
        >
          {busy === "create" ? "Starting…" : "New"}
        </button>
        <button
          type="button"
          onClick={() => {
            setRenaming((prev) => !prev);
            setDraftTitle(active?.title ?? "");
          }}
          disabled={busy !== null || !active}
          data-testid="thread-rename"
          className="rounded border border-line px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-white/60 disabled:opacity-40"
        >
          Rename
        </button>
        <button
          type="button"
          onClick={() => setConfirmClear(true)}
          disabled={busy !== null || !active}
          data-testid="thread-clear"
          className="rounded border border-white/20 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-white/60 disabled:opacity-40"
        >
          {busy === "clear" ? "Clearing…" : "Clear"}
        </button>
        <button
          type="button"
          onClick={remove}
          disabled={busy !== null || !active}
          data-testid="thread-archive"
          className="rounded border border-gold/40 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-gold disabled:opacity-40"
        >
          {busy === "delete" ? "Archiving…" : "Archive"}
        </button>
      </div>

      {renaming && active && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <input
            value={draftTitle}
            onChange={(event) => setDraftTitle(event.target.value)}
            data-testid="thread-rename-input"
            aria-label="Conversation title"
            className="min-w-0 flex-1 rounded border border-line bg-ink/60 px-3 py-1.5 text-sm text-white/85 outline-none focus:border-emerald/50"
          />
          <button
            type="button"
            onClick={rename}
            disabled={busy !== null}
            data-testid="thread-rename-save"
            className="rounded border border-emerald/40 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-emerald disabled:opacity-40"
          >
            Save
          </button>
        </div>
      )}

      {confirmClear && active && (
        <div className="mt-2 rounded border border-gold/25 bg-gold/5 p-3" data-testid="thread-clear-confirm">
          <p className="text-xs leading-relaxed text-white/55">
            Clear every turn in “{active.title}”? The conversation itself is kept — its name and its
            place in this project survive. This cannot be undone.
          </p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              onClick={clear}
              disabled={busy !== null}
              data-testid="thread-clear-confirm-yes"
              className="rounded border border-gold/40 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-gold disabled:opacity-40"
            >
              Clear turns
            </button>
            <button
              type="button"
              onClick={() => setConfirmClear(false)}
              data-testid="thread-clear-confirm-no"
              className="rounded border border-line px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-white/55"
            >
              Keep them
            </button>
          </div>
        </div>
      )}

      {notice && (
        <p className="mt-2 text-xs text-emerald" data-testid="thread-notice">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-xs text-gold" data-testid="thread-error">
          {error}
        </p>
      )}
    </Panel>
  );
}
