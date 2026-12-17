/**
 * Project creation form rules.
 *
 * These are the user-facing checks that run before the canonical POST. They
 * mirror the server's limits; the server remains the authority and repeats the
 * validation. Nothing here creates a project or predicts success.
 */
import { ApiError } from "../canonical";

export const PROJECT_NAME_MAX = 200;
export const PROJECT_DESCRIPTION_MAX = 1000;

/** Return a user-facing validation message, or null when the draft is valid. */
export function validateProjectDraft(name: string, description: string): string | null {
  const trimmedName = name.trim();
  if (!trimmedName) return "Enter a project name.";
  if (trimmedName.length > PROJECT_NAME_MAX) {
    return `Project name must be ${PROJECT_NAME_MAX} characters or fewer.`;
  }
  if (description.trim().length > PROJECT_DESCRIPTION_MAX) {
    return `Project description must be ${PROJECT_DESCRIPTION_MAX} characters or fewer.`;
  }
  return null;
}

/** Turn a canonical transport/validation failure into a truthful user message. */
export function describeProjectCreationError(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.kind) {
      case "AUTH_REQUIRED":
        return "Your session is no longer authenticated. Sign in again.";
      case "FORBIDDEN":
        return "This identity is not authorized to create projects.";
      case "BAD_REQUEST":
      case "UNPROCESSABLE":
        return error.message || "The project details were rejected.";
      case "RATE_LIMITED":
        return "Project creation is temporarily rate-limited. Try again shortly.";
      case "NETWORK_ERROR":
      case "SERVER_ERROR":
        return "The backend could not confirm creation. Refresh the project list before retrying.";
      default:
        return `Project creation failed: ${error.message}`;
    }
  }
  return "Project creation failed. The project was not confirmed.";
}
