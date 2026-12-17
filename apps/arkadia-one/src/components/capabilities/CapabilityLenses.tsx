/**
 * Capability lenses.
 *
 * Each lens is one capability read over a contract that already exists. A lens
 * is not a second application and not a drawer: it renders inside the selected
 * project's workspace, reads its canonical route, and reports the real state —
 * including a refusal or an unavailable backend. It never invents activity,
 * data or a successful execution.
 */
import { useEffect, useState, type FormEvent } from "react";
import {
  countSearchRecords,
  endpoints,
  getGatewayView,
  recordDetail,
  recordTitle,
  useHydration,
} from "../../canonical";
import type { LabGatewayView } from "../../canonical";
import type { KnowledgeSearchData } from "../../canonical";
import {
  loadCanvas,
  loadKnowledgeGraph,
  loadKnowledgeStatus,
  loadProjectRuntime,
  loadRepositoryObservation,
  searchKnowledge,
  type CanvasRead,
  type KnowledgeGraph,
  type KnowledgeStatus,
  type ProjectRuntime,
} from "../../lib/capabilities";
import type { RepositoryObservation } from "../../lib/missionApi";

function Unavailable({ state, testId }: { state: string; testId?: string }) {
  return (
    <p className="blocked" data-testid={testId ?? "capability-unavailable"}>
      Unavailable ({state}). No activity is shown because the contract did not return any.
    </p>
  );
}

