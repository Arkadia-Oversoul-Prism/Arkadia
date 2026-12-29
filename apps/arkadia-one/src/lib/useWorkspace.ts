/**
 * Workspace state: the conversation, its scope, and the transitions between
 * them.
 *
 * The invariants this hook exists to hold:
 *
 *  - **Scope isolation.** Switching project clears the visible turns before any
 *    new read starts, so one project's conversation can never be read as
 *    another's while the next load is in flight.
 *  - **Server-confirmed restore.** Messages always come from a canonical read;
 *    the local registry supplies ids and titles, never content.
 *  - **No silent mission creation.** Selecting a project or opening a
 *    conversation never creates a mission. Missions are created only in the
 *    Mission view, by an explicit human act.
 *  - **Truthful failure.** A failed read renders as an error with the real
 *    cause; it is never replaced by an empty successful conversation.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth, useProjectContext } from "../canonical";
import type { ArkanaProvenance } from "../canonical";
import { archiveProjectConversation, clearProjectConversation, deleteProjectMessage, renameProjectConversation, updateProjectMessage } from "../canonical";
import {
  createConversation,
  describeError,
  ensureConversation,
  isAbortError,
  loadMessages,
  listConversations,
  deleteConversation,
  sendTurn,
  setConversationActive,
  renameConversation,
  type ChatMessage,
  type ConversationSummary,
  type TurnKnowledgeState,
} from "./conversation";

export interface WorkspaceTurn extends ChatMessage {
  status?: string;
  provenance?: ArkanaProvenance;
  knowledge?: TurnKnowledgeState;
  failed?: boolean;
}

export type ConversationState = "idle" | "loading" | "ready" | "error";

export interface WorkspaceState {
  projectId: string | null;
  projectName: string | null;
  conversations: ConversationSummary[];
  conversation: ConversationSummary | null;
  messages: WorkspaceTurn[];
  state: ConversationState;
  error: string | null;
  sending: boolean;
  activity: string;
  /** The bridge's own report for the last project turn, verbatim. */
  knowledgeNote: string | null;
  newConversation: () => Promise<void>;
  selectConversation: (id: string) => Promise<void>;
  send: (message: string) => Promise<void>;
  retry: () => Promise<void>;
  cancel: () => void;
  refresh: () => Promise<void>;
  /** Re-run the last user turn, replacing the answer it produced. */
  regenerate?: () => Promise<void>;
  /** Delete a general conversation and open the next one. */
  deleteCurrent?: () => Promise<void>;
  renameCurrent?: (title: string) => Promise<void>;
  archiveCurrent?: () => Promise<void>;
  clearCurrent?: () => Promise<void>;
  editMessage?: (messageId: string, content: string) => Promise<void>;
  deleteMessage?: (messageId: string) => Promise<void>;
}

let turnSequence = 0;
function nextTurnId(prefix: string): string {
  turnSequence += 1;
  return `${prefix}-${turnSequence}`;
}

