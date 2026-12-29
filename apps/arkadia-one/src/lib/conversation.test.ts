import { afterEach, describe, expect, it, vi } from "vitest";
import {
  deleteConversation,
  ensureConversation,
  listConversations,
  loadMessages,
  numericProjectId,
  readThreadMessages,
  readThreads,
  sendTurn,
  type ConversationSummary,
} from "./conversation";
import { createMemoryStorage, readConversations, rememberConversation } from "./sessionStore";

function sse(events: unknown[]): Response {
  const body = events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join("");
  return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

function json(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

describe("conversation contract readers", () => {
  it("only treats integer ids as Knowledge OS project ids", () => {
    expect(numericProjectId("42")).toBe(42);
    expect(numericProjectId("PRJ-1")).toBeNull();
    expect(numericProjectId("11111111-1111-1111-1111-111111111111")).toBeNull();
    expect(numericProjectId(null)).toBeNull();
  });

  it("reads thread lists and messages without inventing turns", () => {
    expect(readThreads({ threads: [{ uuid: "t1", title: "One", updated_at: "2026-01-01T00:00:00Z" }] })).toEqual([
      { uuid: "t1", title: "One", updatedAt: Date.parse("2026-01-01T00:00:00Z") },
    ]);
    expect(readThreads({})).toEqual([]);
    const messages = readThreadMessages({
      messages: [
        { role: "user", content: "hi" },
        { role: "arkana", content: "hello" },
        { role: "user", content: "" },
      ],
    });
    expect(messages.map((message) => message.role)).toEqual(["user", "assistant"]);
    expect(messages).toHaveLength(2);
  });
});

describe("conversation reads", () => {
  it("treats a not-yet-created thread as empty history", async () => {
    const conversation: ConversationSummary = {
      id: "sess-new",
      title: "New",
      projectId: null,
      source: "knowledge",
      updatedAt: 1,
      isNew: true,
    };
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    expect(await loadMessages(conversation)).toEqual([]);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("treats a 404 thread as empty but keeps other failures visible", async () => {
    const conversation: ConversationSummary = {
      id: "sess-404",
      title: "Missing",
      projectId: null,
      source: "knowledge",
      updatedAt: 1,
    };
    vi.stubGlobal("fetch", vi.fn(async () => json({ detail: "Thread not found" }, 404)));
    expect(await loadMessages(conversation)).toEqual([]);

    vi.stubGlobal("fetch", vi.fn(async () => json({ detail: "boom" }, 500)));
    await expect(loadMessages(conversation)).rejects.toBeTruthy();
  });
});

describe("conversation scope", () => {
  it("merges server threads with local identifiers for general scope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json({ threads: [{ uuid: "sess_server_1", title: "Server title", updated_at: "2026-01-01T00:00:00Z" }] })),
    );
    const storage = createMemoryStorage();
    rememberConversation(
      { sessionId: "local-1", title: "Local only", projectId: null, createdAt: 1, updatedAt: 2 },
      storage,
    );
    const list = await listConversations(null, storage);
    expect(list.map((item) => item.id).sort()).toEqual(["local-1", "sess_server_1"]);
    expect(list.find((item) => item.id === "sess_server_1")?.source).toBe("knowledge");
    expect(list.find((item) => item.id === "sess_server_1")?.isNew).toBe(false);
    expect(list.find((item) => item.id === "local-1")?.isNew).toBe(true);
  });

  it("normalises epoch-second timestamps to milliseconds", () => {
    const rows = readThreads({ threads: [{ uuid: "sess_1", title: "One", updated_at: 1797461439 }] });
    expect(rows[0].updatedAt).toBe(1797461439000);
  });

  it("keeps project conversation threads out of general history", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        json({
          threads: [
            { uuid: "sess_general_1", title: "General", updated_at: "2026-01-01T00:00:00Z" },
            { uuid: "001d3424-7d2d-4099-8b1c-15103b2a91f1", title: "Project", updated_at: "2026-01-02T00:00:00Z" },
          ],
        }),
      ),
    );
    const list = await listConversations(null, createMemoryStorage());
    expect(list.map((item) => item.id)).toEqual(["sess_general_1"]);
  });

  it("reuses the remembered general conversation and marks an unused one as new", async () => {
    const storage = createMemoryStorage();
    rememberConversation(
      { sessionId: "remembered", title: "Keep me", projectId: null, createdAt: 1, updatedAt: 5 },
      storage,
    );
    const { setActiveConversation } = await import("./sessionStore");
    setActiveConversation(null, "remembered", storage);
    vi.stubGlobal("fetch", vi.fn(async () => json({ threads: [] })));
    const conversation = await ensureConversation(null, null, storage);
    expect(conversation.id).toBe("remembered");
    expect(conversation.isNew).toBe(true);
  });

  it("does not mark a remembered conversation as new when the server holds its thread", async () => {
    const storage = createMemoryStorage();
    rememberConversation(
      { sessionId: "remembered", title: "Keep me", projectId: null, createdAt: 1, updatedAt: 5 },
      storage,
    );
    const { setActiveConversation } = await import("./sessionStore");
    setActiveConversation(null, "remembered", storage);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json({ threads: [{ uuid: "remembered", title: "Server", updated_at: "2026-01-01T00:00:00Z" }] })),
    );
    const conversation = await ensureConversation(null, null, storage);
    expect(conversation.isNew).toBe(false);
  });
});

