/**
 * Solariun — the personal workspace and cognitive canvas.
 *
 * The lens strip is real navigation: every lens routes to `/solariun/<id>`
 * through the shared router, so the strip and the address bar cannot disagree
 * (the same contract `SurfaceLenses` already enforces for NovaNet). The archived
 * Prism declared these lenses as routed sub-views of `/solariun`
 * (`SolariunConsole` → `SolSpireExperience`, lenses overview/projects/knowledge/
 * memory/weaver/engineering-lab/opportunity-radar/…); the console reconciles
 * that vocabulary and gives each lens a truthful state:
 *
 *  - `overview`  — the archived Home cockpit ("What matters now?"), composing
 *                  the page's own project read and the personal field read only.
 *  - `projects`  — the real `/solspire/projects` read (owner-scoped), plus the
 *                  per-project runtime-context canvas over its bounded
 *                  projection contract.
 *  - `knowledge` — the knowledge authority is the canonical Knowledge OS surface;
 *                  this lens points there instead of duplicating its read.
 *  - `weaver`    — the governance authority is the canonical Weaver surface;
 *                  same rule: point, do not fork.
 *  - `engineering-lab` — the Lab authority is the canonical Engineering Lab
 *                  surface; same rule: point, do not fork.
 *  - `field`     — the archived `opportunity-radar` lens; the console expresses
 *                  the opportunity field on the SolSpire surface, so this lens
 *                  points there rather than forking the radar.
 *  - `memory`    — the personal Echofeild read model (`/api/me/field`), with
 *                  per-source provenance from the canonical contract.
 *
 * A section outside the declared lens set renders an honest "not a lens" state
 * listing the reconciled lenses — previously `/solariun/bogus` silently showed
 * the projects view, leaving the address bar claiming something false.
 */
import { Page, Panel, Facts, ContractState, NotYetWired } from "../components/ui";
import { SurfaceLenses } from "../components/SurfaceLenses";
import { ProjectRuntimeCanvas } from "../components/solariun/ProjectRuntimeCanvas";
import { PersonalFieldPanel } from "../components/solariun/PersonalFieldPanel";
import { SolariunWorkspace } from "../components/solariun/SolariunWorkspace";
import { SolariunOverview } from "../components/solariun/SolariunOverview";
import { useAuth } from "../contexts/AuthContext";
import { useProjectContext } from "../lib/projectContext";
import { useHydration } from "../lib/useHydration";
import { apiRequest } from "../lib/apiClient";
import { endpoints } from "../lib/endpoints";
import type { SurfaceId } from "../lib/surfaces";
import type { NodeProfile, ProjectList } from "../lib/types";

/**
 * Sentinel, not a path: `NotYetWired` takes the advertised contract string, and
 * UNKNOWN is the repository's classification for a claim that is not established
 * (PUBLIC_SURFACE.md). It is a named constant so it reads as a classification,
 * not an advertised route.
 */
const UNKNOWN_CONTRACT = "UNKNOWN";

const LENSES = [
  { id: "overview", label: "Overview" },
  { id: "projects", label: "Projects" },
  { id: "knowledge", label: "Knowledge" },
  { id: "memory", label: "Memory" },
  { id: "weaver", label: "Weaver" },
  { id: "engineering-lab", label: "Engineering Lab" },
  { id: "field", label: "Field" },
];

/** The lens ids this surface declares; a section outside this set is not a lens. */
const LENS_IDS = new Set(LENSES.map((l) => l.id));

/**
 * Lenses whose authority lives on another canonical surface. One intelligence,
 * many interfaces: this lens names the canonical owner and offers the real
 * navigation to it rather than re-reading the same contract here.
 */
const OWNING_SURFACE: Record<string, { surface: SurfaceId; name: string; body: string }> = {
  knowledge: {
    surface: "knowledge",
    name: "Knowledge OS",
    body: "Continuity, memory, and the knowledge graph are read from the canonical Knowledge OS surface over /api/knowledge/*. This lens does not duplicate that read.",
  },
  weaver: {
    surface: "weaver",
    name: "Weaver",
    body: "Proposal, approval, execution, and verification are read from the canonical Weaver surface over /api/approvals and the Lab session view. This lens does not duplicate that read.",
  },
  "engineering-lab": {
    surface: "engineering-lab",
    name: "Engineering Lab",
    body: "Task state, provider status, and evidence are read from the canonical Engineering Lab surface over /api/lab/engineering/*. This lens does not duplicate that read.",
  },
  field: {
    surface: "solspire",
    name: "SolSpire field",
    body: "The archived opportunity-radar lens is expressed on the SolSpire surface, where the Opportunity Radar reads the project field. This lens points there rather than forking the radar.",
  },
};

