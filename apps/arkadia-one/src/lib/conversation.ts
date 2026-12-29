/**
 * The unified conversation service.
 *
 * Two scopes, two canonical homes — never a third:
 *
 *  - **General** conversations live in the Knowledge OS thread table. The
 *    session id is the thread uuid; the SSE endpoint archives each completed
 *    turn into that thread, and history is read back from
 *    `GET /api/commune/threads/{uuid}/messages`.
 *  - **Project** conversations live in the canonical SolSpire project
 *    conversation record. Each turn is written through
 *    `append_conversation_turn`, which composes the project record, the
 *    Knowledge OS note and the project activity event.
 *
 * The project-scoped stream passes an empty session id on purpose: the bridge
 * is the writer for that scope, so the Oracle must not also archive the same
 * turn into the thread. This keeps one durable copy per turn.
 */
import {
  ApiError,
  appendProjectTurn,
  apiRequest,
  createProjectConversation,
  endpoints,
  ensureProjectConversation,
  listProjectConversations,
  streamArkana,
} from "../canonical";
import type { ArkanaMessage, ArkanaProvenance, ProjectConversation } from "../canonical";
import {
  forgetConversation,
  getActiveConversation,
  metaForSession,
  newSessionId,
  readConversations,
  rememberConversation,
  setActiveConversation,
  titleFromMessage,
  updateConversation,
  type ConversationMeta,
  type MetaStorage,
} from "./sessionStore";

export type ConversationSource = "knowledge" | "project";

export interface ConversationSummary {
  id: string;
  title: string;
  projectId: string | null;
  source: ConversationSource;
  /** Milliseconds since epoch, or 0 when the server did not report one. */
  updatedAt: number;
  /** True for a just-created conversation with no server thread yet. */
  isNew?: boolean;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt?: string | null;
}

export interface TurnKnowledgeState {
  status: string;
  threadUuid?: string | null;
  noteUuid?: string | null;
  duplicate?: boolean;
}

export interface SendTurnResult {
  reply: string;
  provenance: ArkanaProvenance;
  memory: Record<string, unknown>;
  /** Present only for project-scoped turns, reported by the bridge verbatim. */
  knowledge?: TurnKnowledgeState;
}

export interface SendTurnHandlers {
  onStatus?: (label: string) => void;
  onDelta?: (text: string) => void;
  signal?: AbortSignal;
}

export function isAbortError(error: unknown): boolean {
  if (error instanceof DOMException && error.name === "AbortError") return true;
  return error instanceof Error && error.name === "AbortError";
}

/** The Knowledge OS project table uses integer ids; a UUID is not one. */
export function numericProjectId(projectId: string | null | undefined): number | null {
  if (!projectId) return null;
  if (!/^\d+$/.test(projectId.trim())) return null;
  const parsed = Number(projectId);
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : null;
}