export function KnowledgeLens() {
  const status = useHydration<KnowledgeStatus>(endpoints.knowledgeStatus, () => loadKnowledgeStatus());
  const graph = useHydration<KnowledgeGraph>(endpoints.knowledgeGraph, () => loadKnowledgeGraph());
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<KnowledgeSearchData | null>(null);
  const [searchState, setSearchState] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [searchError, setSearchError] = useState<string | null>(null);

  const runSearch = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    setSearchState("loading");
    setSearchError(null);
    try {
      const payload = await searchKnowledge(trimmed);
      setResults(payload);
      setSearchState("ready");
    } catch (caught) {
      setResults(null);
      setSearchError(caught instanceof Error ? caught.message : "Knowledge search failed.");
      setSearchState("error");
    }
  };

  const total = results ? countSearchRecords(results) : 0;

  return (
    <section className="lens" data-testid="knowledge-panel" aria-label="Knowledge OS">
      <header className="lens-head">
        <div>
          <p className="eyebrow">Shared knowledge infrastructure</p>
          <h2>Knowledge OS</h2>
        </div>
      </header>
      <p className="muted">
        Search the canonical corpus. Every result keeps the mode and record identity it came from.
      </p>

      {status.state === "ready" && status.data ? (
        <div className="metric-row" data-testid="knowledge-status">
          <span>{status.data.notes} notes</span>
          <span>{status.data.projects} projects</span>
          <span>{status.data.edges} edges</span>
          <span>{status.data.timeline} timeline events</span>
        </div>
      ) : status.state === "loading" || status.state === "idle" ? (
        <p className="muted">Reading the Knowledge OS status…</p>
      ) : (
        <Unavailable state={status.state} testId="knowledge-status" />
      )}

      <form className="lens-search" onSubmit={runSearch}>
        <label htmlFor="knowledge-search">Search the corpus</label>
        <div className="lens-search-row">
          <input
            id="knowledge-search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="e.g. project continuity, evidence review…"
            data-testid="knowledge-search-input"
          />
          <button
            type="submit"
            disabled={!query.trim() || searchState === "loading"}
            data-testid="knowledge-search-submit"
          >
            {searchState === "loading" ? "Searching…" : "Search"}
          </button>
        </div>
      </form>

      {searchState === "error" ? (
        <p className="error" data-testid="knowledge-error">
          {searchError}
        </p>
      ) : null}

      {searchState === "ready" && results ? (
        <div data-testid="knowledge-results">
          {total === 0 ? (
            <p className="muted">No records were returned for this query. No synthesis is invented.</p>
          ) : (
            Object.entries(results).map(([mode, records]) => (
              <section key={mode} className="knowledge-mode">
                <p className="lens-label">
                  {mode} · {records.length}
                </p>
                <ul>
                  {records.map((record, index) => {
                    const identity =
                      (typeof record.uuid === "string" && record.uuid) ||
                      (typeof record.id === "string" && record.id) ||
                      (typeof record.note_id === "number" && String(record.note_id)) ||
                      "";
                    return (
                      <li key={`${mode}-${index}`} className="knowledge-record">
                        <p className="knowledge-title">{recordTitle(record, mode, index)}</p>
                        {identity ? (
                          <p className="knowledge-provenance">
                            id {identity} · mode {mode}
                          </p>
                        ) : null}
                        {recordDetail(record) ? (
                          <p className="knowledge-detail">{recordDetail(record).slice(0, 400)}</p>
                        ) : null}
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))
          )}
        </div>
      ) : null}

      {graph.state === "ready" && graph.data ? (
        <div className="lens-block" data-testid="knowledge-graph">
          <p className="lens-label">Relationships</p>
          <p className="muted">
            {graph.data.nodes} nodes · {graph.data.edges} edges
          </p>
          {graph.data.relationships.length ? (
            <ul className="inspector-list">
              {graph.data.relationships.map((relationship) => (
                <li key={relationship.relationship}>
                  <span>{relationship.relationship}</span>{" "}
                  <span className="inspector-value">{relationship.weight}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No relationships are recorded in the accessible graph.</p>
          )}
        </div>
      ) : graph.state !== "ready" && graph.state !== "loading" && graph.state !== "idle" ? (
        <Unavailable state={graph.state} testId="knowledge-graph" />
      ) : null}
    </section>
  );
}

export function EngineeringLens({ projectId }: { projectId: string | null }) {
  const canvas = useHydration<CanvasRead>(endpoints.canvas, () => loadCanvas(projectId));
  const repository = useHydration<RepositoryObservation>(endpoints.labRepository, () =>
    loadRepositoryObservation(),
  );

  return (
    <section className="lens" data-testid="engineering-panel" aria-label="Engineering Lab">
      <header className="lens-head">
        <div>
          <p className="eyebrow">Governed execution environment</p>
          <h2>Engineering Lab</h2>
        </div>
      </header>
      <p className="muted">
        Repository inspection, session state and the bounded evidence the Lab recorded. Executing an
        operation stays in Missions, where authorization is explicit.
      </p>

      {repository.state === "ready" && repository.data ? (
        <div className="lens-block" data-testid="engineering-repository">
          <p className="lens-label">Repository</p>
          <p>
            <strong>{repository.data.repository.branch ?? "branch not reported"}</strong>{" "}
            <code>
              {repository.data.repository.short_head ?? repository.data.repository.head ?? "head unknown"}
            </code>
          </p>
          <p className="muted">
            {repository.data.repository.clean === true
              ? "Working tree clean."
              : repository.data.repository.clean === false
                ? `${repository.data.changes.count ?? repository.data.changes.files?.length ?? 0} change(s) present.`
                : repository.data.repository.reason ?? "Cleanliness not reported."}
          </p>
        </div>
      ) : repository.state === "loading" || repository.state === "idle" ? (
        <p className="muted">Observing the repository…</p>
      ) : (
        <Unavailable state={repository.state} testId="engineering-repository" />
      )}

      {canvas.state === "ready" && canvas.data ? (
        <div className="lens-block" data-testid="engineering-sessions">
          <p className="lens-label">Sessions</p>
          {canvas.data.lab.sessions.length === 0 ? (
            <p className="muted">No Engineering Lab session is recorded for this identity.</p>
          ) : (
            <ul className="lens-sessions">
              {canvas.data.lab.sessions.map((session) => (
                <li key={session.sessionId}>
                  <p>
                    <strong>{session.state}</strong> <code>{session.sessionId}</code>
                  </p>
                  {session.objective ? <p className="muted">{session.objective}</p> : null}
                  <p className="muted">
                    {session.projectRef ? `project ${session.projectRef} · ` : ""}
                    {session.authorizationRef
                      ? `authorization ${session.authorizationRef}`
                      : "no authorization recorded"}
                  </p>
                </li>
              ))}
            </ul>
          )}
          {projectId ? <p className="muted">Project scope: {projectId}</p> : null}
        </div>
      ) : canvas.state === "loading" || canvas.state === "idle" ? (
        <p className="muted">Reading the Lab canvas…</p>
      ) : (
        <Unavailable state={canvas.state} testId="engineering-sessions" />
      )}

      <IntegrationsRegistry />
    </section>
  );
}

/**
 * The governed capability registry.
 *
 * It reads the gateway's own provider catalog and reports each entry as three
 * separate facts — configured, reachable and dispatchable — because a provider
 * can be described without an adapter being bound. Nothing unavailable is shown
 * as active, and nothing is registered that the gateway did not report.
 */
function IntegrationsRegistry() {
  const gateway = useHydration<LabGatewayView>(endpoints.labGateway, () => getGatewayView());

  return (
    <div className="lens-block" data-testid="integrations-registry">
      <p className="lens-label">Integrations</p>
      {gateway.state === "ready" && gateway.data ? (
        gateway.data.catalog && gateway.data.catalog.length > 0 ? (
          <ul className="integration-list">
            {gateway.data.catalog.map((entry) => {
              const state = entry.dispatchable
                ? "Ready"
                : entry.configured
                  ? "Blocked"
                  : "Unavailable";
              return (
                <li key={`${entry.provider}-${entry.model}`} className="integration-entry">
                  <span className={`status-pill tone-${state === "Ready" ? "success" : state === "Blocked" ? "danger" : "muted"}`}>
                    {state}
                  </span>
                  <span className="integration-name">
                    {entry.provider}
                    <span className="muted"> · {entry.model}</span>
                  </span>
                  <span className="muted integration-detail">
                    {entry.detail ??
                      (entry.dispatchable
                        ? "Configured, reachable and bound to an adapter."
                        : entry.configured
                          ? "Configured but not dispatchable: no adapter is bound."
                          : "Not configured on this deployment.")}
                  </span>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="muted">
            The gateway reported no providers. No integration is shown as available.
          </p>
        )
      ) : gateway.state === "loading" || gateway.state === "idle" ? (
        <p className="muted">Reading the gateway catalog…</p>
      ) : (
        <Unavailable state={gateway.state} testId="integrations-status" />
      )}
      <p className="muted">
        Only verified capabilities are listed. A connector that is not configured is reported as
        unavailable rather than displayed as active.
      </p>
    </div>
  );
}

export function WeaverLens() {
  const canvas = useHydration<CanvasRead>(endpoints.canvas, () => loadCanvas(null));
  return (
    <section className="lens" data-testid="weaver-panel" aria-label="Weaver">
      <header className="lens-head">
        <div>
          <p className="eyebrow">Governed workflow projection</p>
          <h2>Weaver</h2>
        </div>
      </header>
      <p className="muted">
        Governed workflow status projected from the Lab runs. Poll-only: no live orchestration stream
        is served.
      </p>
      {canvas.state === "ready" && canvas.data ? (
        <div className="lens-block" data-testid="weaver-status">
          <div className="metric-row">
            <span>{canvas.data.weaver.sessions} sessions</span>
            <span>{canvas.data.weaver.runs} runs</span>
            <span>{canvas.data.weaver.blocked} blocked</span>
            <span>{canvas.data.weaver.failed} failed</span>
          </div>
          <p className="muted">
            Poll mode: {canvas.data.weaver.pollMode ?? "not reported"}
            {canvas.data.weaver.updatedAt ? ` · newest update ${canvas.data.weaver.updatedAt}` : ""}
          </p>
        </div>
      ) : canvas.state === "loading" || canvas.state === "idle" ? (
        <p className="muted">Reading Weaver orchestration…</p>
      ) : (
        <Unavailable state={canvas.state} testId="weaver-status" />
      )}
    </section>
  );
}

export function ProjectRuntimeLens({
  projectId,
  projectName,
}: {
  projectId: string | null;
  projectName: string | null;
}) {
  const [runtime, setRuntime] = useState<ProjectRuntime | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!projectId) {
      setRuntime(null);
      setState("idle");
      return;
    }
    let cancelled = false;
    setState("loading");
    setError(null);
    loadProjectRuntime(projectId)
      .then((payload) => {
        if (cancelled) return;
        setRuntime(payload);
        setState("ready");
      })
      .catch((caught) => {
        if (cancelled) return;
        setError(caught instanceof Error ? caught.message : "The project runtime context could not be read.");
        setState("error");
      });
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  return (
    <section className="lens" data-testid="solspire-panel" aria-label="SolSpire project context">
      {!projectId ? (
        <p className="blocked" data-testid="solspire-no-project">
          Select a project to read its SolSpire coordination context.
        </p>
      ) : (
        <>
          <p className="muted">Project coordination for {projectName || projectId}.</p>
          {state === "loading" ? <p className="muted">Reading the project runtime context…</p> : null}
          {state === "error" ? (
            <p className="error" data-testid="solspire-error">
              {error}
            </p>
          ) : null}
          {state === "ready" && runtime ? (
            <div data-testid="solspire-runtime">
              <div className="metric-row">
                <span>{runtime.tasks.length} tasks</span>
                <span>{runtime.files.length} files</span>
                <span>{runtime.events.length} events</span>
                <span>{runtime.repositories.length} repositories</span>
              </div>
              {runtime.tasks.length ? (
                <div className="lens-block">
                  <p className="lens-label">Tasks</p>
                  <ul className="inspector-list">
                    {runtime.tasks.map((task) => (
                      <li key={task.id}>
                        <span>{task.title || task.id}</span>{" "}
                        <span className="inspector-value">{task.status}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {runtime.events.length ? (
                <div className="lens-block">
                  <p className="lens-label">Events</p>
                  <ul className="inspector-list">
                    {runtime.events.map((event) => (
                      <li key={event.id}>
                        <span>{event.type || event.id}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {Object.keys(runtime.bindingState).length ? (
                <div className="lens-block">
                  <p className="lens-label">Binding state</p>
                  <ul className="inspector-list">
                    {Object.entries(runtime.bindingState).map(([key, value]) => (
                      <li key={key}>
                        <span>{key}</span> <span className="inspector-value">{value}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </section>
  );
}
