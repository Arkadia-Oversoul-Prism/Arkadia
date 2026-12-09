/**
 * Project runtime-context canvas — the "cognitive canvas" the Solariun project
 * lens had only announced as not-yet-wired.
 *
 * One read of the bounded projection `GET /solspire/projects/{id}/runtime-context`
 * (handler `solspire/console_router.py::project_runtime_context`). It is a
 * projection, not a second memory/task/event system: project-owned records come
 * from project_store, and Daily Pulse / Workload / WorkEvents are reported from
 * their existing spines with their **actual binding state**. A missing binding
 * renders UNKNOWN — the endpoint states its own epistemic boundary and this
 * surface repeats it rather than inferring anything.
 *
 * Truthful states: loading; ready; auth-required; backend unavailable; read
 * failed; and the deliberate ambiguity of a 404 — `require_project_owner`
 * answers identically for a missing project and for one the caller does not
 * own, so this surface says exactly that and never guesses which occurred.
 *
 * Presentation (UI reconciliation): the runtime contract is a *contract*, not
 * prose. It is parsed into identity / capabilities / runtime modules /
 * verification / governance, and the raw JSON moves into a diagnostics
 * disclosure. Nothing is dropped — a key this module does not model is rendered
 * verbatim under "Additional fields", and the raw document stays one click away.
 *
 * Read-only: no control here mutates project, pulse, workload, or weaver state.
 */
import { useState } from "react";
import { Panel, Facts, ContractState } from "../ui";
import { useHydration } from "../../lib/useHydration";
import { apiRequest, ApiError } from "../../lib/apiClient";
import { solspireProjectRuntime } from "../../lib/endpoints";
import {
  bindingLabel,
  contractFieldLabel,
  humanise,
  readRuntimeContract,
  stateIsUnverified,
  storeSummary,
} from "./runtimeContract";

/** The response shape actually returned by the handler (fields typed narrowly). */
export interface ProjectRuntimeContext {
  project: {
    id: string;
    name: string;
    status?: string;
    runtime_contract?: unknown;
  };
  project_store: {
    tasks: unknown[];
    files: unknown[];
    memory: unknown[];
    events: unknown[];
    repositories: unknown[];
  };
  knowledge_graph: { state?: string; detail?: string };
  control_plane: {
    workspace: unknown | null;
    daily_pulse: unknown | null;
    workload: unknown | null;
    work_events: unknown[];
  };
  binding_state: Record<string, string>;
  epistemic_boundary?: string;
  retrieved_at?: string;
}

const BINDING_LABELS: Record<string, string> = {
  daily_pulse: "daily pulse",
  workload: "workload",
  workevents: "work events",
  knowledge_os: "knowledge OS",
  knowledge_graph: "knowledge graph",
  weaver: "weaver",
  arkana: "arkana",
  living_larder: "living larder",
};

/** A count, or an explicit "not published" — never a zero for an absent list. */
function CountValue({ value }: { value: unknown }) {
  const summary = storeSummary(value);
  if (summary.state === "absent") {
    return <span className="text-white/35">not published</span>;
  }
  return (
    <span className={summary.count === 0 ? "text-white/45" : "text-white/85"}>
      {summary.count}
      {summary.count === 0 ? <span className="ml-1 text-[11px] text-white/35">none recorded</span> : null}
    </span>
  );
}

/**
 * The raw contract, one disclosure away. It is kept verbatim: a reader who needs
 * the exact document must not have to reconstruct it from the summary above.
 */
function ContractDiagnostics({ raw, retrievedAt, boundary }: { raw: string; retrievedAt?: string; boundary?: string }) {
  const [copyState, setCopyState] = useState<"idle" | "copied" | "unavailable">("idle");

  async function copy() {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("no clipboard");
      await navigator.clipboard.writeText(raw);
      setCopyState("copied");
    } catch {
      setCopyState("unavailable");
    }
  }

  return (
    <details className="cg-diagnostics" data-testid="runtime-diagnostics">
      <summary>Technical diagnostics · raw runtime contract, verbatim</summary>
      <div className="mt-3 flex flex-col gap-3">
        {retrievedAt ? (
          <p className="font-mono text-[11px] text-white/40" data-testid="runtime-retrieved-at">
            retrieved {retrievedAt}
          </p>
        ) : null}
        {boundary ? <p className="text-xs leading-relaxed text-white/45">{boundary}</p> : null}
        {raw ? (
          <>
            <pre
              className="max-h-80 overflow-auto rounded border border-line bg-ink/60 p-3 font-mono text-[11px] leading-relaxed text-white/70"
              data-testid="runtime-contract-raw"
            >
              {raw}
            </pre>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => void copy()}
                data-testid="runtime-contract-copy"
                className="rounded border border-line px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-white/60 transition hover:border-gold/40 hover:text-white"
              >
                Copy JSON
              </button>
              {copyState === "copied" ? (
                <span className="font-mono text-[10px] uppercase tracking-widest text-emerald/80">Copied</span>
              ) : null}
              {copyState === "unavailable" ? (
                <span className="font-mono text-[10px] uppercase tracking-widest text-gold/80">
                  Clipboard unavailable in this context
                </span>
              ) : null}
            </div>
          </>
        ) : (
          <p className="text-xs text-white/45">This project carries no runtime contract to show.</p>
        )}
      </div>
    </details>
  );
}