export function SolariunPage({
  section = "projects",
  onNavigate,
}: {
  section?: string;
  onNavigate: (id: SurfaceId, section?: string) => void;
}) {
  const { profile, isAuthenticated, identityState } = useAuth();
  // The selected project is the *shared* context's, not this page's. Solariun
  // used to hold its own `selectedProject` state, which meant the runtime canvas
  // here could show a different project than the one the Workspace, Projects and
  // Engineering Lab were scoped to. One answer to "which project am I in" is the
  // whole point of the unified workspace.
  const { activeProjectId, selectProject } = useProjectContext();
  const projects = useHydration<ProjectList>(
    endpoints.solspireProjects,
    (p) => apiRequest<ProjectList>(p),
    [isAuthenticated],
  );
  // `ready` means the request resolved, not that it resolved to a project list:
  // a misrouted origin answers with the SPA fallback, and a partial payload has no
  // `projects` key. Reading through it crashed this whole surface into its error
  // boundary instead of reporting an unreadable project list.
  const projectRows = Array.isArray(projects.data?.projects) ? projects.data.projects : null;
  const selectedProject = projectRows
    ? (projectRows.find((p) => p.id === activeProjectId) ?? null)
    : null;
  const owner = OWNING_SURFACE[section];

  return (
    <Page title="Solariun" subtitle="Your personal workspace and cognitive canvas — projects, knowledge, and continuity.">
      <SurfaceLenses
        surface="solariun"
        lenses={LENSES}
        section={section}
        accent="text-violet"
        onNavigate={onNavigate}
      />

      <Panel className="mb-4">
        <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">Identity</p>
        {identityState === "ready" && profile ? (
          <Facts
            rows={[
              { label: "name", value: (profile as NodeProfile).display_name },
              { label: "role", value: `${profile.role_sigil} ${profile.role}` },
              { label: "node", value: profile.node_key ?? "—" },
              { label: "access", value: String(profile.access_level) },
            ]}
          />
        ) : (
          <div>
            <ContractState
              state={identityState === "ready" ? "error" : identityState === "loading" ? "loading" : "auth-required"}
              error={identityState === "auth-error" ? "Identity was rejected." : null}
            />
          </div>
        )}
      </Panel>

      {section === "overview" && (
        <SolariunOverview
          projects={projects}
          activeProjectName={
            projectRows?.find((p) => p.id === activeProjectId)?.name ?? null
          }
          onNavigate={onNavigate}
        />
      )}

      {section === "projects" && (
        <>
          {/*
            Three different things are called "the project" in this product: the
            one selected here, the one whose lifecycle status is active, and the
            one a specific conversation or Lab session is bound to. Stating them
            apart is the point of this panel — a project marked active is not
            thereby the project a session belongs to.
          */}
          <Panel className="mb-4" data-testid="solariun-project-scope">
            <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">Project scope</p>
            <Facts
              rows={[
                {
                  label: "selected",
                  value: selectedProject ? (
                    <span>
                      {selectedProject.name}
                      <span className="ml-2 font-mono text-[10px] text-white/30">{selectedProject.id}</span>
                    </span>
                  ) : (
                    <span className="text-white/45">
                      none — select a project below to scope Solariun, Arkana, the Lab and SolSpire to it
                    </span>
                  ),
                },
                {
                  label: "lifecycle",
                  value: selectedProject ? (
                    <span>
                      {selectedProject.status ?? "UNKNOWN"}
                      <span className="ml-2 text-[11px] text-white/35">project status, not a session binding</span>
                    </span>
                  ) : (
                    <span className="text-white/35">—</span>
                  ),
                },
                {
                  label: "session binding",
                  value: (
                    <span className="text-white/45">
                      not established here — each conversation and Lab session carries its own scope, shown
                      where that session lives
                    </span>
                  ),
                },
              ]}
            />
          </Panel>

          <Panel>
            <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">Projects</p>
            {projects.state === "ready" && projects.data ? (
              projectRows === null ? (
                <p className="text-sm text-white/50">
                  The project list could not be read. This is not an empty workspace — reload to
                  retry.
                </p>
              ) : projectRows.length === 0 ? (
                <p className="text-sm text-white/50">No projects yet in this workspace.</p>
              ) : (
                <ul className="flex flex-col gap-2">
                  {projectRows.map((p) => (
                    <li
                      key={p.id}
                      className={`rounded border p-3 ${
                        activeProjectId === p.id ? "border-emerald/40 bg-emerald/5" : "border-line bg-ink/40"
                      }`}
                    >
                      <div className="flex items-baseline justify-between gap-3">
                        <p className="text-sm text-white/85">{p.name}</p>
                        <button
                          type="button"
                          onClick={() => selectProject(activeProjectId === p.id ? null : p.id)}
                          aria-pressed={activeProjectId === p.id}
                          data-testid={`solariun-runtime-${p.id}`}
                          className={`shrink-0 rounded border px-2 py-1 font-mono text-[10px] uppercase tracking-widest transition ${
                            activeProjectId === p.id
                              ? "border-emerald/40 text-emerald"
                              : "border-white/15 text-white/50 hover:text-white/80"
                          }`}
                        >
                          {activeProjectId === p.id ? "Selected" : "Select"}
                        </button>
                      </div>
                      <p className="font-mono text-[11px] text-white/40">{p.status ?? "active"}</p>
                    </li>
                  ))}
                </ul>
              )
            ) : (
              <ContractState state={projects.state} error={projects.error?.message} onRetry={projects.reload} />
            )}
          </Panel>
        </>
      )}

      {section === "projects" && activeProjectId && (
        <div className="mt-4">
          <SolariunWorkspace projectId={activeProjectId} />
          <ProjectRuntimeCanvas projectId={activeProjectId} />
        </div>
      )}

      {owner && (
        <div data-testid="solariun-authority-owner">
          <Panel>
            <p className="font-display text-lg text-gold">Authority lives on {owner.name}</p>
            <p className="mt-1 text-sm text-white/60">{owner.body}</p>
            <button
              type="button"
              onClick={() => onNavigate(owner.surface)}
              data-testid={`solariun-open-${owner.surface}`}
              className="mt-4 rounded border border-gold/40 bg-gold/10 px-3 py-1.5 font-mono text-[11px] uppercase tracking-widest text-gold"
            >
              Open {owner.name}
            </button>
          </Panel>
        </div>
      )}

      {section === "memory" && <PersonalFieldPanel />}

      {!LENS_IDS.has(section) && (
        <NotYetWired
          contract={UNKNOWN_CONTRACT}
          note={`"${section}" is not a lens of this surface. The reconciled lenses are ${[...LENS_IDS]
            .map((id) => `"${id}"`)
            .join(", ")}.`}
        />
      )}
    </Page>
  );
}
