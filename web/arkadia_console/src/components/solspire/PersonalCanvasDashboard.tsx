/**
 * The SolSpire personal canvas dashboard.
 *
 * SolSpire is the personal canvas: one dashboard over the projects this
 * identity can see, the capability lanes Arkadia verifies, and the field the
 * opportunity radar reads. It is a *dashboard*, not a second store:
 *
 *   - the project list is the page's own `GET /solspire/projects` read, passed
 *     in rather than re-fetched here (one read, two windows);
 *   - the capability tiles are the one capability registry, and each tile
 *     states its own verified/unverified status — a tile is not a control;
 *   - the field is the Opportunity Radar, mounted by the page on its `field`
 *     lens. This dashboard only summarises the counts it already holds.
 *
 * Nothing here is synthesized: an empty list says the identity has no
 * projects; a failed read says the read failed. A zero is never shown for a
 * contract that could not be read.
 */
import { CAPABILITIES } from "../../lib/capabilities";
import type { SolspireProject } from "../../lib/types";

export function PersonalCanvasDashboard({
  projects,
  projectsState,
  activeProjectId,
  onSelectProject,
}: {
  /** The page's own project read, or undefined while it is not ready. */
  projects?: SolspireProject[];
  projectsState: "loading" | "ready" | "unavailable";
  activeProjectId: string | null;
  onSelectProject: (projectId: string | null) => void;
}) {
  const verified = CAPABILITIES.filter((c) => c.status === "verified").length;
  const active = projects?.find((p) => p.id === activeProjectId) ?? null;

  return (
    <div className="ssd-grid" data-testid="solspire-dashboard-tiles">
      <div className="ssd-tile">
        <p className="ssd-tile-title">Projects</p>
        <p className="ssd-tile-value">
          {projectsState === "ready" ? (projects?.length ?? 0) : "—"}
        </p>
        <p className="ssd-tile-note">
          {projectsState === "ready"
            ? "Owner-scoped projects this identity can see."
            : projectsState === "loading"
              ? "Reading the project list…"
              : "The project list could not be read — this is not an empty field."}
        </p>
      </div>

      <div className="ssd-tile">
        <p className="ssd-tile-title">Active canvas</p>
        <p className="ssd-tile-value">{active ? active.name : "Unscoped"}</p>
        <p className="ssd-tile-note">
          {active
            ? "The project workspace below is bound to this project."
            : "Select a project to bind the workspace, the Chief and every capability to it."}
        </p>
      </div>

      <div className="ssd-tile">
        <p className="ssd-tile-title">Capability lanes</p>
        <p className="ssd-tile-value">{verified}</p>
        <p className="ssd-tile-note">
          Verified contracts the Chief can reach from the unified interface.
        </p>
      </div>

      <div className="ssd-tile">
        <p className="ssd-tile-title">Field</p>
        <p className="ssd-tile-value">Opportunity Radar</p>
        <p className="ssd-tile-note">
          The project field is read on this surface's field lens, over the same
          project list above.
        </p>
      </div>

      {projectsState === "ready" && projects && projects.length > 0 ? (
        <div className="ssd-tile" data-testid="solspire-dashboard-recent">
          <p className="ssd-tile-title">Recent projects</p>
          <ul className="mt-2 flex flex-col gap-1">
            {projects.slice(0, 6).map((project) => (
              <li key={project.id}>
                <button
                  type="button"
                  onClick={() => onSelectProject(activeProjectId === project.id ? null : project.id)}
                  aria-pressed={activeProjectId === project.id}
                  data-testid={`solspire-dashboard-project-${project.id}`}
                  className="flex w-full items-center justify-between gap-2 rounded px-2 py-1 text-left text-[12px] text-white/70 transition hover:text-white"
                >
                  <span className="min-w-0 truncate">{project.name}</span>
                  <span className="font-mono text-[9px] uppercase tracking-widest text-white/35">
                    {project.status ?? "active"}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