export function useWorkspace(): WorkspaceState {
  const { isAuthenticated } = useAuth();
  const { activeProjectId, activeProject } = useProjectContext();

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversation, setConversation] = useState<ConversationSummary | null>(null);
  const [messages, setMessages] = useState<WorkspaceTurn[]>([]);
  const [state, setState] = useState<ConversationState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [activity, setActivity] = useState("Ready");
  const [knowledgeNote, setKnowledgeNote] = useState<string | null>(null);

  const scope = activeProjectId;
  const scopeRef = useRef<string | null>(scope);
  const requestRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const conversationRef = useRef<ConversationSummary | null>(null);
  const messagesRef = useRef<WorkspaceTurn[]>([]);
  const draftRef = useRef<{ message: string; history: WorkspaceTurn[] } | null>(null);

  conversationRef.current = conversation;
  messagesRef.current = messages;

  const loadScope = useCallback(
    async (projectId: string | null, projectName: string | null) => {
      if (!isAuthenticated) {
        setConversations([]);
        setConversation(null);
        setMessages([]);
        setState("idle");
        return;
      }
      const request = ++requestRef.current;
      abortRef.current?.abort();
      abortRef.current = null;
      // Clear before reading so the previous scope's turns are never shown
      // under the new project while the read is in flight.
      setMessages([]);
      setConversation(null);
      conversationRef.current = null;
      setError(null);
      setKnowledgeNote(null);
      setState("loading");
      try {
        const [list, ensured] = await Promise.all([
          listConversations(projectId),
          ensureConversation(projectId, projectName),
        ]);
        if (request !== requestRef.current) return;
        setConversations(list);
        setConversation(ensured);
        conversationRef.current = ensured;
        setConversationActive(ensured);
        const loaded = await loadMessages(ensured);
        if (request !== requestRef.current) return;
        setMessages(loaded.map((message) => ({ ...message })));
        setState("ready");
      } catch (caught) {
        if (request !== requestRef.current) return;
        setState("error");
        setError(describeError(caught));
      }
    },
    [isAuthenticated],
  );

  useEffect(() => {
    scopeRef.current = scope;
    void loadScope(scope, activeProject?.name ?? null);
  }, [scope, activeProject?.name, loadScope]);

  const refresh = useCallback(async () => {
    await loadScope(scopeRef.current, activeProject?.name ?? null);
  }, [loadScope, activeProject?.name]);

  const selectConversation = useCallback(async (id: string) => {
    const target =
      conversationRef.current?.id === id
        ? conversationRef.current
        : (await listConversations(scopeRef.current)).find((item) => item.id === id);
    if (!target) {
      setError("That conversation is no longer available.");
      return;
    }
    const request = ++requestRef.current;
    setState("loading");
    setError(null);
    setMessages([]);
    try {
      const loaded = await loadMessages(target);
      if (request !== requestRef.current) return;
      setConversation(target);
      conversationRef.current = target;
      setConversationActive(target);
      setMessages(loaded.map((message) => ({ ...message })));
      setState("ready");
    } catch (caught) {
      if (request !== requestRef.current) return;
      setState("error");
      setError(describeError(caught));
    }
  }, []);

  const newConversation = useCallback(async () => {
    const projectId = scopeRef.current;
    setError(null);
    setKnowledgeNote(null);
    try {
      const created = await createConversation(
        projectId,
        projectId ? "Project conversation" : "New conversation",
      );
      setConversation(created);
      conversationRef.current = created;
      setConversationActive(created);
      setMessages([]);
      setState("ready");
      setConversations((prev) => [created, ...prev.filter((item) => item.id !== created.id)]);
    } catch (caught) {
      setError(describeError(caught));
      setState("error");
    }
  }, []);

  const runTurn = useCallback(async (message: string, history: WorkspaceTurn[]) => {
    let active = conversationRef.current;
    if (!active) {
      const projectId = scopeRef.current;
      active = await createConversation(
        projectId,
        projectId ? "Project conversation" : "New conversation",
      );
      setConversation(active);
      conversationRef.current = active;
      setConversationActive(active);
    }

    const userTurn: WorkspaceTurn = {
      id: nextTurnId("user"),
      role: "user",
      content: message,
      createdAt: new Date().toISOString(),
    };
    const assistantId = nextTurnId("assistant");
    const optimistic: WorkspaceTurn = { id: assistantId, role: "assistant", content: "", status: "Thinking" };
    const prior = [...history];
    setMessages([...prior, userTurn, optimistic]);
    setSending(true);
    setActivity("Arkana");
    setError(null);
    setKnowledgeNote(null);
    draftRef.current = { message, history: prior };

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const result = await sendTurn({
        conversation: active,
        message,
        history: prior,
        handlers: {
          onStatus: (label) => setActivity(label || "Arkana"),
          onDelta: (delta) =>
            setMessages((current) =>
              current.map((turn) =>
                turn.id === assistantId
                  ? { ...turn, content: turn.content + delta, status: undefined }
                  : turn,
              ),
            ),
          signal: controller.signal,
        },
      });
      setMessages((current) =>
        current.map((turn) =>
          turn.id === assistantId
            ? {
                ...turn,
                content: result.reply,
                status: undefined,
                provenance: result.provenance,
                knowledge: result.knowledge,
              }
            : turn,
        ),
      );
      if (result.knowledge) {
        setKnowledgeNote(
          result.knowledge.status === "ingested"
            ? "Turn recorded in the project thread and ingested into Knowledge OS."
            : `Turn recorded in the project thread. Knowledge OS ingestion reported: ${result.knowledge.status}.`,
        );
      }
      draftRef.current = null;
      // Reorder the history list without discarding the current selection.
      try {
        const list = await listConversations(scopeRef.current);
        setConversations(list);
      } catch {
        // A history-list refresh failure does not invalidate the completed turn.
      }
    } catch (caught) {
      if (isAbortError(caught)) {
        setMessages((current) =>
          current.map((turn) =>
            turn.id === assistantId
              ? { ...turn, status: turn.content.trim() ? "Stopped" : "Cancelled" }
              : turn,
          ),
        );
        return;
      }
      setError(describeError(caught));
      setMessages((current) =>
        current.map((turn) =>
          turn.id === assistantId
            ? { ...turn, status: "Failed", failed: true, content: turn.content }
            : turn,
        ),
      );
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setSending(false);
      setActivity("Ready");
    }
  }, []);

  const send = useCallback(
    async (message: string) => {
      const trimmed = message.trim();
      if (!trimmed || sending) return;
      await runTurn(trimmed, messagesRef.current);
    },
    [runTurn, sending],
  );

  const retry = useCallback(async () => {
    const draft = draftRef.current;
    if (!draft || sending) return;
    // Drop the failed assistant turn and re-run the same user message.
    const history = draft.history;
    setMessages(history);
    await runTurn(draft.message, history);
  }, [runTurn, sending]);

  const renameCurrent = useCallback(async (title: string) => {
    const active = conversationRef.current;
    const next = title.trim();
    if (!active || !next) return;
    if (active.source === "project" && active.projectId) {
      const updated = await renameProjectConversation(active.projectId, active.id, next);
      const summary = { ...active, title: updated.title, updatedAt: updated.updated_at * 1000 };
      setConversation(summary);
      conversationRef.current = summary;
      setConversations((items) => items.map((item) => item.id === active.id ? summary : item));
    } else {
      renameConversation(active, next);
      const summary = { ...active, title: next, updatedAt: Date.now() };
      setConversation(summary);
      conversationRef.current = summary;
      setConversations((items) => items.map((item) => item.id === active.id ? summary : item));
    }
  }, []);

  const archiveCurrent = useCallback(async () => {
    const active = conversationRef.current;
    if (!active || active.source !== "project" || !active.projectId) {
      throw new Error("Archiving is currently supported for project conversations only.");
    }
    await archiveProjectConversation(active.projectId, active.id);
    const remaining = await listConversations(scopeRef.current);
    setConversations(remaining);
    if (remaining.length) await selectConversation(remaining[0].id);
    else await newConversation();
  }, []);

  const clearCurrent = useCallback(async () => {
    const active = conversationRef.current;
    if (!active || active.source !== "project" || !active.projectId) {
      throw new Error("Clearing is currently supported for project conversations only.");
    }
    const updated = await clearProjectConversation(active.projectId, active.id);
    setMessages([]);
    const summary = { ...active, title: updated.title, updatedAt: updated.updated_at * 1000 };
    setConversation(summary);
    conversationRef.current = summary;
    setConversations((items) => items.map((item) => item.id === active.id ? summary : item));
    setConversationActive(summary);
  }, []);

  const editMessage = useCallback(async (messageId: string, content: string) => {
    const active = conversationRef.current;
    if (!active || active.source !== "project" || !active.projectId) {
      throw new Error("Message editing is currently supported for project conversations only.");
    }
    const updated = await updateProjectMessage(active.projectId, active.id, messageId, content);
    const loaded = await loadMessages({ ...active, updatedAt: updated.updated_at * 1000 });
    setMessages(loaded);
  }, []);

  const deleteMessage = useCallback(async (messageId: string) => {
    const active = conversationRef.current;
    if (!active || active.source !== "project" || !active.projectId) {
      throw new Error("Message deletion is currently supported for project conversations only.");
    }
    const updated = await deleteProjectMessage(active.projectId, active.id, messageId);
    const loaded = await loadMessages({ ...active, updatedAt: updated.updated_at * 1000 });
    setMessages(loaded);
  }, []);

  const regenerate = useCallback(async () => {
    if (sending) return;
    const turns = messagesRef.current;
    let lastUser = -1;
    for (let index = turns.length - 1; index >= 0; index -= 1) {
      if (turns[index].role === "user") {
        lastUser = index;
        break;
      }
    }
    if (lastUser < 0) return;
    const message = turns[lastUser].content;
    const history = turns.slice(0, lastUser);
    setMessages(history);
    await runTurn(message, history);
  }, [runTurn, sending]);

  const deleteCurrent = useCallback(async () => {
    const active = conversationRef.current;
    if (!active) return;
    setError(null);
    try {
      await deleteConversation(active);
    } catch (caught) {
      setError(describeError(caught));
      return;
    }
    conversationRef.current = null;
    setConversation(null);
    setMessages([]);
    const remaining = await listConversations(scopeRef.current).catch(() => []);
    setConversations(remaining);
    if (remaining.length > 0) {
      await selectConversation(remaining[0].id);
      return;
    }
    await newConversation();
  }, [newConversation, selectConversation]);

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setSending(false);
    setActivity("Ready");
  }, []);

  return {
    projectId: scope,
    projectName: activeProject?.name ?? null,
    conversations,
    conversation,
    messages,
    state,
    error,
    sending,
    activity,
    knowledgeNote,
    newConversation,
    selectConversation,
    send,
    retry,
    cancel,
    refresh,
    regenerate,
    deleteCurrent,
    renameCurrent,
    archiveCurrent,
    clearCurrent,
    editMessage,
    deleteMessage,
  };
}
