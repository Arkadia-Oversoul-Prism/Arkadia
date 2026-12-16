/**
 * Conversation identity registry.
 *
 * This module stores *identifiers and working context only*: a conversation's
 * canonical session/thread id, a title, its project binding and timestamps. It
 * never stores message content — every message is read back from the canonical
 * service (`/api/commune/threads` or the SolSpire project conversation record).
 *
 * Keeping the registry client-side mirrors the canonical project selection: a
 * choice the user made is remembered across a reload and then re-validated
 * against live server data. It is not a second chat-history store.
 */

export interface ConversationMeta {
  /** The canonical session id (also the Knowledge OS thread uuid). */
  sessionId: string;
  title: string;
  /** Canonical project id this conversation is scoped to, or null. */
  projectId: string | null;
  createdAt: number;
  updatedAt: number;
}

export interface MetaStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

const REGISTRY_KEY = "arkadia_one.conversations.v1";
const ACTIVE_KEY_PREFIX = "arkadia_one.activeConversation.v1:";

/** An in-memory storage usable in tests and in browsers without localStorage. */
export function createMemoryStorage(seed: Record<string, string> = {}): MetaStorage {
  const map = new Map<string, string>(Object.entries(seed));
  return {
    getItem: (key) => (map.has(key) ? (map.get(key) as string) : null),
    setItem: (key, value) => {
      map.set(key, value);
    },
    removeItem: (key) => {
      map.delete(key);
    },
  };
}

function defaultStorage(): MetaStorage {
  if (typeof window !== "undefined" && window.localStorage) return window.localStorage;
  return createMemoryStorage();
}

/** A collision-resistant conversation session id (the backend treats it as an opaque key). */
export function newSessionId(now: number = Date.now(), random: () => number = Math.random): string {
  return `sess_${now.toString(36)}_${random().toString(36).slice(2, 10)}`;
}

/** Derive a short, human title from the first user message. */
export function titleFromMessage(message: string, max = 64): string {
  const firstLine = message.replace(/\s+/g, " ").trim();
  if (!firstLine) return "New conversation";
  return firstLine.length > max ? `${firstLine.slice(0, max - 1)}…` : firstLine;
}

function isMeta(value: unknown): value is ConversationMeta {
  if (typeof value !== "object" || value === null) return false;
  const row = value as Record<string, unknown>;
  return (
    typeof row.sessionId === "string" &&
    row.sessionId.length > 0 &&
    typeof row.title === "string" &&
    (typeof row.projectId === "string" || row.projectId === null) &&
    typeof row.createdAt === "number" &&
    typeof row.updatedAt === "number"
  );
}

/** Read the registry, dropping malformed rows rather than trusting them. */
export function readConversations(storage: MetaStorage = defaultStorage()): ConversationMeta[] {
  try {
    const raw = storage.getItem(REGISTRY_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(isMeta).sort((a, b) => b.updatedAt - a.updatedAt);
  } catch {
    return [];
  }
}

function writeConversations(list: ConversationMeta[], storage: MetaStorage): ConversationMeta[] {
  const sorted = [...list].sort((a, b) => b.updatedAt - a.updatedAt);
  try {
    storage.setItem(REGISTRY_KEY, JSON.stringify(sorted));
  } catch {
    // Storage unavailable (private mode): the registry is a convenience, not
    // the source of truth, so the in-memory list is still returned.
  }
  return sorted;
}

/** Insert or update one conversation, newest first. */
export function rememberConversation(
  meta: ConversationMeta,
  storage: MetaStorage = defaultStorage(),
): ConversationMeta[] {
  const existing = readConversations(storage).filter((row) => row.sessionId !== meta.sessionId);
  return writeConversations([meta, ...existing], storage);
}

/** Patch one conversation. A missing id is a no-op, never an invented row. */
export function updateConversation(
  sessionId: string,
  patch: Partial<Omit<ConversationMeta, "sessionId">>,
  storage: MetaStorage = defaultStorage(),
): ConversationMeta[] {
  const list = readConversations(storage);
  const next = list.map((row) =>
    row.sessionId === sessionId ? { ...row, ...patch, sessionId: row.sessionId } : row,
  );
  return writeConversations(next, storage);
}

export function forgetConversation(
  sessionId: string,
  storage: MetaStorage = defaultStorage(),
): ConversationMeta[] {
  return writeConversations(
    readConversations(storage).filter((row) => row.sessionId !== sessionId),
    storage,
  );
}

function activeKey(projectId: string | null): string {
  return `${ACTIVE_KEY_PREFIX}${projectId ?? "general"}`;
}

/** The remembered conversation for a scope (a project id, or "general"). */
export function getActiveConversation(
  projectId: string | null,
  storage: MetaStorage = defaultStorage(),
): string | null {
  try {
    const value = storage.getItem(activeKey(projectId));
    return value && value.trim() ? value : null;
  } catch {
    return null;
  }
}

export function setActiveConversation(
  projectId: string | null,
  sessionId: string | null,
  storage: MetaStorage = defaultStorage(),
): void {
  try {
    if (sessionId) storage.setItem(activeKey(projectId), sessionId);
    else storage.removeItem(activeKey(projectId));
  } catch {
    // Non-fatal: the in-memory selection still applies for this page.
  }
}

/**
 * The registry entry for a session, or a synthetic entry when the conversation
 * predates this registry (for example one created by another Arkadia surface).
 * A synthetic entry never claims a project binding.
 */
export function metaForSession(
  sessionId: string,
  fallbackTitle: string,
  storage: MetaStorage = defaultStorage(),
): ConversationMeta {
  const found = readConversations(storage).find((row) => row.sessionId === sessionId);
  if (found) return found;
  return {
    sessionId,
    title: fallbackTitle,
    projectId: null,
    createdAt: 0,
    updatedAt: 0,
  };
}
