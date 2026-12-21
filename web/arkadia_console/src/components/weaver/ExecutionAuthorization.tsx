/**
 * Weaver — engineering authorization surface (Phase 6 D3).
 *
 * Renders the requests a human is asked to authorize (`/api/weaver/approvals`),
 * shows the **exact** specification and scope the server stored, and decides
 * them. It is the interface half of the capability; every rule lives server-side.
 *
 * The distinction this surface exists to make legible:
 *
 *   A proposal is not an authorization, and an authorization is not an execution.
 *
 * Approving mints an authority record. It does not run anything, open a branch,
 * or publish. The surface says so on every decision rather than letting a green
 * tick imply work happened.
 *
 * The `Govern` affordance below is a *usability* hint, not enforcement: it reads
 * the hydrated profile only to disable a button the server would refuse anyway.
 * The server derives the decider from the authenticated identity and checks
 * `Govern` itself (`api/authorization_routes.py`), so a client that lies about
 * its role gains nothing.
 */
import { useState } from "react";
import { Panel, ContractState } from "../ui";
import { useAuth } from "../../contexts/AuthContext";
import { useHydration } from "../../lib/useHydration";
import { apiRequest, ApiError } from "../../lib/apiClient";
import { endpoints, weaverApprovalDecision } from "../../lib/endpoints";
import type { NodeProfile } from "../../lib/types";

interface ApprovalSpec {
  pass_id: string;
  objective: string;
  base_sha: string;
  allowed_paths: string[];
  forbidden_paths: string[];
  required_tests: string[];
  non_goals: string[];
  project_ref: string | null;
  repository: string | null;
  session_ref: string | null;
  publication_required: boolean;
}

interface ApprovalScope {
  project_ref?: string;
  repository?: string;
  session_ref?: string;
  checkout_ref?: string;
  operations?: string[];
  spec_hash?: string;
}

export interface AuthorizationRequest {
  request_id: string;
  state: string;
  subject: string;
  project_ref: string;
  repository: string;
  session_ref: string;
  checkout_ref: string | null;
  spec: ApprovalSpec;
  scope: ApprovalScope;
  operations: string[];
  digest: string;
  created_at: number | null;
  expires_at: number | null;
  decided_at: number | null;
  decided_by: string | null;
  authorization_id: string | null;
  /** D12: the exact artifact a decision covers. Null until one is bound. */
  artifact: {
    digest: string;
    base_sha: string;
    files: { path: string; operation?: string; content_hash?: string }[];
  } | null;
}

interface ApprovalList {
  approvals: AuthorizationRequest[];
}

interface DecisionResponse {
  request_id: string;
  state: string;
  authorization_id: string | null;
  decided_by: string;
  executed: boolean;
}

/** Advisory only — see the module note. The server decides. */
function mayDecide(profile: NodeProfile | null): boolean {
  if (!profile) return false;
  return profile.role === "Flamekeeper" || (profile.access_level ?? 0) >= 3;
}

function when(value: number | null): string {
  if (!value) return "—";
  return new Date(value * 1000).toISOString().replace("T", " ").slice(0, 19);
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col">
      <span className="font-mono text-[10px] uppercase tracking-widest text-white/35">{label}</span>
      <span className="break-all font-mono text-xs text-white/75">{value}</span>
    </div>
  );
}

function PathList({ label, paths }: { label: string; paths: string[] }) {
  return (
    <div>
      <span className="font-mono text-[10px] uppercase tracking-widest text-white/35">{label}</span>
      {paths.length ? (
        <ul className="mt-1 space-y-0.5">
          {paths.map((p) => (
            <li key={p} className="break-all font-mono text-xs text-white/70">
              {p}
            </li>
          ))}
        </ul>
      ) : (
        <p className="font-mono text-xs text-white/30">none</p>
      )}
    </div>
  );
}

