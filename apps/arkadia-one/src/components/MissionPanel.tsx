/**
 * Arkadia One — the authenticated project-to-evidence mission panel.
 *
 * The panel is deliberately not a wizard. Each consequential step is a
 * separate server call and a separate human act:
 *
 *   deploy a bounded agent -> create a project-bound session (PROPOSED)
 *   -> attempt execution (the backend refuses) -> record human authorization
 *   -> execute READ/LIST + authorized GIT_STATUS -> read the evidence back.
 *
 * It never fabricates a project, session, authorization, event, artifact or
 * evidence record. A refused or unavailable backend condition is rendered as
 * the refusal it is.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ApiError,
  READ_ONLY_ROLES,
  SESSION_STATE_MEANING,
  forgetMissionSession,
  recallMissionSession,
  rememberMissionSession,
} from "../canonical";
import type {
  AgentRole,
  LabArtifactRecord,
  LabEvent,
  LabEvidenceRecord,
  LabProviderStatus,
  LabRunResult,
  LabSession,
  LabSessionView,
  MissionSessionHint,
  ProjectRef,
  WorkspaceRef,
} from "../canonical";
import {
  READ_ONLY_OPERATIONS,
  realMissionApi,
  type IsolatedRuntimeHealth,
  type MissionApi,
  type ReadOnlyOperation,
  type RepositoryObservation,
} from "../lib/missionApi";
import {
  OPERATION_LABELS,
  authorizationOperations,
  bindingBlockReason,
  buildReadOperations,
  canAttemptBeforeAuthorization,
  canAuthorize,
  canCreateMission,
  canExecute,
  hasAuthorization,
  isReviewBoundary,
  operationBlockReason,
  parseTargets,
  readTerminal,
} from "../lib/missionFlow";

interface MissionPanelProps {
  uid: string;
  project: ProjectRef | null;
  workspace: WorkspaceRef | null;
  api?: MissionApi;
}

interface StepRecord {
  label: string;
  detail: string;
  ok: boolean;
  at: string;
}

type EvidenceState = "IDLE" | "LOADING" | "LIVE" | "EMPTY" | "UNAVAILABLE" | "FAILED";

function stamp(): string {
  return new Date().toISOString().replace("T", " ").slice(0, 19);
}

function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    return `${error.status ?? "—"} ${error.kind}: ${error.message}`;
  }
  return error instanceof Error ? error.message : String(error);
}

function classifyEvidenceFailure(error: unknown): EvidenceState {
  if (
    error instanceof ApiError &&
    (error.kind === "NETWORK_ERROR" || [401, 403, 404, 503].includes(error.status ?? 0))
  ) {
    return "UNAVAILABLE";
  }
  return "FAILED";
}

function text(record: object, key: string, fallback = "—"): string {
  const value = (record as Record<string, unknown>)[key];
  if (typeof value === "string" && value.trim()) return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

function json(record: object, key: string, fallback: string): string {
  const value = (record as Record<string, unknown>)[key];
  if (value === undefined || value === null) return fallback;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return fallback;
  }
}

function StateChip({ state }: { state: string }) {
  return (
    <span className="state-chip" data-testid="state-chip">
      {state}
    </span>
  );
}

export function MissionPanel({ uid, project, workspace, api = realMissionApi }: MissionPanelProps) {
  const [role, setRole] = useState<AgentRole>("SENTINEL");
  const [objective, setObjective] = useState("Read-only inspection of the selected project");
  const [targetsRaw, setTargetsRaw] = useState("");
  const [enabled, setEnabled] = useState<ReadOnlyOperation[]>(["read", "list", "git_status"]);

  const [agentId, setAgentId] = useState<string | null>(null);
  const [session, setSession] = useState<LabSession | null>(null);
  const [run, setRun] = useState<LabRunResult | null>(null);
  const [view, setView] = useState<LabSessionView | null>(null);
  const [events, setEvents] = useState<LabEvent[]>([]);
  const [evidence, setEvidence] = useState<LabEvidenceRecord[]>([]);
  const [artifacts, setArtifacts] = useState<LabArtifactRecord[]>([]);
  const [evidenceState, setEvidenceState] = useState<EvidenceState>("IDLE");
  const [evidenceError, setEvidenceError] = useState<string | null>(null);

  const [repository, setRepository] = useState<RepositoryObservation | null>(null);
  const [repositoryError, setRepositoryError] = useState<string | null>(null);

  const [providers, setProviders] = useState<LabProviderStatus[]>([]);
  const [providerError, setProviderError] = useState<string | null>(null);

  const [runtimeHealth, setRuntimeHealth] = useState<IsolatedRuntimeHealth | null>(null);
  const [runtimeHealthState, setRuntimeHealthState] = useState<
    "IDLE" | "LOADING" | "LIVE" | "UNAVAILABLE" | "FAILED"
  >("IDLE");
  const [runtimeHealthError, setRuntimeHealthError] = useState<string | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);
  const [steps, setSteps] = useState<StepRecord[]>([]);

  const [resumable, setResumable] = useState<MissionSessionHint | null>(null);
  const [resumeScopeKnown, setResumeScopeKnown] = useState<boolean | null>(null);

  const activeSessionId = useRef<string | null>(null);

  const targets = useMemo(() => parseTargets(targetsRaw), [targetsRaw]);
  const operationError = operationBlockReason(enabled, targets);
  const bindingError = bindingBlockReason(project, workspace);
  const authorized = hasAuthorization(session);

  const note = useCallback((label: string, detail: string, ok = true) => {
    setSteps((previous) => [...previous, { label, detail, ok, at: stamp() }]);
  }, []);

  const applyView = useCallback((next: LabSessionView) => {
    if (!next.session) {
      setEvidenceState("UNAVAILABLE");
      setEvidenceError("The canonical session view did not include a session.");
      return;
    }
    activeSessionId.current = next.session.session_id;
    setSession(next.session);
    setView(next);
    setEvents(Array.isArray(next.events) ? next.events : []);
    const nextEvidence = Array.isArray(next.evidence) ? next.evidence : [];
    const nextArtifacts = Array.isArray(next.artifacts) ? next.artifacts : [];
    setEvidence(nextEvidence);
    setArtifacts(nextArtifacts);
    setEvidenceState(nextEvidence.length > 0 || nextArtifacts.length > 0 ? "LIVE" : "EMPTY");
    setEvidenceError(null);
    const runs = Array.isArray(next.runs) ? next.runs : [];
    if (runs.length > 0) {
      setRun(runs[runs.length - 1] as unknown as LabRunResult);
    }
  }, []);

  const refresh = useCallback(
    async (sessionId: string) => {
      if (activeSessionId.current !== sessionId) return;
      setEvidenceState("LOADING");
      setEvidenceError(null);
      try {
        const next = await api.getSessionView(sessionId);
        if (activeSessionId.current !== sessionId) return;
        applyView(next);
      } catch (caught) {
        if (activeSessionId.current !== sessionId) return;
        setEvidenceState(classifyEvidenceFailure(caught));
        setEvidenceError(describeError(caught));
      }
    },
    [api, applyView],
  );

  useEffect(() => {
    let cancelled = false;
    api
      .getGatewayView()
      .then((gateway) => {
        if (cancelled) return;
        setProviders(Array.isArray(gateway.catalog) ? gateway.catalog : []);
        setProviderError(null);
      })
      .catch((caught) => {
        if (cancelled) return;
        setProviders([]);
        setProviderError(describeError(caught));
      });
    return () => {
      cancelled = true;
    };
  }, [api]);

  useEffect(() => {
    if (!project?.id) {
      setRuntimeHealth(null);
      setRuntimeHealthState("IDLE");
      setRuntimeHealthError(null);
      return;
    }
    let cancelled = false;
    setRuntimeHealthState("LOADING");
    setRuntimeHealthError(null);
    api
      .getIntegrationHealth(project.id)
      .then((health) => {
        if (cancelled) return;
        setRuntimeHealth(health);
        setRuntimeHealthState(
          health.capabilities?.isolated_execution?.state === "AVAILABLE" ? "LIVE" : "UNAVAILABLE",
        );
      })
      .catch((caught) => {
        if (cancelled) return;
        setRuntimeHealth(null);
        setRuntimeHealthState("FAILED");
        setRuntimeHealthError(describeError(caught));
      });
    return () => {
      cancelled = true;
    };
  }, [api, project?.id]);

  useEffect(() => {
    const retained = recallMissionSession(uid);
    if (!retained) return;
    let cancelled = false;
    api
      .getSessionView(retained.session_id)
      .then((next) => {
        if (cancelled) return;
        if (!next.session) {
          forgetMissionSession(uid);
          setResumable(null);
          return;
        }
        setResumable({
          ...retained,
          session_id: next.session.session_id,
          objective: next.session.objective,
        });
      })
      .catch(() => {
        if (cancelled) return;
        forgetMissionSession(uid);
        setResumable(null);
      });
    return () => {
      cancelled = true;
    };
  }, [api, uid]);

  const reset = useCallback(() => {
    forgetMissionSession(uid);
    activeSessionId.current = null;
    setAgentId(null);
    setSession(null);
    setRun(null);
    setView(null);
    setEvents([]);
    setEvidence([]);
    setArtifacts([]);
    setEvidenceState("IDLE");
    setEvidenceError(null);
    setRepository(null);
    setRepositoryError(null);
    setError(null);
    setRefusal(null);
    setSteps([]);
    setResumable(null);
    setResumeScopeKnown(null);
  }, [uid]);

  const toggleOperation = useCallback((operation: ReadOnlyOperation) => {
    setEnabled((previous) =>
      previous.includes(operation)
        ? previous.filter((item) => item !== operation)
        : [...previous, operation],
    );
  }, []);

  const onDeployAgent = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const agent = await api.registerAgent(role, `${role} Arkadia One mission agent`);
      setAgentId(agent.agent_id);
      note("Agent deployed", `${agent.agent_id} · role ${agent.role} · capabilities ${(agent.capabilities ?? []).join(",")}`);
    } catch (caught) {
      const detail = describeError(caught);
      setError(detail);
      note("Agent deployment failed", detail, false);
    } finally {
      setBusy(false);
    }
  }, [api, note, role]);

  const onCreateMission = useCallback(async () => {
    if (bindingError) {
      setError(bindingError);
      note("Mission creation blocked", bindingError, false);
      return;
    }
    if (operationError) {
      setError(operationError);
      note("Mission creation blocked", operationError, false);
      return;
    }
    if (!agentId || !project || !workspace || !objective.trim()) {
      setError("Deploy an agent and provide an objective before creating the mission.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api.createSession(workspace.id, agentId, objective.trim(), project.id);
      activeSessionId.current = created.session_id;
      setSession(created);
      rememberMissionSession(uid, created.session_id, created.objective || objective.trim(), targets);
      setResumeScopeKnown(true);
      note(
        "Mission created",
        `${created.session_id} · state ${created.state} · project ${project.id} · canonical workspace ${workspace.id}`,
      );
      await refresh(created.session_id);
    } catch (caught) {
      const detail = describeError(caught);
      setError(detail);
      note("Mission creation failed", detail, false);
    } finally {
      setBusy(false);
    }
  }, [agentId, api, bindingError, note, objective, operationError, project, refresh, targets, uid, workspace]);

  const onAttemptBeforeAuthorization = useCallback(async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    setRefusal(null);
    try {
      const readOperations = buildReadOperations(targets, enabled);
      if (readOperations.length > 0) {
        await api.executeReadOnly(session.session_id, objective.trim(), readOperations, ["read succeeds"]);
      } else if (enabled.includes("git_status")) {
        await api.observeRepository(session.session_id);
      } else {
        setRefusal("No permitted operation is selected.");
        return;
      }
      note("BOUNDARY NOT ENFORCED", "A read-only operation succeeded without an authorization record.", false);
      setError("BOUNDARY NOT ENFORCED: the backend accepted a pre-authorization operation.");
    } catch (caught) {
      const detail = describeError(caught);
      setRefusal(detail);
      note("Execution refused by the backend (expected)", detail, false);
    } finally {
      setBusy(false);
    }
  }, [api, enabled, note, objective, session, targets]);

  const onAuthorize = useCallback(async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.authorizeSession(session.session_id, authorizationOperations(enabled), 60);
      setSession(result.session);
      note(
        "Human authorization recorded",
        `${result.authorization.authorization_id} · originated_by ${result.authorization.originated_by} · operations ${(result.authorization.operations_allowed ?? []).join(",")} · merge ${String(result.authorization.merge)} · production ${String(result.authorization.production)}`,
      );
      await refresh(result.session.session_id);
    } catch (caught) {
      const detail = describeError(caught);
      setError(detail);
      note("Authorization failed", detail, false);
    } finally {
      setBusy(false);
    }
  }, [api, enabled, note, refresh, session]);

  const onExecute = useCallback(async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    setRepositoryError(null);
    const readOperations = buildReadOperations(targets, enabled);
    const wantsGitStatus = enabled.includes("git_status");
    try {
      if (readOperations.length > 0) {
        try {
          const result = await api.executeReadOnly(
            session.session_id,
            objective.trim(),
            readOperations,
            ["the bounded read-only operation is recorded"],
          );
          setRun(result);
          if (result.state === "BLOCKED" || result.result_state === "BLOCKED") {
            const workerUnavailable = [
              "worker_unavailable",
              "worker_unreachable",
              "worker_capacity_unavailable",
              "worker_misconfigured",
              "worker_auth_rejected",
              "worker_response_invalid",
            ].includes(result.failure_kind ?? "");
            const detail = workerUnavailable
              ? "Isolated runtime unavailable. The mission remains preserved and resumable; no execution occurred."
              : result.failure_kind
                ? `Mission blocked (${result.failure_kind}). ${result.summary ?? ""}`.trim()
                : `Mission blocked. ${result.summary ?? "The backend recorded a blocked run."}`;
            setError(detail);
            note("Bounded run blocked", `${result.run_id} · ${result.failure_kind ?? "blocked"}`, false);
          } else {
            note(
              "Bounded run complete",
              `${result.run_id} · state ${result.state} · result ${result.result_state}`,
            );
          }
        } catch (caught) {
          const detail = describeError(caught);
          setError(detail);
          note("Bounded run failed", detail, false);
        }
      }
      if (wantsGitStatus) {
        try {
          const observation = await api.observeRepository(session.session_id);
          setRepository(observation);
          note(
            "GIT_STATUS observed",
            `branch ${observation.repository.branch ?? "unknown"} · head ${observation.repository.short_head ?? "unknown"} · changes ${observation.changes.count ?? "unknown"}`,
          );
        } catch (caught) {
          const detail = describeError(caught);
          setRepositoryError(detail);
          note("GIT_STATUS refused or unavailable", detail, false);
        }
      }
      if (readOperations.length === 0 && !wantsGitStatus) {
        setError("No permitted read-only operation is selected.");
      }
      await refresh(session.session_id);
    } finally {
      setBusy(false);
    }
  }, [api, enabled, note, objective, refresh, session, targets]);

  const onRefresh = useCallback(() => {
    if (!session) return;
    void refresh(session.session_id);
  }, [refresh, session]);

  const onResume = useCallback(async () => {
    if (!resumable) return;
    setBusy(true);
    setError(null);
    setEvidenceState("LOADING");
    setEvidenceError(null);
    try {
      const next = await api.getSessionView(resumable.session_id);
      activeSessionId.current = next.session.session_id;
      applyView(next);
      setAgentId(next.session.agent_id);
      setObjective(next.session.objective);
      if (resumable.targets && resumable.targets.length > 0) {
        setTargetsRaw(resumable.targets.join(", "));
        setResumeScopeKnown(true);
      } else {
        setTargetsRaw("");
        setResumeScopeKnown(false);
      }
      setResumable(null);
      note(
        "Mission resumed from the server",
        `${next.session.session_id} · state ${next.session.state} · ${(next.runs ?? []).length} run(s) · ${(next.events ?? []).length} event(s) · authorization ${next.session.authorization_ref ?? "none attached"}`,
      );
      if (next.session.authorization_ref && !(next.runs ?? []).length) {
        note(
          "Authorization not reconstructed",
          `${next.session.authorization_ref} is attached, but no served route reads an authorization record back. Its terms are not recreated locally.`,
          false,
        );
      }
    } catch (caught) {
      const detail = describeError(caught);
      setError(detail);
      setEvidenceState(classifyEvidenceFailure(caught));
      setEvidenceError(detail);
      forgetMissionSession(uid);
      setResumable(null);
      note("Resume failed", detail, false);
    } finally {
      setBusy(false);
    }
  }, [api, applyView, note, resumable, uid]);

  const terminal = readTerminal(session?.state);
  const canCreate = canCreateMission({
    agentId,
    objective,
    targets,
    enabled,
    project,
    workspace,
    session,
    busy,
  });
  const canAttempt = canAttemptBeforeAuthorization(session, busy) && operationError === null;
  const canRecordAuthorization = canAuthorize(session, busy) && operationError === null;
  const runtimeReady =
    runtimeHealthState === "LIVE" &&
    runtimeHealth?.capabilities?.isolated_execution?.state === "AVAILABLE";
  const canRun = canExecute({ session, run, busy, enabled, targets, runtimeReady });

  const dispatchable = providers.filter((provider) => provider.dispatchable);
  const nextDecision = !agentId
    ? "Deploy the read-only mission agent."
    : !session
      ? bindingError ?? "Confirm the scope and create the project-bound mission."
      : !authorized
        ? "Attempt execution to observe the backend refusal, then record a separate human authorization."
        : !canRun
          ? `The substrate reports ${session.state}; execution is not available until it is AUTHORIZED or QUEUED and no run is recorded.`
          : "Execute the permitted read-only operations and review the returned evidence.";

  return (
    <section className="panel" data-testid="arkadia-one-mission">
      <header className="panel-head">
        <div>
          <p className="eyebrow">Mission control</p>
          <h2>Authenticated project-to-evidence workflow</h2>
        </div>
        <button type="button" className="ghost" onClick={reset} disabled={busy} data-testid="mission-reset">
          Reset
        </button>
      </header>

      <div className="next" data-testid="mission-next-decision">
        <span className="eyebrow">Next decision</span>
        <p>{nextDecision}</p>
      </div>

      {resumable ? (
        <div className="notice" data-testid="mission-resume-offer">
          <p>
            A mission from a previous visit is still on the substrate:{" "}
            <code>{resumable.session_id}</code>. Resuming re-reads its session, state, events and
            evidence from the server. Targets come from a user-scoped local hint because the session
            contract does not return them; without the hint, execution stays disabled. Authorization
            is not reconstructed.
          </p>
          <div className="row">
            <button type="button" onClick={onResume} disabled={busy} data-testid="mission-resume">
              Resume mission
            </button>
            <button
              type="button"
              className="ghost"
              onClick={() => {
                forgetMissionSession(uid);
                setResumable(null);
              }}
              disabled={busy}
              data-testid="mission-resume-dismiss"
            >
              Start fresh
            </button>
          </div>
        </div>
      ) : null}

      <div className="binding" data-testid="mission-binding">
        {bindingError ? (
          <p className="blocked" data-testid="binding-blocked">
            {bindingError}
          </p>
        ) : (
          <p>
            Bound to project <code>{project?.id}</code> ({project?.name}) and the canonical workspace{" "}
            <code>{workspace?.id}</code> ({workspace?.displayName}). Selecting a project grants nothing;
            authorization remains a separate human act.
          </p>
        )}
      </div>

      <div className="grid">
        <label>
          <span className="eyebrow">Agent role</span>
          <select
            value={role}
            onChange={(event) => setRole(event.target.value as AgentRole)}
            disabled={Boolean(agentId) || busy}
            data-testid="mission-role"
          >
            {READ_ONLY_ROLES.map((candidate) => (
              <option key={candidate} value={candidate}>
                {candidate} (read-only role)
              </option>
            ))}
          </select>
        </label>

        <label>
          <span className="eyebrow">Read targets (comma or newline separated)</span>
          <input
            value={targetsRaw}
            onChange={(event) => setTargetsRaw(event.target.value)}
            disabled={Boolean(session) || Boolean(run) || busy}
            placeholder="README.md, src/"
            data-testid="mission-targets"
          />
        </label>
      </div>

      <label>
        <span className="eyebrow">Mission objective</span>
        <input
          value={objective}
          onChange={(event) => setObjective(event.target.value)}
          disabled={Boolean(session) || Boolean(run) || busy}
          data-testid="mission-objective"
        />
      </label>

      <fieldset className="operations" data-testid="mission-operations">
        <legend className="eyebrow">Permitted read-only operations</legend>
        {READ_ONLY_OPERATIONS.map((operation) => (
          <label key={operation} className="check">
            <input
              type="checkbox"
              checked={enabled.includes(operation)}
              onChange={() => toggleOperation(operation)}
              disabled={Boolean(session) || Boolean(run) || busy}
              data-testid={`operation-${operation}`}
            />
            <span>{OPERATION_LABELS[operation]}</span>
          </label>
        ))}
        <p className="muted">
          The execute request is `requires_write: false`. No write, commit, push, merge or deploy
          control exists in this surface.
        </p>
      </fieldset>

      {operationError ? (
        <p className="blocked" data-testid="operation-blocked">
          {operationError}
        </p>
      ) : null}

      <div className="row">
        <button type="button" onClick={onDeployAgent} disabled={Boolean(agentId) || busy} data-testid="mission-deploy-agent">
          1 · Deploy agent
        </button>
        <button type="button" onClick={onCreateMission} disabled={!canCreate} data-testid="mission-create">
          2 · Create mission
        </button>
        <button type="button" onClick={onAttemptBeforeAuthorization} disabled={!canAttempt} data-testid="mission-attempt">
          3 · Attempt before authorization
        </button>
        <button type="button" onClick={onAuthorize} disabled={!canRecordAuthorization} data-testid="mission-authorize">
          4 · Record human authorization
        </button>
        <button type="button" onClick={onExecute} disabled={!canRun} data-testid="mission-execute">
          5 · Execute read-only mission
        </button>
        <button type="button" className="ghost" onClick={onRefresh} disabled={!session || busy} data-testid="mission-refresh">
          Refresh evidence
        </button>
      </div>

      {session && enabled.some((operation) => operation !== "git_status") && runtimeHealthState !== "IDLE" && !runtimeReady ? (
        <p className="blocked" data-testid="mission-runtime-gate">
          Execution is gated until the isolated runtime reports AVAILABLE.
        </p>
      ) : null}

      {refusal ? (
        <div className="refusal" data-testid="mission-refusal">
          <strong>Backend refusal recorded.</strong> {refusal}
        </div>
      ) : null}

      {error ? (
        <p className="error" data-testid="mission-error">
          {error}
        </p>
      ) : null}

      <div className="card" data-testid="mission-runtime-health">
        <div className="row between">
          <p className="eyebrow">Isolated runtime readiness</p>
          <StateChip state={runtimeHealthState} />
        </div>
        {runtimeHealthState === "IDLE" ? (
          <p className="muted">Select a project to read isolated-runtime readiness.</p>
        ) : null}
        {runtimeHealthState === "LOADING" ? (
          <p className="muted">Reading the canonical integration-health surface…</p>
        ) : null}
        {runtimeHealthState === "FAILED" ? (
          <p className="error">Runtime health read failed: {runtimeHealthError ?? "detail unavailable"}.</p>
        ) : null}
        {runtimeHealth ? (
          <>
            <p className="muted">
              state {runtimeHealth.capabilities?.isolated_execution?.state ?? "unknown"} ·
              transport {runtimeHealth.capabilities?.isolated_execution?.detail?.transport ?? "unknown"} ·
              worker {runtimeHealth.capabilities?.isolated_execution?.detail?.worker_reachable ? "reachable" : "not reachable"}
            </p>
            {runtimeHealth.capabilities?.isolated_execution?.detail?.reason ? (
              <p className="blocked" data-testid="runtime-health-reason">
                {runtimeHealth.capabilities.isolated_execution.detail.reason}
              </p>
            ) : null}
            <dl>
              <div>
                <dt>worker</dt>
                <dd>{runtimeHealth.capabilities?.isolated_execution?.detail?.worker_configured ? "configured" : "missing"}</dd>
              </div>
              <div>
                <dt>signature</dt>
                <dd>{runtimeHealth.capabilities?.isolated_execution?.detail?.signature_configured ? "configured" : "missing"}</dd>
              </div>
              <div>
                <dt>image digest</dt>
                <dd>
                  {runtimeHealth.capabilities?.isolated_execution?.detail?.image_digest_configured ? "pinned" : "missing"}
                  {runtimeHealth.capabilities?.isolated_execution?.detail?.image_digest_matches === false
                    ? " · worker mismatch"
                    : ""}
                </dd>
              </div>
              <div>
                <dt>worker key</dt>
                <dd>
                  {runtimeHealth.capabilities?.isolated_execution?.detail?.key_id_matches === false
                    ? "mismatch"
                    : runtimeHealth.capabilities?.isolated_execution?.detail?.key_id_matches === true
                      ? "matched"
                      : "unknown"}
                </dd>
              </div>
              <div>
                <dt>image</dt>
                <dd>{runtimeHealth.capabilities?.isolated_execution?.detail?.image_present ? "present" : "missing"}</dd>
              </div>
              <div>
                <dt>runtime</dt>
                <dd>{runtimeHealth.capabilities?.isolated_execution?.detail?.runtime_available ? "available" : "unavailable"}</dd>
              </div>
              <div>
                <dt>smoke test</dt>
                <dd>{runtimeHealth.capabilities?.isolated_execution?.detail?.smoke_test_passed ? "passed" : "not passed"}</dd>
              </div>
              {runtimeHealth.capabilities?.isolated_execution?.detail?.transport === "worker" ? (
                <>
                  <div>
                    <dt>work root</dt>
                    <dd>{runtimeHealth.capabilities?.isolated_execution?.detail?.work_root_writable ? "writable" : "not writable"}</dd>
                  </div>
                  <div>
                    <dt>state store</dt>
                    <dd>{runtimeHealth.capabilities?.isolated_execution?.detail?.state_store_writable ? "writable" : "not writable"}</dd>
                  </div>
                </>
              ) : null}
            </dl>
          </>
        ) : null}
      </div>

      {session ? (
        <div className="session" data-testid="mission-session">
          <StateChip state={session.state} />
          <code>{session.session_id}</code>
          {session.project_ref ? <span className="muted">project {session.project_ref}</span> : null}
          <span className="muted">{session.workspace_ref}</span>
          {session.authorization_ref ? <span className="muted">auth {session.authorization_ref}</span> : null}
          <span className="muted">{SESSION_STATE_MEANING[session.state] ?? session.state}</span>
        </div>
      ) : null}

      {session ? (
        <div className={`terminal ${terminal.accepted ? "accepted" : isReviewBoundary(session.state) ? "review" : ""}`} data-testid="mission-terminal">
          <span className="eyebrow">Server-recorded terminal state</span>
          <p>{terminal.label}</p>
          <p className="muted">
            {view?.human_decision_required
              ? "The canonical session view reports human_decision_required = true."
              : "The canonical session view does not report a human decision requirement."}{" "}
            Merge and deployment remain separate human decisions.
          </p>
        </div>
      ) : null}

      {run ? (
        <div className="card" data-testid="mission-run">
          <p className="eyebrow">Bounded run</p>
          <dl>
            <div>
              <dt>run</dt>
              <dd data-testid="mission-run-id">{run.run_id}</dd>
            </div>
            <div>
              <dt>state</dt>
              <dd>
                <StateChip state={run.state} />
              </dd>
            </div>
            <div>
              <dt>result</dt>
              <dd>{run.result_state}</dd>
            </div>
            {run.failure_kind ? (
              <div>
                <dt>failure</dt>
                <dd data-testid="mission-run-failure">{run.failure_kind}</dd>
              </div>
            ) : null}
            <div>
              <dt>evidence refs</dt>
              <dd data-testid="mission-run-evidence">{(run.evidence_refs ?? []).join(", ") || "—"}</dd>
            </div>
          </dl>
          {(run.observations ?? []).length === 0 ? (
            <p className="muted">The run recorded no observations.</p>
          ) : (
            <ul className="observations">
              {(run.observations ?? []).map((observation, index) => (
                <li key={`${observation.kind}-${index}`}>
                  <p className="eyebrow">
                    {observation.kind} · {observation.target ?? "—"} · {observation.ok ? "ok" : "failed"}
                  </p>
                  {observation.error ? (
                    <p className="error">{observation.error}</p>
                  ) : (
                    <pre>{observation.content ?? "— empty —"}</pre>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}

      <div className="card" data-testid="mission-events">
        <p className="eyebrow">Substrate events · {events.length}</p>
        <p className="muted">Recorded by the backend, not narrated by this surface.</p>
        {events.length === 0 ? (
          <p className="muted">No events returned for this session.</p>
        ) : (
          <ol>
            {events.map((event) => (
              <li key={event.event_id}>
                <span className="muted">{event.sequence}</span> {event.event_type}
                {event.run_id ? <span className="muted"> · run {event.run_id}</span> : null}
              </li>
            ))}
          </ol>
        )}
      </div>

      <div className="card" data-testid="mission-evidence">
        <div className="row between">
          <p className="eyebrow">Recorded evidence &amp; artifacts</p>
          <StateChip state={evidenceState} />
        </div>
        {evidenceState === "LOADING" ? <p className="muted">Loading server-recorded evidence…</p> : null}
        {evidenceState === "EMPTY" ? <p className="muted">The server returned no evidence or artifacts yet.</p> : null}
        {evidenceState === "UNAVAILABLE" ? (
          <p className="blocked">Evidence unavailable. No local substitute is shown. {evidenceError}</p>
        ) : null}
        {evidenceState === "FAILED" ? (
          <p className="error">Evidence read failed: {evidenceError ?? "failure detail unavailable"}.</p>
        ) : null}
        {evidence.length > 0 ? (
          <ul className="records" data-testid="mission-evidence-list">
            {evidence.map((record) => (
              <li key={record.evidence_id}>
                <div className="row between">
                  <code>{record.evidence_id}</code>
                  <StateChip state={text(record, "state", "UNKNOWN")} />
                </div>
                <p>{text(record, "summary", "Summary not supplied by the server.")}</p>
                <p className="muted">
                  run {text(record, "run_ref", "not supplied")} · {text(record, "timestamp_utc", "timestamp unavailable")}
                </p>
                <details>
                  <summary>Provenance &amp; detail</summary>
                  <pre>{json(record, "provenance", "not supplied by the server")}</pre>
                  <pre>{json(record, "detail", "not supplied by the server")}</pre>
                </details>
              </li>
            ))}
          </ul>
        ) : null}
        {artifacts.length > 0 ? (
          <ul className="records" data-testid="mission-artifact-list">
            {artifacts.map((artifact) => (
              <li key={artifact.artifact_id}>
                <div className="row between">
                  <code>{artifact.artifact_id}</code>
                  <span className="muted">{text(artifact, "kind", "kind unavailable")}</span>
                </div>
                <p>{text(artifact, "title", "Title not supplied by the server.")}</p>
                <p className="muted">run {text(artifact, "run_id", "reference unavailable")}</p>
                <details>
                  <summary>Artifact content</summary>
                  <pre>{json(artifact, "content", "Content not supplied by the server.")}</pre>
                </details>
              </li>
            ))}
          </ul>
        ) : null}
      </div>

      <div className="card" data-testid="mission-repository">
        <p className="eyebrow">GIT_STATUS — canonical workspace repository observation</p>
        <p className="muted">
          Read-only git observation through the Lab boundary. This is the repository the Lab runs
          against, not the project file snapshot; the request carries this session id so the backend
          enforces the session-scoped `git_status` grant.
        </p>
        {repositoryError ? (
          <p className="blocked" data-testid="repository-blocked">
            {repositoryError}
          </p>
        ) : null}
        {repository ? (
          <dl>
            <div>
              <dt>branch</dt>
              <dd>{repository.repository.branch ?? "UNKNOWN"}</dd>
            </div>
            <div>
              <dt>head</dt>
              <dd>{repository.repository.short_head ?? "UNKNOWN"}</dd>
            </div>
            <div>
              <dt>working tree</dt>
              <dd>
                {repository.repository.clean === null
                  ? "UNKNOWN (not observed)"
                  : repository.repository.clean
                    ? "clean"
                    : "changes present"}
              </dd>
            </div>
            <div>
              <dt>changes</dt>
              <dd>
                {repository.changes.status === "unavailable"
                  ? `unavailable: ${repository.changes.reason ?? "reason unavailable"}`
                  : `${repository.changes.count ?? "UNKNOWN"} file(s)`}
              </dd>
            </div>
          </dl>
        ) : !repositoryError ? (
          <p className="muted">No GIT_STATUS observation has been recorded for this mission yet.</p>
        ) : null}
      </div>

      <div className="card" data-testid="mission-providers">
        <p className="eyebrow">Model provider readiness</p>
        {providerError ? (
          <p className="blocked">Provider gateway unavailable: {providerError}</p>
        ) : providers.length === 0 ? (
          <p className="muted">No provider catalog was returned by the gateway.</p>
        ) : (
          <ul>
            {providers.map((provider) => (
              <li key={provider.provider}>
                <code>{provider.provider}</code> · {provider.status}
                {provider.dispatchable ? " · dispatchable" : " · not dispatchable"}
              </li>
            ))}
          </ul>
        )}
        <p className="muted">
          {dispatchable.length === 0
            ? "No dispatchable model provider is configured. This slice does not use model-backed dispatch, so no worker output is fabricated; the permitted operations remain READ, LIST and GIT_STATUS."
            : "A dispatchable provider exists, but this slice still executes only the permitted read-only operations and records no model-generated work."}
        </p>
      </div>

      {steps.length > 0 ? (
        <div className="card" data-testid="mission-steps">
          <p className="eyebrow">Operator timeline</p>
          <ol>
            {steps.map((step, index) => (
              <li key={`${step.at}-${index}`}>
                <span className="muted">{step.at}</span>{" "}
                <strong className={step.ok ? "" : "warn"}>{step.label}</strong>{" "}
                <span className="muted">{step.detail}</span>
              </li>
            ))}
          </ol>
        </div>
      ) : null}

      {resumeScopeKnown === false ? (
        <p className="blocked" data-testid="resume-scope-unknown">
          The server confirms this session and objective, but the original read targets are unknown.
          Execution stays disabled; reset and start a new mission to define targets.
        </p>
      ) : null}
    </section>
  );
}
