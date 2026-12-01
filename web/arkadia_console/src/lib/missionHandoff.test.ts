/**
 * The instruction → mission handoff.
 *
 * These tests pin the one property that matters: a handoff carries a *draft*
 * and never creates, authorizes or executes anything. The loop the mandate
 * asks for — one instruction becomes a persistent mission — is closed by the
 * operator pressing three buttons, not by the handoff pressing them.
 */
import { describe, expect, it, beforeEach, vi } from "vitest";
import {
  clearMissionDraft,
  proposeMission,
  readMissionDraft,
  targetsFromInstruction,
} from "./missionHandoff";

const UID = "operator-1";

beforeEach(() => {
  window.sessionStorage.clear();
  vi.useRealTimers();
});

describe("proposeMission", () => {
  it("writes a draft the same identity can read back", () => {
    proposeMission("Add a health endpoint to api/main.py", ["api/main.py"], UID, "arkana");
    const draft = readMissionDraft(UID);
    expect(draft).not.toBeNull();
    expect(draft!.objective).toBe("Add a health endpoint to api/main.py");
    expect(draft!.targets).toEqual(["api/main.py"]);
    expect(draft!.from).toBe("arkana");
  });

  it("keeps the instruction verbatim — no summarising, no cleanup", () => {
    const instruction = "  Unify Arkana, Engineering Lab and Workspace into one interface.  ";
    proposeMission(instruction, [], UID, "arkana");
    expect(readMissionDraft(UID)!.objective).toBe(instruction.trim());
  });

  it("refuses an empty instruction", () => {
    expect(proposeMission("   ", [], UID, "arkana")).toBeNull();
    expect(readMissionDraft(UID)).toBeNull();
  });

  it("drops blank targets rather than persisting them", () => {
    proposeMission("do the thing", ["api/main.py", "  ", ""], UID, "arkana");
    expect(readMissionDraft(UID)!.targets).toEqual(["api/main.py"]);
  });
});

describe("readMissionDraft", () => {
  it("does not offer one identity's draft to another", () => {
    proposeMission("operator one's intent", [], UID, "arkana");
    expect(readMissionDraft("operator-2")).toBeNull();
  });

  it("returns null when no identity is known", () => {
    proposeMission("intent", [], UID, "arkana");
    expect(readMissionDraft(null)).toBeNull();
  });

  it("expires a stale draft instead of pre-filling a form days later", () => {
    proposeMission("stale intent", [], UID, "arkana");
    const realNow = Date.now();
    vi.useFakeTimers();
    vi.setSystemTime(realNow + 31 * 60 * 1000);
    expect(readMissionDraft(UID)).toBeNull();
    vi.useRealTimers();
  });

  it("rejects a payload that is not the shape this version writes", () => {
    window.sessionStorage.setItem(
      "arkadia.mission.draft.v1",
      JSON.stringify({ v: 2, objective: "x", targets: [], uid: UID, at: Date.now(), from: "arkana" }),
    );
    expect(readMissionDraft(UID)).toBeNull();
  });

  it("rejects malformed JSON rather than throwing", () => {
    window.sessionStorage.setItem("arkadia.mission.draft.v1", "{not json");
    expect(readMissionDraft(UID)).toBeNull();
  });
});

describe("clearMissionDraft", () => {
  it("consumes the draft so a reload does not re-apply it", () => {
    proposeMission("intent", [], UID, "arkana");
    clearMissionDraft();
    expect(readMissionDraft(UID)).toBeNull();
  });
});

describe("targetsFromInstruction", () => {
  it("pulls a path the instruction names", () => {
    expect(targetsFromInstruction("fix the bug in api/main.py")).toEqual(["api/main.py"]);
  });

  it("pulls a slash-separated path", () => {
    expect(targetsFromInstruction("look at web/arkadia_console/src/App.tsx")).toEqual([
      "web/arkadia_console/src/App.tsx",
    ]);
  });

  it("invents nothing when the instruction names no path", () => {
    expect(targetsFromInstruction("make the console feel faster")).toEqual([]);
  });

  it("does not treat an ordinary word as a path", () => {
    expect(targetsFromInstruction("please improve the onboarding flow")).toEqual([]);
  });

  it("deduplicates a path named twice", () => {
    expect(targetsFromInstruction("api/main.py and again api/main.py")).toEqual(["api/main.py"]);
  });
});
