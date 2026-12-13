/**
 * Project presentation rules.
 *
 * The canonical project contract is the source of truth for records. This
 * module only decides how to *display* them: missing names become a readable
 * fallback, duplicate names get a short stable discriminator, and the full
 * identifier stays available for technical disclosure. It never creates a
 * project, a description or a lifecycle status.
 */
import type { ProjectRef } from "../canonical";

export const UNNAMED_PROJECT_LABEL = "Untitled project";
export const UNREPORTED_STATUS_LABEL = "Status not reported";

/** Collapse whitespace and replace missing/blank names with a readable label. */
export function normalizeProjectName(name: unknown): string {
  if (typeof name !== "string") return UNNAMED_PROJECT_LABEL;
  const collapsed = name.replace(/\s+/g, " ").trim();
  return collapsed.length > 0 ? collapsed : UNNAMED_PROJECT_LABEL;
}

/** Keep the server's status verbatim; only replace a missing/blank value. */
export function normalizeProjectStatus(status: unknown): string {
  if (typeof status !== "string") return UNREPORTED_STATUS_LABEL;
  const trimmed = status.trim();
  return trimmed.length > 0 ? trimmed : UNREPORTED_STATUS_LABEL;
}

/** Keep a real description, but never invent one. */
export function normalizeProjectDescription(description: unknown): string | null {
  if (typeof description !== "string") return null;
  const collapsed = description.replace(/\s+/g, " ").trim();
  return collapsed.length > 0 ? collapsed : null;
}

/**
 * A short, stable discriminator for a project id.
 *
 * Short ids are shown as-is; long ids (for example UUIDs) contribute their
 * final six characters. The same id always produces the same suffix.
 */
export function shortProjectId(id: string): string {
  const cleaned = id.trim();
  if (!cleaned) return "unknown";
  if (cleaned.length <= 8) return cleaned;
  return cleaned.slice(-6);
}

export interface ProjectCard {
  project: ProjectRef;
  displayName: string;
  shortId: string;
  statusLabel: string;
  description: string | null;
  /** True when another visible project normalises to the same name. */
  duplicateName: boolean;
}

/**
 * Build one card per real project record, preserving order and identity.
 *
 * Duplicate detection is case-insensitive and uses the normalised name. Two
 * records with the same name remain two cards; the caller uses `duplicateName`
 * to show `shortId` and keep them distinguishable.
 */
export function buildProjectCards(rows: readonly ProjectRef[]): ProjectCard[] {
  const displayNames = rows.map((row) => normalizeProjectName(row.name));
  const nameCounts = new Map<string, number>();
  for (const name of displayNames) {
    const key = name.toLowerCase();
    nameCounts.set(key, (nameCounts.get(key) ?? 0) + 1);
  }

  return rows.map((project, index) => {
    const displayName = displayNames[index];
    return {
      project,
      displayName,
      shortId: shortProjectId(project.id),
      statusLabel: normalizeProjectStatus(project.status),
      description: normalizeProjectDescription(project.description),
      duplicateName: (nameCounts.get(displayName.toLowerCase()) ?? 0) > 1,
    };
  });
}