function RequestDetail({
  request,
  outcome,
  mayDecide,
  busy,
  onDecide,
}: {
  request: AuthorizationRequest;
  outcome: DecisionResponse | null;
  mayDecide: boolean;
  busy: boolean;
  onDecide: (verb: "approve" | "decline") => void;
}) {
  const decided = request.state !== "PENDING";
  return (
    <div className="mt-4 rounded border border-line bg-ink/40 p-4" data-testid="weaver-authorization-detail">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-mono text-xs text-white/80">{request.spec.objective}</span>
        <span
          className="font-mono text-[11px] uppercase tracking-wider text-gold"
          data-testid="weaver-authorization-state"
          data-state={request.state}
        >
          {request.state}
        </span>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Field label="project" value={request.project_ref} />
        <Field label="repository" value={request.repository} />
        <Field label="session" value={request.session_ref} />
        <Field label="base" value={request.spec.base_sha.slice(0, 12)} />
      </div>

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <PathList label="allowed paths" paths={request.spec.allowed_paths} />
        <PathList label="forbidden paths" paths={request.spec.forbidden_paths} />
        <PathList label="required tests" paths={request.spec.required_tests} />
        <PathList label="non-goals" paths={request.spec.non_goals} />
      </div>

      <div className="mt-3 rounded border border-line/60 p-2">
        <span className="font-mono text-[10px] uppercase tracking-widest text-white/35">
          artifact under decision
        </span>
        {request.artifact ? (
          <div className="mt-1 space-y-1">
            <Field label="artifact digest" value={request.artifact.digest} />
            <Field
              label="files"
              value={request.artifact.files.map((f) => f.path).join(", ") || "none"}
            />
          </div>
        ) : (
          <p className="mt-1 text-xs text-white/50" data-testid="weaver-authorization-no-artifact">
            No artifact is bound. A scope alone is not reviewable, so there is nothing to
            authorize yet — produce and bind the exact change first.
          </p>
        )}
      </div>

      <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Field label="operations" value={request.operations.join(", ") || "none"} />
        <Field label="checkout" value={request.checkout_ref ?? "unbound"} />
        <Field label="expires" value={when(request.expires_at)} />
        <Field label="digest" value={request.digest.slice(0, 16)} />
      </div>

      {!decided && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={!mayDecide || busy || !request.artifact}
            onClick={() => onDecide("approve")}
            title={request.artifact ? undefined : "No artifact is bound to this request"}
            className="rounded border border-gold/60 px-3 py-1 font-mono text-[11px] uppercase tracking-widest text-gold disabled:opacity-40"
            data-testid="weaver-authorization-approve"
          >
            Authorize
          </button>
          <button
            type="button"
            disabled={!mayDecide || busy}
            onClick={() => onDecide("decline")}
            className="rounded border border-line px-3 py-1 font-mono text-[11px] uppercase tracking-widest text-white/60 disabled:opacity-40"
            data-testid="weaver-authorization-decline"
          >
            Decline
          </button>
          {!mayDecide && (
            <span className="font-mono text-[10px] uppercase tracking-widest text-white/35">
              requires Govern authority
            </span>
          )}
        </div>
      )}

      <p className="mt-3 text-xs text-white/45">
        Authorizing records a decision. It does not execute, open a branch, or publish.
      </p>

      {outcome && outcome.request_id === request.request_id && (
        <p className="mt-2 font-mono text-xs text-emerald" data-testid="weaver-authorization-outcome">
          {outcome.state}
          {outcome.authorization_id ? ` · ${outcome.authorization_id}` : ""} · executed=false
        </p>
      )}
    </div>
  );
}

export function ExecutionAuthorization() {
  const { isAuthenticated, profile } = useAuth();
  const requests = useHydration<ApprovalList>(
    endpoints.weaverApprovals,
    (p) => apiRequest<ApprovalList>(p),
    [isAuthenticated],
    isAuthenticated,
  );
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [outcome, setOutcome] = useState<DecisionResponse | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  const items = requests.data?.approvals ?? [];
  const current = items.find((r) => r.request_id === selected) ?? items[0] ?? null;

  async function decide(verb: "approve" | "decline") {
    if (!current) return;
    setBusy(true);
    setFailure(null);
    try {
      // D12: an approval authorizes an artifact, not a scope. The server refuses
      // an approval that binds none, so the artifact is what is sent.
      const result = await apiRequest<DecisionResponse>(
        weaverApprovalDecision(current.request_id, verb),
        {
          method: "POST",
          body: JSON.stringify(
            verb === "approve" ? { artifact: current.artifact } : {},
          ),
        },
      );
      setOutcome(result);
      // Re-read rather than patch local state: the server is the record.
      requests.reload();
    } catch (error) {
      setFailure(error instanceof ApiError ? error.message : "The decision was not recorded");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel className="mb-4">
      <p className="mb-1 font-mono text-[11px] uppercase tracking-widest text-white/40">
        Execution authorization
      </p>
      <p className="mb-4 text-xs text-white/40">
        A proposal is not an authorization. Review the exact specification below; authorizing
        records the decision and nothing else.
      </p>

      {failure && (
        <p className="mb-3 text-xs text-red-300" data-testid="weaver-authorization-error">
          {failure}
        </p>
      )}

      {requests.state === "ready" ? (
        items.length === 0 ? (
          <p className="text-xs text-white/40" data-testid="weaver-authorization-empty">
            Nothing is awaiting a decision for this identity.
          </p>
        ) : (
          <>
            <ul className="space-y-2">
              {items.map((request) => (
                <li key={request.request_id}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelected(request.request_id);
                      setOutcome(null);
                      setFailure(null);
                    }}
                    className={`w-full rounded border px-3 py-2 text-left ${
                      current?.request_id === request.request_id
                        ? "border-gold/50 bg-ink/60"
                        : "border-line bg-ink/30"
                    }`}
                    data-testid={`weaver-authorization-${request.request_id}`}
                  >
                    <span className="flex flex-wrap items-baseline justify-between gap-2">
                      <span className="font-mono text-xs text-white/80">
                        {request.spec.objective}
                      </span>
                      <span
                        className="font-mono text-[10px] uppercase tracking-widest text-white/45"
                        data-state={request.state}
                      >
                        {request.state}
                      </span>
                    </span>
                    <span className="mt-1 block font-mono text-[10px] uppercase tracking-wider text-white/35">
                      {request.project_ref} · {request.repository} · {request.spec.allowed_paths.length} path(s)
                    </span>
                  </button>
                </li>
              ))}
            </ul>

            {current && (
              <RequestDetail
                request={current}
                outcome={outcome}
                mayDecide={mayDecide(profile)}
                busy={busy}
                onDecide={decide}
              />
            )}
          </>
        )
      ) : (
        <ContractState
          state={requests.state}
          error={requests.error?.message ?? null}
          onRetry={requests.reload}
        />
      )}
    </Panel>
  );
}
