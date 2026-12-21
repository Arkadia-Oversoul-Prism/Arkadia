/**
 * The project console.
 *
 * Once a project is selected, its own navigation appears here — never in the
 * global rail. Tabs mount lazily and stay mounted once visited, so switching
 * between a mission, its files and its artifacts does not lose in-progress
 * state or re-issue every read.
 */
import { useEffect, useState } from "react";
import type { ProjectRef, WorkspaceRef } from "../../canonical";
import { PROJECT_TABS, type ProjectTab } from "../../lib/workspaceView";
import type { WorkspaceState } from "../../lib/useWorkspace";
import { MissionPanel } from "../MissionPanel";
import { FilesWorkspace } from "../files/FilesWorkspace";
import { EngineeringLens, KnowledgeLens } from "../capabilities/CapabilityLenses";
import { ActivityEvidence } from "./ActivityEvidence";
import { ArtifactsWorkspace } from "./ArtifactsWorkspace";
import { ProjectOverview } from "./ProjectOverview";
import { ProjectLifecyclePanel } from "../../../../../web/arkadia_console/src/components/projects/ProjectLifecyclePanel";
import { ProjectRepositoriesPanel } from "../../../../../web/arkadia_console/src/components/projects/ProjectRepositoriesPanel";
import { useProjectContext } from "../../canonical";
import "../../production-ux.css";

export function ProjectWorkspace({
  projectId,
  projectName,
  projectStatus,
  project,
  workspaceRef,
  uid,
  projects,
  onSelectProject,
  tab,
  onTab,
  workspace,
  isAuthenticated,
}: {
  projectId: string | null;
  projectName: string | null;
  projectStatus: string | null;
  project: ProjectRef | null;
  workspaceRef: WorkspaceRef | null;
  uid: string;
  projects: ProjectRef[];
  onSelectProject: (projectId: string | null) => void;
  tab: ProjectTab;
  onTab: (tab: ProjectTab) => void;
  workspace: WorkspaceState;
  isAuthenticated: boolean;
}) {
  const { projects: projectCollection } = useProjectContext();
  const [visited, setVisited] = useState<Set<ProjectTab>>(() => new Set([tab]));
  useEffect(() => {
    setVisited((current) => (current.has(tab) ? current : new Set(current).add(tab)));
  }, [tab]);

  const mounted = (candidate: ProjectTab) => visited.has(candidate);

  return (
    <section className="project-workspace" data-testid="project-workspace">
      <nav className="project-nav" role="tablist" aria-label="Project workspace">
        {PROJECT_TABS.map((entry) => (
          <button
            key={entry.id}
            type="button"
            role="tab"
            aria-selected={tab === entry.id}
            className={`project-tab${tab === entry.id ? " is-active" : ""}`}
            onClick={() => onTab(entry.id)}
            data-testid={`project-tab-${entry.id}`}
          >
            {entry.label}
          </button>
        ))}
      </nav>

      <div className="project-body">
        <div className="project-panel" hidden={tab !== "overview"} data-testid="project-panel-overview">
          <ProjectOverview
            projectId={projectId}
            projectName={projectName}
            projectStatus={projectStatus}
            workspaceRef={workspaceRef}
            onTab={onTab}
          />
        </div>

        {mounted("files") ? (
          <div className="project-panel" hidden={tab !== "files"} data-testid="project-panel-files">
            <FilesWorkspace projectId={projectId} projectName={projectName ?? ""} />
          </div>
        ) : null}

        {mounted("knowledge") ? (
          <div className="project-panel" hidden={tab !== "knowledge"} data-testid="project-panel-knowledge">
            <KnowledgeLens />
          </div>
        ) : null}

        {mounted("engineering") ? (
          <div className="project-panel" hidden={tab !== "engineering"} data-testid="project-panel-engineering">
            <EngineeringLens projectId={projectId} />
          </div>
        ) : null}

        <div className="project-panel" hidden={tab !== "missions"} data-testid="project-panel-missions">
          <MissionPanel
            uid={uid}
            project={project}
            workspace={workspaceRef}
            projects={projects}
            onSelectProject={onSelectProject}
          />
        </div>

        {mounted("artifacts") ? (
          <div className="project-panel" hidden={tab !== "artifacts"} data-testid="project-panel-artifacts">
            <ArtifactsWorkspace
              messages={workspace.messages}
              conversationTitle={workspace.conversation?.title ?? "Current conversation"}
              projectName={projectName}
            />
          </div>
        ) : null}

        {mounted("settings") ? (
          <div className="project-panel project-panel-settings" hidden={tab !== "settings"} data-testid="project-panel-settings">
            {projectId && project ? (
              <ProjectLifecyclePanel
                project={{ id: projectId, name: projectName ?? project.name, description: project.description, status: projectStatus ?? project.status }}
                onChanged={() => { void projectCollection.reload(); }}
              />
            ) : <p className="muted">Select a project to manage its settings.</p>}
          </div>
        ) : null}

        {mounted("repositories") ? (
          <div className="project-panel project-panel-repositories" hidden={tab !== "repositories"} data-testid="project-panel-repositories">
            {projectId ? <ProjectRepositoriesPanel projectId={projectId} /> : <p className="muted">Select a project to manage its repositories.</p>}
          </div>
        ) : null}

        {mounted("activity") ? (
          <div className="project-panel" hidden={tab !== "activity"} data-testid="project-panel-activity">
            <ActivityEvidence
              projectId={projectId}
              projectName={projectName}
              isAuthenticated={isAuthenticated}
            />
          </div>
        ) : null}
      </div>
    </section>
  );
}