export function ProjectRuntimeCanvas({ projectId }: { projectId: string }) {
  const view = useHydration<ProjectRuntimeContext>(
    solspireProjectRuntime(projectId),
    (path) => apiRequest<ProjectRuntimeContext>(path),
  );

  if (view.state === "error" && view.error instanceof ApiError && view.error.kind === "NOT_FOUND") {
    return (
      <div data-testid="canvas-not-found">
        <Panel className="border-dashed border-line">
          <p className="font-mono text-[11px] uppercase tracking-widest text-white/40">Project not visible</p>
          <p className="mt-2 text-sm text-white/60">
            The runtime context could not be read: this contract answers 404 identically for a project
            that does not exist and for one this identity does not own — existence is never leaked, so
            this surface does not claim which occurred.
          </p>
        </Panel>
      </div>
    );
  }

  if (view.state !== "ready" || !view.data) {
    return <ContractState state={view.state} error={view.error?.message} onRetry={view.reload} />;
  }

  const ctx = view.data;
  const bindings = Object.entries(ctx.binding_state ?? {});
  const contract = readRuntimeContract(ctx.project.runtime_contract);
  const workspaceBound = Boolean(ctx.control_plane?.workspace);
  // The graph object carries no live state on the canonical projection; the
  // binding table reports the store. Saying "UNKNOWN" beside a store-bound
  // binding read as a contradiction, so the two are stated together.
  const graphState = ctx.knowledge_graph?.state ?? null;
  const graphBinding = ctx.binding_state?.knowledge_graph ?? "UNKNOWN";

  return (
    <div data-testid="project-runtime-canvas" className="flex flex-col gap-3">
      <Panel>
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
          <p className="font-mono text-[11px] uppercase tracking-widest text-white/40">Project</p>
          <p className="font-mono text-[10px] uppercase tracking-widest text-white/30">{ctx.project.id}</p>
        </div>
        <Facts
          rows={[
            { label: "name", value: ctx.project.name },
            {
              label: "lifecycle",
              value: (
                <span>
                  {ctx.project.status ?? "UNKNOWN"}
                  <span className="ml-2 text-[11px] text-white/35">project status — not a session binding</span>
                </span>
              ),
            },
            {
              label: "workspace",
              value: workspaceBound ? (
                "bound"
              ) : (
                <span>
                  UNKNOWN
                  <span className="ml-2 text-[11px] text-white/35">
                    the projection published no workspace for this project
                  </span>
                </span>
              ),
            },
            {
              label: "template",
              value: contract.identity.find((field) => field.label === "template_id")?.value ?? "not published",
            },
          ]}
        />
      </Panel>

      <Panel>
        <p className="mb-1 font-mono text-[11px] uppercase tracking-widest text-white/40">Runtime contract</p>
        <p className="mb-4 text-xs leading-relaxed text-white/45">
          What this project&apos;s template declares. A declaration is not an observation: a module that
          still requires a live check is shown as unverified below.
        </p>

        {contract.kind === "absent" ? (
          <p className="text-sm text-white/50" data-testid="runtime-contract-absent">
            This project carries no runtime contract. Absent is not the same as an empty contract.
          </p>
        ) : contract.kind === "opaque" ? (
          <p className="text-sm text-white/60" data-testid="runtime-contract-opaque">
            The contract was published as a value this canvas cannot structure, so it is shown verbatim in
            the diagnostics below rather than summarised.
          </p>
        ) : (
          <div className="flex flex-col gap-5">
            {contract.identity.length ? (
              <div>
                <p className="mb-2 font-mono text-[10px] uppercase tracking-[0.16em] text-white/35">Identity</p>
                <Facts rows={contract.identity.map((field) => ({ label: field.label, value: field.value }))} />
              </div>
            ) : null}

            {contract.capabilities.length ? (
              <div>
                <p className="mb-2 font-mono text-[10px] uppercase tracking-[0.16em] text-white/35">
                  Requested capabilities · {contract.capabilities.length}
                </p>
                <ul className="flex flex-wrap gap-1.5" data-testid="runtime-capabilities">
                  {contract.capabilities.map((capability) => (
                    <li
                      key={capability}
                      className="rounded border border-line bg-ink/40 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-white/55"
                    >
                      {humanise(capability)}
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-[11px] text-white/35">
                  Requested by the template. A request is not a served capability.
                </p>
              </div>
            ) : null}

            {contract.modules.length ? (
              <div>
                <p className="mb-2 font-mono text-[10px] uppercase tracking-[0.16em] text-white/35">
                  Runtime modules
                </p>
                <ul className="flex flex-col gap-1.5" data-testid="runtime-modules">
                  {contract.modules.map((module) => (
                    <li
                      key={module.name}
                      className="flex flex-wrap items-baseline justify-between gap-2 rounded border border-line bg-ink/40 px-3 py-1.5"
                    >
                      <span className="font-mono text-[11px] uppercase tracking-wider text-white/70">
                        {module.name}
                      </span>
                      <span
                        className={
                          "font-mono text-[10px] uppercase tracking-wider " +
                          (stateIsUnverified(module.state) ? "text-gold/80" : "text-white/50")
                        }
                      >
                        {stateIsUnverified(module.state) ? "Unverified · " : ""}
                        {humanise(module.state)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            {contract.verification.length ? (
              <div>
                <p className="mb-2 font-mono text-[10px] uppercase tracking-[0.16em] text-white/35">
                  Verification
                </p>
                <Facts
                  rows={contract.verification.map((field) => ({
                    label: contractFieldLabel(field.label),
                    value:
                      field.label === "template_configuration_is_not_live_proof" && field.value === "yes" ? (
                        <span className="text-gold/85">yes — template configuration is not live proof</span>
                      ) : (
                        field.value
                      ),
                  }))}
                />
              </div>
            ) : null}

            {contract.governance.length ? (
              <div>
                <p className="mb-2 font-mono text-[10px] uppercase tracking-[0.16em] text-white/35">
                  Governance
                </p>
                <Facts
                  rows={contract.governance.map((field) => ({
                    label: contractFieldLabel(field.label),
                    value:
                      field.label === "human_authorization_required_for_consequential_actions" &&
                      field.value === "yes" ? (
                        <span className="text-emerald/85">yes — human authorization required</span>
                      ) : (
                        field.value
                      ),
                  }))}
                />
              </div>
            ) : null}

            {contract.additional.length ? (
              <div>
                <p className="mb-2 font-mono text-[10px] uppercase tracking-[0.16em] text-white/35">
                  Additional fields
                </p>
                <Facts
                  rows={contract.additional.map((field) => ({
                    label: contractFieldLabel(field.label),
                    value: field.value,
                  }))}
                />
              </div>
            ) : null}
          </div>
        )}

      </Panel>

      <Panel>
        <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">Resources</p>
        <Facts
          rows={[
            { label: "tasks", value: <CountValue value={ctx.project_store?.tasks} /> },
            { label: "files", value: <CountValue value={ctx.project_store?.files} /> },
            { label: "memory", value: <CountValue value={ctx.project_store?.memory} /> },
            { label: "events", value: <CountValue value={ctx.project_store?.events} /> },
            { label: "repositories", value: <CountValue value={ctx.project_store?.repositories} /> },
            { label: "work events", value: <CountValue value={ctx.control_plane?.work_events} /> },
            {
              label: "knowledge graph",
              value: graphState ? (
                graphState === "UNAVAILABLE" ? (
                  `UNAVAILABLE${ctx.knowledge_graph?.detail ? ` (${ctx.knowledge_graph.detail})` : ""}`
                ) : (
                  graphState
                )
              ) : (
                <span>
                  UNKNOWN
                  <span className="ml-2 text-[11px] text-white/35">
                    no live graph state published · binding reports {graphBinding}
                  </span>
                </span>
              ),
            },
          ]}
        />
        <p className="mt-3 text-[11px] leading-relaxed text-white/35">
          Each list is bounded by the endpoint. “none recorded” is a store that answered with no records;
          “not published” is a source this projection did not carry. They are not the same claim.
        </p>
      </Panel>

      <Panel>
        <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">
          Binding state · actual, not inferred
        </p>
        <ul className="flex flex-wrap gap-2">
          {bindings.map(([key, value]) => (
            <li
              key={key}
              title={value}
              data-binding-state={value}
              className={`rounded px-2 py-1 font-mono text-[10px] uppercase tracking-widest ${
                value === "UNKNOWN"
                  ? "border border-dashed border-white/20 text-white/40"
                  : value === "UNAVAILABLE"
                    ? "border border-gold/30 text-gold/70"
                    : "border border-emerald/30 text-emerald/80"
              }`}
              data-testid={`binding-${key}`}
            >
              {BINDING_LABELS[key] ?? key} · {bindingLabel(value)}
              {bindingLabel(value) === value ? null : (
                <span className="ml-1 text-[9px] text-white/30">{value}</span>
              )}
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs leading-relaxed text-white/45">
          A binding is a store-level fact. “Project store bound” says the project&apos;s store answered
          this read; it does not say the module behind it has performed its operation. No probe result
          is published on this contract, so this canvas never claims one — only a live check could.
        </p>
        {ctx.epistemic_boundary && (
          <p className="mt-2 text-xs text-white/40">{ctx.epistemic_boundary}</p>
        )}
      </Panel>

      {/*
        Last, as the hierarchy requires: identity, then what the template
        declares, then the resources, then the binding states, and only then the
        raw document. The contract is preserved verbatim here — nothing in the
        summary above is the only copy of anything.
      */}
      <Panel data-testid="runtime-diagnostics-panel">
        <ContractDiagnostics
          raw={contract.raw}
          retrievedAt={ctx.retrieved_at}
          boundary={ctx.epistemic_boundary}
        />
      </Panel>
    </div>
  );
}
