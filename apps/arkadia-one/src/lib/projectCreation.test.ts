import { describe, expect, it } from "vitest";
import { ApiError } from "../../../../web/arkadia_console/src/lib/apiClient";
import {
  PROJECT_DESCRIPTION_MAX,
  PROJECT_NAME_MAX,
  describeProjectCreationError,
  validateProjectDraft,
} from "./projectCreation";

describe("project draft validation", () => {
  it("requires a non-blank name", () => {
    expect(validateProjectDraft("", "")).toBe("Enter a project name.");
    expect(validateProjectDraft("   ", "")).toBe("Enter a project name.");
  });

  it("enforces the server's name and description limits", () => {
    expect(validateProjectDraft("x".repeat(PROJECT_NAME_MAX + 1), "")).toContain("200");
    expect(validateProjectDraft("ok", "x".repeat(PROJECT_DESCRIPTION_MAX + 1))).toContain("1000");
    expect(validateProjectDraft("x".repeat(PROJECT_NAME_MAX), "x".repeat(PROJECT_DESCRIPTION_MAX))).toBeNull();
  });
});

describe("project creation error mapping", () => {
  const error = (kind: ApiError["kind"], message = "detail") =>
    new ApiError(message, { kind, path: "/solspire/projects" });

  it("distinguishes authentication, authorization and validation", () => {
    expect(describeProjectCreationError(error("AUTH_REQUIRED"))).toContain("Sign in again");
    expect(describeProjectCreationError(error("FORBIDDEN"))).toContain("not authorized");
    expect(describeProjectCreationError(error("BAD_REQUEST", "Project name must not be empty"))).toContain(
      "Project name must not be empty",
    );
  });

  it("does not claim success on transport failures", () => {
    expect(describeProjectCreationError(error("NETWORK_ERROR"))).toContain("could not confirm");
    expect(describeProjectCreationError(error("SERVER_ERROR"))).toContain("could not confirm");
    expect(describeProjectCreationError(new Error("boom"))).toContain("not confirmed");
  });
});
