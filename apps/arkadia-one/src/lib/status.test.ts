import { describe, expect, it } from "vitest";
import {
  EXECUTION_CAPABILITIES,
  statusFromReadState,
  statusFromSessionState,
  statusTone,
} from "./status";

describe("workspace status vocabulary", () => {
  it("maps every canonical session state into the shared vocabulary", () => {
    expect(statusFromSessionState("PROPOSED")).toBe("Awaiting approval");
    expect(statusFromSessionState("AUTHORIZED")).toBe("Ready");
    expect(statusFromSessionState("QUEUED")).toBe("Running");
    expect(statusFromSessionState("RUNNING")).toBe("Running");
    expect(statusFromSessionState("VERIFYING")).toBe("Awaiting approval");
    expect(statusFromSessionState("READY_FOR_REVIEW")).toBe("Awaiting approval");
    expect(statusFromSessionState("REVISION_REQUIRED")).toBe("Awaiting approval");
    expect(statusFromSessionState("BLOCKED")).toBe("Blocked");
    expect(statusFromSessionState("FAILED")).toBe("Failed");
    expect(statusFromSessionState("COMPLETED")).toBe("Verified");
  });

  it("never reports an unknown or missing state as success", () => {
    expect(statusFromSessionState(undefined)).toBe("Unavailable");
    expect(statusFromSessionState(null)).toBe("Unavailable");
    expect(statusFromSessionState("SOMETHING_NEW")).toBe("Unavailable");
    expect(statusFromSessionState("")).toBe("Unavailable");
  });

  it("separates a refused read from an unavailable backend", () => {
    expect(statusFromReadState("ready")).toBe("Ready");
    expect(statusFromReadState("auth-required")).toBe("Blocked");
    expect(statusFromReadState("forbidden")).toBe("Blocked");
    expect(statusFromReadState("unavailable")).toBe("Unavailable");
    expect(statusFromReadState("error")).toBe("Unavailable");
    expect(statusFromReadState("nonsense")).toBe("Unavailable");
  });

  it("gives each status a distinct tone and keeps the boundary honest", () => {
    expect(statusTone("Verified")).toBe("success");
    expect(statusTone("Awaiting approval")).toBe("attention");
    expect(statusTone("Unavailable")).toBe("muted");
    expect(EXECUTION_CAPABILITIES).toEqual(["READ", "LIST", "GIT_STATUS"]);
  });
});
