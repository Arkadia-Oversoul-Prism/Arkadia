/**
 * Contextual capability drawer.
 *
 * One drawer, four lenses over contracts that already exist. It is not a
 * second application per capability: each lens reads its canonical route and
 * reports the real state, including a refusal or an unavailable backend. It
 * never invents activity, data or a successful execution.
 */
import { useEffect, useState, type FormEvent } from "react";
import {
  countSearchRecords,
  endpoints,
  recordDetail,
  recordTitle,
  useHydration,
} from "../../canonical";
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
import type { CapabilityId } from "../workspace/LeftRail";

const TABS: Array<{ id: CapabilityId; label: string }> = [
  { id: "knowledge", label: "Knowledge OS" },
  { id: "engineering", label: "Engineering Lab" },
  { id: "weaver", label: "Weaver" },
  { id: "solspire", label: "SolSpire" },
];

function Unavailable({ state, testId }: { state: string; testId?: string }) {
  return (
    <p className="blocked" data-testid={testId ?? "capability-unavailable"}>
      Unavailable ({state}). No activity is shown because the contract did not return any.
    </p>
  );
}

function KnowledgePanel() {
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
    <div className="capability-panel" data-testid="knowledge-panel">
      <h3>Knowledge OS</h3>
      <p className="muted">Search the canonical corpus. Every result keeps the mode and record identity it came from.</p>

      {status.state === "ready" && status.data ? (
        <div className="capability-metrics" data-testid="knowledge-status">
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

      <form className="capability-search" onSubmit={runSearch}>
        <label htmlFor="knowledge-search">Search the corpus</label>
        <input
          id="knowledge-search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="e.g. project continuity, evidence review…"
          data-testid="knowledge-search-input"
        />
        <button type="submit" disabled={!query.trim() || searchState === "loading"} data-testid="knowledge-search-submit">
          {searchState === "loading" ? "Searching…" : "Search"}
        </button>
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
                <p className="inspector-label">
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
                        {identity ? <p className="knowledge-provenance">id {identity} · mode {mode}</p> : null}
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
        <div className="capability-block" data-testid="knowledge-graph">
          <p className="inspector-label">Relationships</p>
          <p className="muted">
            {graph.data.nodes} nodes · {graph.data.edges} edges
          </p>
          {graph.data.relationships.length ? (
            <ul className="inspector-list">
              {graph.data.relationships.map((relationship) => (
                <li key={relationship.relationship}>
                  <span>{relationship.relationship}</span> <span className="inspector-value">{relationship.weight}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No relationships are recorded in the accessible graph.</p>
          )}
        </div>
      ) : null}
    </div>
  );
}

function EngineeringPanel({ projectId }: { projectId: string | null }) {
  const canvas = useHydration<CanvasRead>(endpoints.canvas, () => loadCanvas(projectId));
  const repository = useHydration<RepositoryObservation>(endpoints.labRepository, () => loadRepositoryObservation(),
  );

  return (
    <div className="capability-panel" data-testid="engineering-panel">
      <h3>Engineering Lab</h3>
      <p className="muted">
        Repository inspection, session state and the bounded evidence the Lab recorded. Executing an operation stays in
        the Mission view, where authorization is explicit.
      </p>

      {repository.state === "ready" && repository.data ? (
        <div className="capability-block" data-testid="engineering-repository">
          <p className="inspector-label">Repository</p>
          <p>
            <strong>{repository.data.repository.branch ?? "branch not reported"}</strong>{" "}
            <code>{repository.data.repository.short_head ?? repository.data.repository.head ?? "head unknown"}</code>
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
        <div className="capability-block" data-testid="engineering-sessions">
          <p className="inspector-label">Sessions</p>
          {canvas.data.lab.sessions.length === 0 ? (
            <p className="muted">No Engineering Lab session is recorded for this identity.</p>
          ) : (
            <ul className="capability-sessions">
              {canvas.data.lab.sessions.map((session) => (
                <li key={session.sessionId}>
                  <p>
                    <strong>{session.state}</strong> <code>{session.sessionId}</code>
                  </p>
                  {session.objective ? <p className="muted">{session.objective}</p> : null}
                  <p className="muted">
                    {session.projectRef ? `project ${session.projectRef} · ` : ""}
                    {session.authorizationRef ? `authorization ${session.authorizationRef}` : "no authorization recorded"}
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
    </div>
  );
}

function WeaverPanel() {
  const canvas = useHydration<CanvasRead>(endpoints.canvas, () => loadCanvas(null));
  return (
    <div className="capability-panel" data-testid="weaver-panel">
      <h3>Weaver</h3>
      <p className="muted">Governed workflow status projected from the Lab runs. Poll-only: no live orchestration stream is served.</p>
      {canvas.state === "ready" && canvas.data ? (
        <div className="capability-block" data-testid="weaver-status">
          <div className="capability-metrics">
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
    </div>
  );
}

function SolSpirePanel({ projectId, projectName }: { projectId: string | null; projectName: string | null }) {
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
    <div className="capability-panel" data-testid="solspire-panel">
      <h3>SolSpire</h3>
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
              <div className="capability-metrics">
                <span>{runtime.tasks.length} tasks</span>
                <span>{runtime.files.length} files</span>
                <span>{runtime.events.length} events</span>
                <span>{runtime.repositories.length} repositories</span>
              </div>
              {runtime.tasks.length ? (
                <div className="capability-block">
                  <p className="inspector-label">Tasks</p>
                  <ul className="inspector-list">
                    {runtime.tasks.map((task) => (
                      <li key={task.id}>
                        <span>{task.title || task.id}</span> <span className="inspector-value">{task.status}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {runtime.events.length ? (
                <div className="capability-block">
                  <p className="inspector-label">Events</p>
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
                <div className="capability-block">
                  <p className="inspector-label">Binding state</p>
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
    </div>
  );
}

export function CapabilitiesPanel({
  capability,
  projectId,
  projectName,
  onChange,
  onClose,
}: {
  capability: CapabilityId;
  projectId: string | null;
  projectName: string | null;
  onChange: (capability: CapabilityId) => void;
  onClose: () => void;
}) {
  return (
    <section className="capability-drawer" role="dialog" aria-label="Capability context" data-testid="capability-panel">
      <header className="capability-head">
        <div className="capability-tabs" role="tablist" aria-label="Capabilities">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={capability === tab.id}
              className={capability === tab.id ? "capability-tab is-active" : "capability-tab"}
              onClick={() => onChange(tab.id)}
              data-testid={`capability-tab-${tab.id}`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <button type="button" className="ghost" onClick={onClose} data-testid="capability-close">
          Close
        </button>
      </header>
      <div className="capability-body">
        {capability === "knowledge" ? <KnowledgePanel /> : null}
        {capability === "engineering" ? <EngineeringPanel projectId={projectId} /> : null}
        {capability === "weaver" ? <WeaverPanel /> : null}
        {capability === "solspire" ? <SolSpirePanel projectId={projectId} projectName={projectName} /> : null}
      </div>
    </section>
  );
}
