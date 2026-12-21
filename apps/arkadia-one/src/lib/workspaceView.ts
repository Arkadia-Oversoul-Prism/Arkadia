/**
 * The workspace view model.
 *
 * Two destinations, one shell: the Arkana conversation and the selected
 * project's console. Project tools are tabs *inside* the project console, never
 * competing top-level navigation.
 */

export type WorkspaceView = "conversation" | "project";

export type ProjectTab =
  | "overview"
  | "files"
  | "knowledge"
  | "engineering"
  | "missions"
  | "artifacts"
  | "activity"
  | "settings"
  | "repositories";

export interface ProjectTabDefinition {
  id: ProjectTab;
  label: string;
  /** One-line description shown in the project overview. */
  summary: string;
}

export const PROJECT_TABS: ProjectTabDefinition[] = [
  { id: "overview", label: "Overview", summary: "Project identity, coordination state and entry points." },
  { id: "files", label: "Files", summary: "Upload, inspect and manage this project's stored files." },
  { id: "knowledge", label: "Knowledge", summary: "Search the canonical corpus and read the knowledge graph." },
  { id: "engineering", label: "Engineering Lab", summary: "Repository observation and recorded Lab sessions." },
  { id: "missions", label: "Missions", summary: "Create, authorize and review bounded read-only missions." },
  { id: "artifacts", label: "Artifacts", summary: "Solariun: structured work products from this conversation." },
  { id: "activity", label: "Activity & Evidence", summary: "The project's recorded events and the evidence trail." },
  { id: "settings", label: "Settings", summary: "Edit project identity, instructions, archive, restore or retire it." },
  { id: "repositories", label: "Repositories", summary: "Declare repositories and inspect access through your own GitHub connection." },
];

export function projectTabLabel(tab: ProjectTab): string {
  return PROJECT_TABS.find((entry) => entry.id === tab)?.label ?? "Overview";
}