function record(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function text(value: unknown, max = 20000): string {
  return typeof value === "string" ? value.slice(0, max) : "";
}

function timestamp(value: unknown): number {
  if (typeof value === "number" && Number.isFinite(value)) {
    // Project records report epoch seconds; client records use milliseconds.
    return value > 0 && value < 1e12 ? value * 1000 : value;
  }
  if (typeof value === "string") {
    const parsed = Date.parse(value);
    if (Number.isFinite(parsed)) return parsed;
  }
  return 0;
}

interface ThreadRow {
  uuid: string;
  title: string;
  updatedAt: number;
}

/** Parse `GET /api/commune/threads`. Malformed rows are dropped, not trusted. */
export function readThreads(payload: unknown): ThreadRow[] {
  const rows = Array.isArray(record(payload)?.threads) ? (record(payload)?.threads as unknown[]) : [];
  return rows
    .map((row) => {
      const item = record(row);
      if (!item) return null;
      const uuid = text(item.uuid ?? item.id, 200);
      if (!uuid) return null;
      return {
        uuid,
        title: text(item.title, 200) || "Conversation",
        updatedAt: timestamp(item.updated_at ?? item.created_at),
      };
    })
    .filter((row): row is ThreadRow => row !== null);
}

/** Parse `GET /api/commune/threads/{uuid}/messages`. */
export function readThreadMessages(payload: unknown): ChatMessage[] {
  const rows = Array.isArray(record(payload)?.messages) ? (record(payload)?.messages as unknown[]) : [];
  return rows
    .map((row, index) => {
      const item = record(row);
      if (!item) return null;
      const content = text(item.content);
      if (!content) return null;
      const role = item.role === "arkana" || item.role === "assistant" ? "assistant" : "user";
      return {
        id: `server-${index}`,
        role,
        content,
        createdAt: typeof item.created_at === "string" ? item.created_at : null,
      } as ChatMessage;
    })
    .filter((row): row is ChatMessage => row !== null);
}

function projectMessages(conversation: ProjectConversation): ChatMessage[] {
  return conversation.messages
    .filter((turn) => turn.content.trim().length > 0)
    .map((turn, index) => ({
      id: turn.id || `${conversation.id}-${index}`,
      role: turn.role === "arkana" || turn.role === "assistant" ? "assistant" : "user",
      content: turn.content,
      createdAt: turn.ts ? new Date(turn.ts).toISOString() : null,
    }));
}

function rememberProjectConversation(
  conversation: ProjectConversation,
  storage?: MetaStorage,
): void {
  rememberConversation(
    {
      sessionId: conversation.id,
      title: conversation.title || "Project conversation",
      projectId: conversation.project_id || null,
      createdAt: timestamp(conversation.created_at),
      updatedAt: timestamp(conversation.updated_at),
    },
    storage,
  );
}

function summaryFromProject(conversation: ProjectConversation): ConversationSummary {
  return {
    id: conversation.id,
    title: conversation.title || "Project conversation",
    projectId: conversation.project_id || null,
    source: "project",
    updatedAt: timestamp(conversation.updated_at),
  };
}

/**
 * List the conversations for a scope.
 *
 * Project scope reads the canonical project record. General scope reads the
 * Knowledge OS threads and merges the local identity registry (which supplies
 * titles and project bindings but never message content).
 */
async function fetchThreads(): Promise<ThreadRow[]> {
  return readThreads(await apiRequest<unknown>(endpoints.arkanaThreads));
}

export async function listConversations(
  projectId: string | null,
  storage?: MetaStorage,
): Promise<ConversationSummary[]> {
  if (projectId) {
    const conversations = await listProjectConversations(projectId);
    return conversations
      .filter((conversation) => conversation.status !== "archived")
      .map(summaryFromProject)
      .sort((a, b) => b.updatedAt - a.updatedAt);
  }

  const payload = await apiRequest<unknown>(endpoints.arkanaThreads);
  const allLocal = readConversations(storage);
  const projectThreadIds = new Set(
    allLocal.filter((row) => row.projectId !== null).map((row) => row.sessionId),
  );
  const local = allLocal.filter((row) => !row.projectId);
  const byId = new Map<string, ConversationMeta>(local.map((row) => [row.sessionId, row]));
  // General Arkana sessions use the canonical `sess_*` id. A project
  // conversation's Knowledge OS thread uses the conversation UUID instead, and
  // the thread table does not tag it with a project. Excluding non-`sess_`
  // threads (and any locally known project conversation) keeps one project's
  // conversation out of the general history.
  const threads = readThreads(payload).filter(
    (thread) => !projectThreadIds.has(thread.uuid) && (thread.uuid.startsWith("sess_") || byId.has(thread.uuid)),
  );
  const seen = new Set<string>();

  const merged: ConversationSummary[] = threads.map((thread) => {
    seen.add(thread.uuid);
    const meta = byId.get(thread.uuid);
    return {
      id: thread.uuid,
      title: meta?.title || thread.title,
      projectId: null,
      source: "knowledge",
      updatedAt: thread.updatedAt || meta?.updatedAt || 0,
      isNew: false,
    };
  });

  for (const meta of local) {
    if (seen.has(meta.sessionId)) continue;
    merged.push({
      id: meta.sessionId,
      title: meta.title,
      projectId: null,
      source: "knowledge",
      updatedAt: meta.updatedAt,
      isNew: true,
    });
  }

  return merged.sort((a, b) => b.updatedAt - a.updatedAt);
}

/** Read one conversation's messages from its canonical store. */
export async function loadMessages(conversation: ConversationSummary): Promise<ChatMessage[]> {
  if (conversation.source === "project") {
    const projectId = conversation.projectId;
    if (!projectId) throw new Error("The project conversation is missing its project binding.");
    const conversations = await listProjectConversations(projectId);
    const found = conversations.find((item) => item.id === conversation.id);
    if (!found) throw new Error("The project conversation could not be read.");
    return projectMessages(found);
  }
  if (conversation.isNew) return [];
  try {
    const payload = await apiRequest<unknown>(
      `${endpoints.arkanaThreads}/${encodeURIComponent(conversation.id)}/messages`,
    );
    return readThreadMessages(payload);
  } catch (caught) {
    // A conversation that has not had a turn has no thread yet. The server
    // reports that as 404 "Thread not found"; that is an empty history, not a
    // failure. Any other error still surfaces.
    if (caught instanceof ApiError && caught.status === 404) return [];
    throw caught;
  }
}

/** Create a new conversation in the current scope. */
export async function createConversation(
  projectId: string | null,
  title = "New conversation",
  storage?: MetaStorage,
): Promise<ConversationSummary> {
  if (projectId) {
    const conversation = await createProjectConversation(projectId, title);
    rememberProjectConversation(conversation, storage);
    return summaryFromProject(conversation);
  }
  const sessionId = newSessionId();
  const now = Date.now();
  rememberConversation(
    { sessionId, title, projectId: null, createdAt: now, updatedAt: now },
    storage,
  );
  setActiveConversation(null, sessionId, storage);
  return { id: sessionId, title, projectId: null, source: "knowledge", updatedAt: now, isNew: true };
}

/**
 * Resolve the conversation a scope should open.
 *
 * Project scope reuses the most recent project conversation and only creates
 * one when none exists, so a reload finds the same thread. General scope
 * reuses the remembered conversation when it is still readable, otherwise the
 * most recent one, otherwise a fresh empty conversation.
 */
export async function ensureConversation(
  projectId: string | null,
  projectName: string | null,
  storage?: MetaStorage,
): Promise<ConversationSummary> {
  if (projectId) {
    const conversation = await ensureProjectConversation(
      projectId,
      `${projectName?.trim() || "Project"} conversation`,
    );
    rememberProjectConversation(conversation, storage);
    return summaryFromProject(conversation);
  }

  const remembered = getActiveConversation(null, storage);
  if (remembered) {
    const meta = metaForSession(remembered, "Conversation", storage);
    const serverIds = new Set((await fetchThreads()).map((thread) => thread.uuid));
    return {
      id: meta.sessionId,
      title: meta.title,
      projectId: null,
      source: "knowledge",
      updatedAt: meta.updatedAt,
      // A locally remembered conversation that has not had a turn has no
      // server thread yet; reading its messages would be a guaranteed 404.
      isNew: !serverIds.has(remembered),
    };
  }

  const existing = await listConversations(null, storage);
  if (existing.length > 0) return existing[0];
  return createConversation(null, "New conversation", storage);
}

export function rememberTurn(
  conversation: ConversationSummary,
  firstUserMessage: string,
  storage?: MetaStorage,
): void {
  const now = Date.now();
  if (conversation.source === "project") return;
  const meta = metaForSession(conversation.id, titleFromMessage(firstUserMessage), storage);
  rememberConversation(
    {
      ...meta,
      title: meta.createdAt === 0 ? titleFromMessage(firstUserMessage) : meta.title,
      updatedAt: now,
      projectId: null,
    },
    storage,
  );
}

export function setConversationActive(
  conversation: ConversationSummary,
  storage?: MetaStorage,
): void {
  setActiveConversation(conversation.projectId, conversation.id, storage);
}

/** Rename a general conversation. Project titles are server-owned. */
export function renameConversation(
  conversation: ConversationSummary,
  title: string,
  storage?: MetaStorage,
): void {
  if (conversation.source === "project") return;
  updateConversation(conversation.id, { title, updatedAt: Date.now() }, storage);
}

/**
 * Delete a general conversation and its canonical thread.
 *
 * Project conversations are archived through the project record; deleting one
 * here would leave the project's own history pointing at a missing thread, so
 * that scope is refused rather than silently degraded.
 *
 * A thread that is already gone counts as deleted: the caller's intent is
 * "this conversation is gone", and a retry after a partial failure must not
 * fail on the second call.
 */
export async function deleteConversation(
  conversation: ConversationSummary,
  storage?: MetaStorage,
): Promise<void> {
  if (conversation.source === "project") {
    throw new Error(
      "Project conversations are archived from the project record, not deleted from the general history.",
    );
  }
  forgetConversation(conversation.id, storage);
  if (conversation.isNew) return;
  try {
    await apiRequest<unknown>(`${endpoints.arkanaThreads}/${encodeURIComponent(conversation.id)}`, {
      method: "DELETE",
    });
  } catch (caught) {
    if (caught instanceof ApiError && caught.status === 404) return;
    throw caught;
  }
}

/**
 * Send one turn and persist it in the conversation's canonical store.
 *
 * The reply is streamed when the backend serves SSE; the shared helper falls
 * back to the JSON contract on 404/501. A persistence failure is thrown with
 * the reply attached so the caller can keep the visible answer and report the
 * degraded state instead of claiming continuity.
 */
export async function sendTurn(args: {
  conversation: ConversationSummary;
  message: string;
  history: ChatMessage[];
  handlers?: SendTurnHandlers;
  storage?: MetaStorage;
}): Promise<SendTurnResult> {
  const { conversation, message, handlers = {}, storage } = args;
  const history: ArkanaMessage[] = args.history
    .filter((turn) => turn.content.trim().length > 0)
    .slice(-10)
    .map((turn) => ({ role: turn.role, content: turn.content }));

  const projectId = conversation.projectId;
  const numeric = numericProjectId(projectId);
  const streamProject = numeric ? String(numeric) : undefined;

  const result =
    conversation.source === "project" && projectId
      ? await streamArkana(message, history, handlers, streamProject, "")
      : await streamArkana(message, history, handlers, undefined, conversation.id);

  let knowledge: TurnKnowledgeState | undefined;
  if (conversation.source === "project" && projectId) {
    const userTurn = await appendProjectTurn(projectId, conversation.id, "user", message);
    const assistantTurn = await appendProjectTurn(projectId, conversation.id, "arkana", result.reply);
    knowledge = {
      status: assistantTurn.knowledge.status,
      threadUuid: assistantTurn.knowledge.thread_uuid,
      noteUuid: assistantTurn.knowledge.note_uuid,
      duplicate: assistantTurn.knowledge.duplicate,
    };
    void userTurn;
  } else {
    rememberTurn(conversation, message, storage);
  }

  return {
    reply: result.reply,
    provenance: result.provenance,
    memory: result.memory,
    knowledge,
  };
}

export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.kind === "NETWORK_ERROR") return "Arkadia is unreachable. The reply was not sent.";
    if (error.kind === "AUTH_REQUIRED") return "Your session is no longer accepted by Arkadia.";
    if (error.kind === "SERVER_ERROR") return `The backend reported a failure: ${error.message}`;
    return error.message;
  }
  return error instanceof Error ? error.message : "Arkana could not complete this request.";
}