describe("turn dispatch", () => {
  it("streams a general turn with the conversation session id", async () => {
    const calls: Array<{ url: string; body: Record<string, unknown> }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : {} });
        return sse([
          { type: "status", label: "synthesising" },
          { type: "delta", text: "Hello " },
          { type: "delta", text: "world" },
          { type: "done", reply: "Hello world", resonance: 0.8, sources: [{ title: "Note" }], memory: { thread_id: 7 } },
        ]);
      }),
    );
    const conversation: ConversationSummary = {
      id: "sess-general",
      title: "General",
      projectId: null,
      source: "knowledge",
      updatedAt: 1,
    };
    const deltas: string[] = [];
    const result = await sendTurn({
      conversation,
      message: "hello",
      history: [],
      handlers: { onDelta: (text) => deltas.push(text) },
    });
    expect(deltas.join("")).toBe("Hello world");
    expect(result.reply).toBe("Hello world");
    expect(result.provenance.sources[0]).toMatchObject({ title: "Note" });
    const streamCall = calls.find((call) => call.url.includes("/api/commune/resonance/stream"));
    expect(streamCall?.body.session_id).toBe("sess-general");
  });

  it("persists a project turn through the canonical bridge with no Oracle archive", async () => {
    const calls: Array<{ url: string; body: Record<string, unknown> }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : {} });
        if (url.includes("/conversations/conv-1/messages")) {
          return json({ ok: true, message: { conversation_id: "conv-1", role: "x", content: "y" }, knowledge: { status: "ingested" } });
        }
        return sse([{ type: "done", reply: "Project answer", resonance: 0.5, sources: [], memory: {} }]);
      }),
    );
    const conversation: ConversationSummary = {
      id: "conv-1",
      title: "Project",
      projectId: "42",
      source: "project",
      updatedAt: 1,
    };
    const result = await sendTurn({ conversation, message: "do it", history: [] });
    expect(result.reply).toBe("Project answer");
    expect(result.knowledge?.status).toBe("ingested");
    const streamCall = calls.find((call) => call.url.includes("/resonance/stream"));
    expect(streamCall?.body.session_id).toBe("");
    expect(streamCall?.body.project_id).toBe("42");
    const appends = calls.filter((call) => call.url.includes("/conversations/conv-1/messages"));
    expect(appends).toHaveLength(2);
    expect(appends[0].body.role).toBe("user");
    expect(appends[1].body.role).toBe("arkana");
  });
});

describe("conversation deletion", () => {
  it("deletes the canonical thread and forgets the local identity", async () => {
    const calls: Array<{ url: string; method: string }> = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push({ url: String(input), method: String(init?.method ?? "GET") });
        return json({ deleted: true, deleted_notes: 2 });
      }),
    );
    const storage = createMemoryStorage();
    rememberConversation({ sessionId: "sess-1", title: "One", projectId: null, createdAt: 1, updatedAt: 1 }, storage);
    const conversation: ConversationSummary = {
      id: "sess-1",
      title: "One",
      projectId: null,
      source: "knowledge",
      updatedAt: 1,
    };

    await deleteConversation(conversation, storage);

    expect(calls).toEqual([{ url: expect.stringContaining("/api/commune/threads/sess-1"), method: "DELETE" }]);
    expect(readConversations(storage)).toEqual([]);
  });

  it("treats an already-deleted thread as deleted", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json({ detail: "Thread not found" }, 404)),
    );
    const conversation: ConversationSummary = {
      id: "sess-gone",
      title: "Gone",
      projectId: null,
      source: "knowledge",
      updatedAt: 1,
    };
    await expect(deleteConversation(conversation, createMemoryStorage())).resolves.toBeUndefined();
  });

  it("surfaces a refusal instead of reporting success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => json({ detail: "This conversation is part of the Knowledge OS." }, 409)),
    );
    const conversation: ConversationSummary = {
      id: "sess-knowledge",
      title: "Knowledge",
      projectId: null,
      source: "knowledge",
      updatedAt: 1,
    };
    await expect(deleteConversation(conversation, createMemoryStorage())).rejects.toThrow(/Knowledge OS/);
  });

  it("never deletes a conversation it does not own the record for", async () => {
    const fetchSpy = vi.fn(async () => json({}));
    vi.stubGlobal("fetch", fetchSpy);
    const projectConversation: ConversationSummary = {
      id: "conv-1",
      title: "Project",
      projectId: "42",
      source: "project",
      updatedAt: 1,
    };
    await expect(deleteConversation(projectConversation, createMemoryStorage())).rejects.toThrow(/archived/);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("does not call the server for a conversation that never had a thread", async () => {
    const fetchSpy = vi.fn(async () => json({}));
    vi.stubGlobal("fetch", fetchSpy);
    const fresh: ConversationSummary = {
      id: "sess-new",
      title: "New conversation",
      projectId: null,
      source: "knowledge",
      updatedAt: 1,
      isNew: true,
    };
    await deleteConversation(fresh, createMemoryStorage());
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
