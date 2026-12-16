import { describe, expect, it } from "vitest";
import {
  createMemoryStorage,
  forgetConversation,
  getActiveConversation,
  metaForSession,
  newSessionId,
  readConversations,
  rememberConversation,
  setActiveConversation,
  titleFromMessage,
  updateConversation,
} from "./sessionStore";

describe("conversation registry", () => {
  it("mints distinct session ids and titles", () => {
    let seed = 0;
    const random = () => {
      seed += 1;
      return seed / 10;
    };
    expect(newSessionId(1000, random)).not.toBe(newSessionId(1000, random));
    expect(titleFromMessage("  Plan   the next review  ")).toBe("Plan the next review");
    expect(titleFromMessage("")).toBe("New conversation");
    expect(titleFromMessage("x".repeat(100)).endsWith("…")).toBe(true);
  });

  it("remembers, updates and forgets identifiers only", () => {
    const storage = createMemoryStorage();
    rememberConversation(
      { sessionId: "s1", title: "One", projectId: null, createdAt: 1, updatedAt: 2 },
      storage,
    );
    rememberConversation(
      { sessionId: "s2", title: "Two", projectId: "PRJ-1", createdAt: 3, updatedAt: 4 },
      storage,
    );
    expect(readConversations(storage).map((row) => row.sessionId)).toEqual(["s2", "s1"]);

    updateConversation("s1", { title: "Renamed", updatedAt: 9 }, storage);
    expect(readConversations(storage)[0]).toMatchObject({ sessionId: "s1", title: "Renamed" });

    forgetConversation("s2", storage);
    expect(readConversations(storage).map((row) => row.sessionId)).toEqual(["s1"]);
  });

  it("drops malformed registry rows instead of trusting them", () => {
    const storage = createMemoryStorage({
      "arkadia_one.conversations.v1": JSON.stringify([
        { sessionId: "ok", title: "Ok", projectId: null, createdAt: 1, updatedAt: 1 },
        { sessionId: "", title: "bad" },
        { nope: true },
      ]),
    });
    expect(readConversations(storage)).toHaveLength(1);
  });

  it("keeps the active conversation per scope", () => {
    const storage = createMemoryStorage();
    setActiveConversation(null, "general-1", storage);
    setActiveConversation("PRJ-1", "project-1", storage);
    expect(getActiveConversation(null, storage)).toBe("general-1");
    expect(getActiveConversation("PRJ-1", storage)).toBe("project-1");
    setActiveConversation(null, null, storage);
    expect(getActiveConversation(null, storage)).toBeNull();
  });

  it("never invents a project binding for an unknown session", () => {
    const meta = metaForSession("unknown", "Fallback", createMemoryStorage());
    expect(meta).toMatchObject({ sessionId: "unknown", title: "Fallback", projectId: null });
  });
});
