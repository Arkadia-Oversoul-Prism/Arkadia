/**
 * Arkadia One — the authenticated project-to-evidence mission panel.
 *
 * The panel presents a guided progression over separate server calls and
 * separate human acts:
 *
 *   select a project -> define a bounded mission -> review the permitted
 *   operations -> record human authorization -> execute READ/LIST plus the
 *   authorized GIT_STATUS observation -> inspect the server-recorded result.
 *
 * Agent registration is an internal prerequisite and is never a user-facing
 * step. It never fabricates a project, session, authorization, event, artifact
 * or evidence record, and it never offers a pre-authorization execution attempt.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  ApiError,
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
  OPERATION_EXPLANATIONS,
  OPERATION_LABELS,
  authorizationOperations,
  authorizeBlockReason,
  bindingBlockReason,
  buildGitStatusOperation,
  buildReadOperations,
  canCreateMission,
  canExecute,
  createMissionBlockReason,
  deriveMissionProgress,
  executeBlockReason,
  hasAuthorization,
  isReviewBoundary,
  operationAvailability,
  operationBlockReason,
  parseTargets,
  readTerminal,
  unavailableOperationReason,
  type MissionEvidenceState,
  type MissionProgress,
  type MissionResultsPhase,
} from "../lib/missionFlow";
import { normalizeProjectName, shortProjectId } from "../lib/projectPresentation";

interface MissionPanelProps {
  uid: string;
  project: ProjectRef | null;
  workspace: WorkspaceRef | null;
  api?: MissionApi;
  /** Live project rows, used to restore a resumed mission's project binding. */
  projects?: ProjectRef[];
  onSelectProject?: (projectId: string) => void;
}

interface StepRecord {
  label: string;
  detail: string;
  ok: boolean;
  at: string;
}

const INTERNAL_AGENT_ROLE: AgentRole = "SENTINEL";

function stamp(): string {
  return new Date().toISOString().replace("T", " ").slice(0, 19);
}

function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    return `${error.status ?? "—"} ${error.kind}: ${error.message}`;
  }
  return error instanceof Error ? error.message : String(error);
}

function classifyEvidenceFailure(error: unknown): MissionEvidenceState {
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

function jsonValue(value: unknown, fallback: string): string {
  if (value === undefined || value === null) return fallback;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return fallback;
  }
}

function json(record: object, key: string, fallback: string): string {
  return jsonValue((record as Record<string, unknown>)[key], fallback);
}

function flag(value: boolean | undefined, yes: string, no: string): string {
  return value === true ? yes : value === false ? no : "unknown";
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

/** Read a persisted repository observation from a run or evidence payload. */
function repositoryFrom(value: unknown): RepositoryObservation | null {
  const record = asRecord(value);
  if (
    !record ||
    record.schema !== "arkadia.lab.repository/1" ||
    !asRecord(record.repository) ||
    !asRecord(record.changes) ||
    !asRecord(record.diff)
  ) {
    return null;
  }
  return record as unknown as RepositoryObservation;
}

function repositoryFromRun(run: LabRunResult | null): RepositoryObservation | null {
  for (const observation of run?.observations ?? []) {
    const found = repositoryFrom(asRecord(observation)?.observation);
    if (found) return found;
  }
  return null;
}

function observationsFromEvidence(evidence: LabEvidenceRecord[]): unknown[] {
  for (const record of evidence) {
    const detail = asRecord((record as unknown as Record<string, unknown>).detail);
    const observations = detail?.observations;
    if (Array.isArray(observations) && observations.length > 0) return observations;
  }
  return [];
}

function repositoryFromEvidence(evidence: LabEvidenceRecord[]): RepositoryObservation | null {
  for (const observation of observationsFromEvidence(evidence)) {
    const found = repositoryFrom(asRecord(observation)?.observation);
    if (found) return found;
  }
  return null;
}

function observationText(observation: { kind: string; content?: string }): string {
  if (observation.kind === "git_status") {
    const repo = repositoryFrom(asRecord(observation)?.observation);
    if (repo) {
      const changes = repo.changes.count ?? repo.changes.files?.length ?? 0;
      const tree = repo.repository.clean === true ? "working tree clean" : "changes present";
      return `Branch ${repo.repository.branch ?? "UNKNOWN"} · ${changes} change(s) · ${tree}`;
    }
  }
  return observation.content ?? "— empty —";
}

function StateChip({ state }: { state: string }) {
  return (
    <span className="state-chip" data-testid="state-chip">
      {state}
    </span>
  );
}

function ProgressStepper({ progress }: { progress: MissionProgress }) {
  return (
    <ol className="stepper" data-testid="mission-progress" aria-label="Mission progression">
      {progress.steps.map((step) => (
        <li
          key={step.id}
          className={`step ${step.status}`}
          aria-current={progress.currentStep === step.id ? "step" : undefined}
        >
          <span className="step-index" aria-hidden="true">
            {step.status === "complete" ? "✓" : step.id}
          </span>
          <span className="step-body">
            <span className="step-title">{step.title}</span>
            <span className="step-detail">{step.detail}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}

function Stage({
  id,
  eyebrow,
  title,
  status,
  open,
  testId,
  children,
}: {
  id: string;
  eyebrow: string;
  title: string;
  status: string;
  open: boolean;
  testId: string;
  children: ReactNode;
}) {
  return (
    <details className="mission-stage" data-testid={testId} open={open}>
      <summary className="stage-summary">
        <span className="stage-heading">
          <span className="eyebrow">{eyebrow}</span>
          <span className="stage-title" id={id}>
            {title}
          </span>
        </span>
        <span className="stage-status">{status}</span>
      </summary>
      <div className="stage-content">{children}</div>
    </details>
  );
}

interface ResultsSectionProps {
  phase: MissionResultsPhase;
  session: LabSession | null;
  view: LabSessionView | null;
  run: LabRunResult | null;
  events: LabEvent[];
  evidence: LabEvidenceRecord[];
  artifacts: LabArtifactRecord[];
  evidenceState: MissionEvidenceState;
  evidenceError: string | null;
  repository: RepositoryObservation | null;
  repositoryError: string | null;
  onReviewEvidence: (evidenceId: string, decision: "APPROVED" | "REJECTED") => void;
  reviewConfirmation: { evidenceId: string; decision: "APPROVED" | "REJECTED" } | null;
  onConfirmReview: () => void;
  onCancelReview: () => void;
  reviewingEvidenceId: string | null;
  reviewError: string | null;
}

function ResultsSection({
  phase,
  session,
  view,
  run,
  events,
  evidence,
  artifacts,
  evidenceState,
  evidenceError,
  repository,
  repositoryError,
  onReviewEvidence,
  reviewConfirmation,
  onConfirmReview,
  onCancelReview,
  reviewingEvidenceId,
  reviewError,
}: ResultsSectionProps) {
  const terminal = readTerminal(session?.state);
  const targetPaths = useMemo(
    () =>
      Array.from(
        new Set(
          (run?.observations ?? [])
            .map((observation) => observation.target)
            .filter((target): target is string => typeof target === "string" && target.trim().length > 0),
        ),
      ),
    [run],
  );
  const inspected = useMemo(
    () =>
      Array.from(
        new Set([
          ...targetPaths,
          ...((repository?.changes.files ?? [])
            .map((change) => change.path)
            .filter((path) => path.trim().length > 0)),
        ]),
      ),
    [repository, targetPaths],
  );
  const failedObservations = (run?.observations ?? []).filter(
    (observation) => observation.ok === false || Boolean(observation.error),
  );
  const phaseSlug = phase.phase.toLowerCase().replace(/_/g, "-");

  return (
    <section
      className={`results phase-${phaseSlug}`}
      data-testid="mission-results"
      data-phase={phase.phase}
      aria-live="polite"
      aria-labelledby="mission-results-title"
    >
      <div className="results-head">
        <div>
          <p className="eyebrow">Step 6 · Mission results and evidence</p>
          <h3 id="mission-results-title">{phase.label}</h3>
        </div>
        <span className={`phase-badge phase-${phaseSlug}`}>{phase.label}</span>
      </div>
      <p className="results-detail" data-testid="mission-results-detail">
        {phase.detail}
      </p>

      <p className="phase-note" data-testid={`results-${phaseSlug}`}>
        {phase.phase === "NOT_STARTED"
          ? "Nothing has executed. This surface does not pre-populate results."
          : phase.phase === "AWAITING_AUTHORIZATION"
            ? "Execution is refused by the server until a human authorization is recorded."
            : phase.phase === "RUNNING"
              ? "The server is executing the bounded run. No result is claimed yet."
              : phase.phase === "BLOCKED"
                ? "The server recorded a blocked outcome. Nothing is presented as successful."
                : phase.phase === "AWAITING_REVIEW"
                  ? "A proposal awaits human review. It is not an acceptance and not a completion."
                  : "The server recorded human acceptance. Merge and deployment remain separate human decisions."}
      </p>

      {session ? (
        <div
          className={`terminal ${terminal.accepted ? "accepted" : isReviewBoundary(session.state) ? "review" : ""}`}
          data-testid="mission-terminal"
        >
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
        <div className="card run-card" data-testid="mission-run">
          <div className="row between">
            <p className="eyebrow">Server-recorded run state</p>
            <StateChip state={run.state} />
          </div>
          <dl>
            <div>
              <dt>Run</dt>
              <dd data-testid="mission-run-id">{run.run_id}</dd>
            </div>
            <div>
              <dt>State</dt>
              <dd>{run.state}</dd>
            </div>
            <div>
              <dt>Result</dt>
              <dd>{run.result_state}</dd>
            </div>
            {run.failure_kind ? (
              <div>
                <dt>Failure</dt>
                <dd data-testid="mission-run-failure">{run.failure_kind}</dd>
              </div>
            ) : null}
            <div>
              <dt>Evidence refs</dt>
              <dd data-testid="mission-run-evidence">{(run.evidence_refs ?? []).join(", ") || "—"}</dd>
            </div>
          </dl>
          {run.state === "VERIFYING" ? (
            <p className="muted" data-testid="mission-run-state-explanation">
              VERIFYING marks the run's verification stage; RUN_FINISHED records that execution
              ended. {session?.state ?? "UNKNOWN"} is the separate session lifecycle state.
              IMPLEMENTED is the result classification, not human acceptance or verification.
            </p>
          ) : null}
          <details className="technical">
            <summary>Raw run record</summary>
            <pre>{jsonValue(run, "No run record was supplied.")}</pre>
          </details>
        </div>
      ) : (
        <p className="muted" data-testid="mission-run-empty">
          No server-recorded run exists for this mission.
        </p>
      )}

      <div className="results-grid">
        <div className="result-block" data-testid="results-operations">
          <p className="eyebrow">Operations performed</p>
          {(run?.observations ?? []).length === 0 ? (
            <p className="muted">No operations were recorded by the server.</p>
          ) : (
            <ul className="observations">
              {(run?.observations ?? []).map((observation, index) => (
                <li key={`${observation.kind}-${index}`}>
                  <div className="row between">
                    <span className="mono">
                      {observation.kind} · {observation.target ?? "—"}
                    </span>
                    <StateChip state={observation.ok ? "OK" : "FAILED"} />
                  </div>
                  {observation.error ? (
                    <p className="error">{observation.error}</p>
                  ) : (
                    <p className="muted">{observationText(observation)}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="result-block" data-testid="results-inspected">
          <p className="eyebrow">Files and resources inspected</p>
          {inspected.length === 0 ? (
            <p className="muted">No target paths were recorded by the server.</p>
          ) : (
            <>
              {targetPaths.length === 0 ? (
                <p className="muted">
                  GIT_STATUS observed these changed paths; no READ/LIST target paths were requested.
                </p>
              ) : null}
              <ul className="plain-list">
                {inspected.map((target) => (
                  <li key={target}>
                    <code>{target}</code>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>

        <div className="result-block" data-testid="mission-repository">
          <p className="eyebrow">GIT_STATUS — canonical workspace repository</p>
          {repositoryError ? (
            <p className="blocked" data-testid="repository-blocked">
              {repositoryError}
            </p>
          ) : null}
          {repository ? (
            <>
              <dl>
                <div>
                  <dt>Branch</dt>
                  <dd>{repository.repository.branch ?? "UNKNOWN"}</dd>
                </div>
                <div>
                  <dt>Head</dt>
                  <dd>{repository.repository.short_head ?? "UNKNOWN"}</dd>
                </div>
                <div>
                  <dt>Working tree</dt>
                  <dd>
                    {repository.repository.clean === null
                      ? "UNKNOWN (not observed)"
                      : repository.repository.clean
                        ? "clean"
                        : "changes present"}
                  </dd>
                </div>
                <div>
                  <dt>Changes</dt>
                  <dd>
                    {repository.changes.status === "unavailable"
                      ? `unavailable: ${repository.changes.reason ?? "reason unavailable"}`
                      : `${repository.changes.count ?? "UNKNOWN"} file(s)`}
                  </dd>
                </div>
              </dl>
              <details className="technical">
                <summary>Raw repository observation</summary>
                <pre>{jsonValue(repository, "No repository observation was supplied.")}</pre>
              </details>
            </>
          ) : !repositoryError ? (
            <p className="muted">No GIT_STATUS observation has been recorded for this mission yet.</p>
          ) : null}
          <p className="muted">
            Read-only observation through the Lab boundary. The request carries this session id so
            the backend enforces the session-scoped `git_status` grant.
          </p>
        </div>

        <div className="result-block" data-testid="results-failures">
          <p className="eyebrow">Failures and limitations</p>
          {run?.failure_kind ? (
            <p className="error">Server-recorded failure: {run.failure_kind}.</p>
          ) : null}
          {failedObservations.map((observation, index) => (
            <p className="error" key={`${observation.kind}-${index}`}>
              {observation.kind} · {observation.target ?? "—"}:{" "}
              {observation.error ?? "the server marked this observation as failed"}.
            </p>
          ))}
          {evidenceState === "UNAVAILABLE" || evidenceState === "FAILED" ? (
            <p className="error">Evidence read: {evidenceError ?? evidenceState.toLowerCase()}.</p>
          ) : null}
          {repositoryError ? <p className="error">GIT_STATUS: {repositoryError}</p> : null}
          {!run?.failure_kind && failedObservations.length === 0 && evidenceState !== "UNAVAILABLE" && evidenceState !== "FAILED" && !repositoryError ? (
            <p className="muted">No failures were recorded by the server.</p>
          ) : null}
          <p className="muted">
            Merge, push, commit and deployment are outside this application's authority. This slice
            does not use model-backed dispatch.
          </p>
        </div>
      </div>

      <div className="card" data-testid="mission-evidence">
        <div className="row between">
          <p className="eyebrow">Recorded evidence &amp; artifacts</p>
          <StateChip state={evidenceState} />
        </div>
        <p className="muted" data-testid="mission-evidence-state">
          {evidenceState === "IDLE"
            ? "No evidence read has been requested yet."
            : evidenceState === "LOADING"
              ? "Loading server-recorded evidence…"
              : evidenceState === "EMPTY"
                ? "The server returned no evidence or artifacts yet."
                : evidenceState === "UNAVAILABLE"
                  ? `Evidence unavailable. No local substitute is shown. ${evidenceError ?? ""}`.trim()
                  : evidenceState === "FAILED"
                    ? `Evidence read failed: ${evidenceError ?? "failure detail unavailable"}.`
                    : "Server-recorded evidence is available below."}
        </p>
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
                  run {text(record, "run_ref", "not supplied")} ·{" "}
                  {text(record, "timestamp_utc", "timestamp unavailable")}
                </p>
                <div className="row between" data-testid={`evidence-review-${record.evidence_id}`}>
                  <span className="muted">
                    Human review: {record.review?.decision ?? "PENDING"}
                    {record.review?.reviewed_at ? ` · ${record.review.reviewed_at}` : ""}
                  </span>
                  {record.review?.reviewer_ref ? (
                    <span className="muted">by {record.review.reviewer_ref}</span>
                  ) : null}
                </div>
                {!record.review && session?.state === "READY_FOR_REVIEW" ? (
                  <div className="review-actions">
                    <button type="button" disabled={Boolean(reviewingEvidenceId)} onClick={() => onReviewEvidence(record.evidence_id, "APPROVED")}>
                      Approve evidence
                    </button>
                    <button type="button" disabled={Boolean(reviewingEvidenceId)} onClick={() => onReviewEvidence(record.evidence_id, "REJECTED")}>
                      Reject evidence
                    </button>
                  </div>
                ) : null}
                {reviewConfirmation?.evidenceId === record.evidence_id ? (
                  <div className="review-confirmation" role="group" aria-label="Confirm evidence review">
                    <p>Confirm {reviewConfirmation.decision.toLowerCase()} for {record.evidence_id}? This records a review decision only; it does not accept the mission or authorize repository changes.</p>
                    <button type="button" disabled={reviewingEvidenceId === record.evidence_id} onClick={onConfirmReview}>
                      {reviewingEvidenceId === record.evidence_id ? "Recording…" : `Confirm ${reviewConfirmation.decision.toLowerCase()}`}
                    </button>
                    <button type="button" disabled={reviewingEvidenceId === record.evidence_id} onClick={onCancelReview}>Cancel</button>
                  </div>
                ) : null}
                {reviewError ? <p className="error" role="alert">{reviewError}</p> : null}
                <details className="technical">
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
                <details className="technical">
                  <summary>Artifact content</summary>
                  <pre>{json(artifact, "content", "Content not supplied by the server.")}</pre>
                </details>
              </li>
            ))}
          </ul>
        ) : null}
      </div>

      <details className="technical" data-testid="mission-events">
        <summary>Substrate events · {events.length}</summary>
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
      </details>
    </section>
  );
}

export function MissionPanel({
  uid,
  project,
  workspace,
  api = realMissionApi,
  projects = [],
  onSelectProject,
}: MissionPanelProps) {
  const [objective, setObjective] = useState("");
  const [targetsRaw, setTargetsRaw] = useState("");
  const [enabled, setEnabled] = useState<ReadOnlyOperation[]>(["git_status"]);

  const [agentId, setAgentId] = useState<string | null>(null);
  const [session, setSession] = useState<LabSession | null>(null);
  const [run, setRun] = useState<LabRunResult | null>(null);
  const [view, setView] = useState<LabSessionView | null>(null);
  const [events, setEvents] = useState<LabEvent[]>([]);
  const [evidence, setEvidence] = useState<LabEvidenceRecord[]>([]);
  const [artifacts, setArtifacts] = useState<LabArtifactRecord[]>([]);
  const [evidenceState, setEvidenceState] = useState<MissionEvidenceState>("IDLE");
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [reviewConfirmation, setReviewConfirmation] = useState<{ evidenceId: string; decision: "APPROVED" | "REJECTED" } | null>(null);
  const [reviewingEvidenceId, setReviewingEvidenceId] = useState<string | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);

  const [repository, setRepository] = useState<RepositoryObservation | null>(null);
  const [repositoryError, setRepositoryError] = useState<string | null>(null);

  const [providers, setProviders] = useState<LabProviderStatus[]>([]);
  const [providerError, setProviderError] = useState<string | null>(null);

  const [runtimeHealth, setRuntimeHealth] = useState<IsolatedRuntimeHealth | null>(null);
  const [runtimeHealthState, setRuntimeHealthState] = useState<
    "IDLE" | "LOADING" | "LIVE" | "UNAVAILABLE" | "FAILED"
  >("IDLE");
  const [runtimeHealthError, setRuntimeHealthError] = useState<string | null>(null);

  const [gitStatusProbeState, setGitStatusProbeState] = useState<
    "IDLE" | "LOADING" | "AVAILABLE" | "UNAVAILABLE" | "FAILED"
  >("IDLE");
  const [gitStatusProbeError, setGitStatusProbeError] = useState<string | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [steps, setSteps] = useState<StepRecord[]>([]);

  const [resumable, setResumable] = useState<MissionSessionHint | null>(null);
  const [resumeScopeKnown, setResumeScopeKnown] = useState<boolean | null>(null);

  const activeSessionId = useRef<string | null>(null);

  const targets = useMemo(() => parseTargets(targetsRaw), [targetsRaw]);
  const bindingError = bindingBlockReason(project, workspace);
  const authorized = hasAuthorization(session);
  const needsWorker = enabled.some((operation) => operation !== "git_status");

  const runtimeKnown = runtimeHealthState !== "IDLE" && runtimeHealthState !== "LOADING";
  const runtimeReady = runtimeKnown
    ? runtimeHealthState === "LIVE" &&
      runtimeHealth?.capabilities?.isolated_execution?.state === "AVAILABLE"
    : undefined;
  const gitStatusKnown = gitStatusProbeState !== "IDLE" && gitStatusProbeState !== "LOADING";
  const gitStatusReady = gitStatusKnown ? gitStatusProbeState === "AVAILABLE" : undefined;
  const availability = useMemo(
    () => operationAvailability({ runtimeReady, gitStatusReady, bindingReady: !bindingError }),
    [runtimeReady, gitStatusReady, bindingError],
  );
  const operationError =
    operationBlockReason(enabled, targets) ?? unavailableOperationReason(enabled, availability);

  const progress = deriveMissionProgress({
    project,
    workspace,
    objective,
    targets,
    enabled,
    session,
    run,
    evidenceState,
    busy,
    runtimeReady,
    operationAvailability: availability,
    hasObservation: Boolean(repository),
    view,
  });

  const canCreate = canCreateMission({
    agentId,
    autoRegisterAgent: true,
    objective,
    targets,
    enabled,
    project,
    workspace,
    session,
    busy,
    operationAvailability: availability,
  });
  const canRecordAuthorization = authorizeBlockReason(session, busy) === null && operationError === null;
  const canRun = canExecute({
    session,
    run,
    busy,
    enabled,
    targets,
    runtimeReady,
    operationAvailability: availability,
  });

  const createHint = createMissionBlockReason({
    objective,
    targets,
    enabled,
    project,
    workspace,
    session,
    busy,
    operationAvailability: availability,
  });
  const authorizeHint = operationError ?? authorizeBlockReason(session, busy);
  const executeHint = executeBlockReason({
    session,
    run,
    busy,
    enabled,
    targets,
    runtimeReady,
    operationAvailability: availability,
  });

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
    const projectRef = next.session.project_ref;
    if (
      projectRef &&
      project?.id !== projectRef &&
      projects.some((candidate) => candidate.id === projectRef)
    ) {
      onSelectProject?.(projectRef);
    }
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
    const latestRun = runs.length > 0 ? (runs[runs.length - 1] as unknown as LabRunResult) : null;
    if (latestRun) {
      const persistedObservations = observationsFromEvidence(nextEvidence);
      setRun(
        persistedObservations.length > 0 && (latestRun.observations ?? []).length === 0
          ? ({ ...latestRun, observations: persistedObservations } as LabRunResult)
          : latestRun,
      );
    }
    const restoredRepository =
      repositoryFromRun(latestRun) ?? repositoryFromEvidence(nextEvidence);
    if (restoredRepository) {
      setRepository(restoredRepository);
      setRepositoryError(null);
    } else if (runs.length > 0 || nextEvidence.length > 0) {
      setRepository(null);
      setRepositoryError(null);
    }
  }, [onSelectProject, project?.id, projects]);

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
    if (!project?.id || !workspace?.id) {
      setGitStatusProbeState("IDLE");
      setGitStatusProbeError(null);
      return;
    }
    let cancelled = false;
    setGitStatusProbeState("LOADING");
    setGitStatusProbeError(null);
    api
      .observeRepository()
      .then((observation) => {
        if (cancelled) return;
        if (observation?.schema === "arkadia.lab.repository/1") {
          setGitStatusProbeState("AVAILABLE");
        } else {
          setGitStatusProbeState("UNAVAILABLE");
          setGitStatusProbeError("The repository route returned an unsupported response.");
        }
      })
      .catch((caught) => {
        if (cancelled) return;
        setGitStatusProbeState("FAILED");
        setGitStatusProbeError(describeError(caught));
      });
    return () => {
      cancelled = true;
    };
  }, [api, project?.id, workspace?.id]);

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
    setReviewConfirmation(null);
    setReviewingEvidenceId(null);
    setReviewError(null);
    setRepository(null);
    setRepositoryError(null);
    setError(null);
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

  const onCreateMission = useCallback(async () => {
    const reason = createMissionBlockReason({
      objective,
      targets,
      enabled,
      project,
      workspace,
      session,
      busy,
      operationAvailability: availability,
    });
    if (reason) {
      setError(reason);
      note("Mission creation blocked", reason, false);
      return;
    }
    if (!project || !workspace) return;
    setBusy(true);
    setError(null);
    try {
      let missionAgentId = agentId;
      if (!missionAgentId) {
        const agent = await api.registerAgent(
          INTERNAL_AGENT_ROLE,
          "Arkadia One read-only mission agent",
        );
        missionAgentId = agent.agent_id;
        setAgentId(missionAgentId);
        note(
          "Read-only mission agent prepared internally",
          `${agent.agent_id} · role ${agent.role} · capabilities ${(agent.capabilities ?? []).join(",")}`,
        );
      }
      const created = await api.createSession(
        workspace.id,
        missionAgentId,
        objective.trim(),
        project.id,
      );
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
  }, [
    agentId,
    api,
    availability,
    busy,
    enabled,
    note,
    objective,
    project,
    refresh,
    session,
    targets,
    uid,
    workspace,
  ]);

  const onAuthorize = useCallback(async () => {
    if (!session) return;
    const reason = operationError ?? authorizeBlockReason(session, busy);
    if (reason) {
      setError(reason);
      return;
    }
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
  }, [api, busy, enabled, note, operationError, refresh, session]);

  const onExecute = useCallback(async () => {
    if (!session) return;
    const reason = executeBlockReason({
      session,
      run,
      busy,
      enabled,
      targets,
      runtimeReady,
      operationAvailability: availability,
    });
    if (reason) {
      setError(reason);
      note("Execution blocked", reason, false);
      return;
    }
    setBusy(true);
    setError(null);
    setRepositoryError(null);
    const readOperations = buildReadOperations(targets, enabled);
    const wantsGitStatus = enabled.includes("git_status");
    const recordRun = (result: LabRunResult, label: string) => {
      setRun(result);
      const observation = repositoryFromRun(result);
      if (observation) {
        setRepository(observation);
        setRepositoryError(null);
      }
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
        note(`${label} blocked`, `${result.run_id} · ${result.failure_kind ?? "blocked"}`, false);
      } else {
        note(
          label,
          `${result.run_id} · state ${result.state} · result ${result.result_state}`,
        );
      }
    };
    try {
      if (readOperations.length > 0) {
        try {
          const result = await api.executeReadOnly(
            session.session_id,
            objective.trim(),
            readOperations,
            ["the bounded read-only operation is recorded"],
          );
          recordRun(result, "Bounded run recorded");
        } catch (caught) {
          const detail = describeError(caught);
          setError(detail);
          note("Bounded run failed", detail, false);
        }
        await refresh(session.session_id);
      }
      if (wantsGitStatus && readOperations.length === 0) {
        try {
          const result = await api.executeReadOnly(
            session.session_id,
            objective.trim(),
            [buildGitStatusOperation()],
            ["the GIT_STATUS observation is recorded"],
          );
          recordRun(result, "GIT_STATUS run recorded");
        } catch (caught) {
          const detail = describeError(caught);
          setError(detail);
          note("GIT_STATUS execution failed", detail, false);
        }
        await refresh(session.session_id);
      } else if (wantsGitStatus) {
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
    } finally {
      setBusy(false);
    }
  }, [
    api,
    availability,
    busy,
    enabled,
    note,
    objective,
    refresh,
    run,
    runtimeReady,
    session,
    targets,
  ]);

  const onRefresh = useCallback(() => {
    if (!session) return;
    void refresh(session.session_id);
  }, [refresh, session]);

  const onReviewEvidence = useCallback((evidenceId: string, decision: "APPROVED" | "REJECTED") => {
    setReviewError(null);
    setReviewConfirmation({ evidenceId, decision });
  }, []);

  const onConfirmReview = useCallback(async () => {
    if (!session || !reviewConfirmation) return;
    setReviewingEvidenceId(reviewConfirmation.evidenceId);
    setReviewError(null);
    try {
      await api.reviewEvidence(session.session_id, reviewConfirmation.evidenceId, reviewConfirmation.decision);
      setReviewConfirmation(null);
      await refresh(session.session_id);
    } catch (caught) {
      setReviewError(describeError(caught));
    } finally {
      setReviewingEvidenceId(null);
    }
  }, [api, refresh, reviewConfirmation, session]);

  const onCancelReview = useCallback(() => {
    if (reviewingEvidenceId) return;
    setReviewConfirmation(null);
    setReviewError(null);
  }, [reviewingEvidenceId]);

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

  const dispatchable = providers.filter((provider) => provider.dispatchable);
  const runtimeDetail = runtimeHealth?.capabilities?.isolated_execution?.detail;
  const runtimeSummary = (() => {
    const runtimeReason = runtimeDetail?.reason;
    const runtimeText =
      runtimeReady === true
        ? "READ and LIST can execute on the isolated runtime."
        : runtimeHealthState === "FAILED"
          ? `READ and LIST availability could not be read.${runtimeHealthError ? ` ${runtimeHealthError}` : ""}`
          : runtimeHealthState === "IDLE" || runtimeHealthState === "LOADING"
            ? "READ and LIST availability is being checked."
            : `READ and LIST execution is gated on the isolated runtime.${runtimeReason ? ` ${runtimeReason}` : ""}`;
    const gitStatusText =
      gitStatusReady === true
        ? "GIT_STATUS is available on the canonical repository route."
        : gitStatusProbeState === "FAILED" || gitStatusProbeState === "UNAVAILABLE"
          ? `GIT_STATUS is unavailable.${gitStatusProbeError ? ` ${gitStatusProbeError}` : ""}`
          : "GIT_STATUS availability is being checked.";

    if (runtimeHealthState === "IDLE" && gitStatusProbeState === "IDLE") {
      return {
        label: "Unknown",
        detail: "Select a project to read runtime and GIT_STATUS availability.",
        tone: "muted" as const,
      };
    }
    if (
      runtimeHealthState === "LOADING" ||
      gitStatusProbeState === "LOADING" ||
      gitStatusProbeState === "IDLE"
    ) {
      return {
        label: "Checking",
        detail: "Reading runtime and GIT_STATUS availability from the backend…",
        tone: "muted" as const,
      };
    }
    if (runtimeReady && gitStatusReady) {
      return {
        label: "Available",
        detail: `READ/LIST — ${runtimeText} GIT_STATUS — ${gitStatusText}`,
        tone: "ok" as const,
      };
    }
    if (gitStatusReady) {
      return {
        label: "GIT_STATUS only",
        detail: `READ/LIST — ${runtimeText} GIT_STATUS — ${gitStatusText}`,
        tone: "warn" as const,
      };
    }
    if (runtimeReady) {
      return {
        label: "READ/LIST only",
        detail: `READ/LIST — ${runtimeText} GIT_STATUS — ${gitStatusText}`,
        tone: "warn" as const,
      };
    }
    return {
      label: "Unavailable",
      detail: `READ/LIST — ${runtimeText} GIT_STATUS — ${gitStatusText}`,
      tone: "warn" as const,
    };
  })();

  return (
    <section className="panel mission-panel" data-testid="arkadia-one-mission">
      <header className="panel-head">
        <div>
          <p className="eyebrow">Mission control</p>
          <h2>Authenticated project-to-evidence workflow</h2>
        </div>
        <button type="button" className="ghost" onClick={reset} disabled={busy} data-testid="mission-reset">
          Reset mission
        </button>
      </header>

      <div
        className={progress.blocker ? "next has-blocker" : "next"}
        data-testid="mission-next-decision"
        aria-live="polite"
      >
        <span className="eyebrow">Next action · step {progress.currentStep}</span>
        <p>{progress.nextAction}</p>
        {progress.blocker ? (
          <p className="muted" data-testid="mission-next-blocker">
            Blocker: {progress.blocker}
          </p>
        ) : null}
      </div>

      <ProgressStepper progress={progress} />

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
          <div className="binding-summary">
            <div className="binding-item">
              <span className="eyebrow">Selected project</span>
              <span>
                {normalizeProjectName(project?.name)} · <code>#{shortProjectId(project?.id ?? "")}</code>
              </span>
            </div>
            <div className="binding-item">
              <span className="eyebrow">Canonical workspace</span>
              <span>
                {workspace?.displayName} <code>{workspace?.id}</code>
              </span>
            </div>
            <div className="binding-item">
              <span className="eyebrow">Authority</span>
              <span>Selecting a project grants nothing; authorization is a separate human act.</span>
            </div>
          </div>
        )}
      </div>

      {session ? (
        <div className="session" data-testid="mission-session">
          <StateChip state={session.state} />
          <span className="muted">{SESSION_STATE_MEANING[session.state] ?? session.state}</span>
          <details className="technical">
            <summary>Mission identifiers</summary>
            <div className="session-ids">
              <code>{session.session_id}</code>
              {session.project_ref ? <span className="muted">project {session.project_ref}</span> : null}
              <span className="muted">workspace {session.workspace_ref}</span>
              {session.authorization_ref ? (
                <span className="muted">auth {session.authorization_ref}</span>
              ) : null}
            </div>
          </details>
        </div>
      ) : null}

      <div className="runtime-summary" data-testid="mission-runtime-summary">
        <div className="row between">
          <span className="eyebrow">Runtime availability</span>
          <StateChip state={runtimeSummary.label} />
        </div>
        <p className={runtimeSummary.tone === "warn" ? "blocked" : "muted"}>
          {runtimeSummary.detail}
        </p>
      </div>

      <Stage
        id="mission-config-title"
        eyebrow="Steps 2–3"
        title="Define the bounded mission"
        status={
          session ? "Created" : progress.steps[1].status === "current" ? "Needs attention" : "Pending"
        }
        open={!session}
        testId="mission-configuration"
      >

        <label>
          <span className="eyebrow">Mission objective</span>
          <input
            value={objective}
            onChange={(event) => setObjective(event.target.value)}
            disabled={Boolean(session) || Boolean(run) || busy}
            placeholder="e.g. Read the project README and list the src/ directory"
            aria-describedby="mission-objective-help"
            data-testid="mission-objective"
          />
          <span className="help" id="mission-objective-help">
            Describe the question this inspection should answer. The objective is not a list of
            paths.
          </span>
        </label>

        <label>
          <span className="eyebrow">Read targets (comma or newline separated)</span>
          <input
            value={targetsRaw}
            onChange={(event) => setTargetsRaw(event.target.value)}
            disabled={Boolean(session) || Boolean(run) || busy}
            placeholder="README.md, src/"
            aria-describedby="mission-targets-help"
            data-testid="mission-targets"
          />
          <span className="help" id="mission-targets-help">
            Targets are the files or directories READ and LIST inspect. GIT_STATUS needs no target.
          </span>
        </label>

        <fieldset className="operations" data-testid="mission-operations">
          <legend className="eyebrow">Permitted read-only operations</legend>
          {READ_ONLY_OPERATIONS.map((operation) => {
            const state = availability[operation];
            const unavailable = !state.available;
            return (
              <label key={operation} className={unavailable ? "check unavailable" : "check"}>
                <input
                  type="checkbox"
                  checked={enabled.includes(operation)}
                  onChange={() => toggleOperation(operation)}
                  disabled={Boolean(session) || Boolean(run) || busy || unavailable}
                  aria-describedby={`operation-${operation}-help`}
                  data-testid={`operation-${operation}`}
                />
                <span className="check-body">
                  <span className="check-label">
                    {OPERATION_LABELS[operation]}
                    {unavailable ? <span className="state-chip">UNAVAILABLE</span> : null}
                  </span>
                  <span className="help" id={`operation-${operation}-help`}>
                    {OPERATION_EXPLANATIONS[operation]}
                    {state.reason ? ` ${state.reason}` : ""}
                    {operation === "git_status" && gitStatusProbeError
                      ? ` ${gitStatusProbeError}`
                      : ""}
                  </span>
                </span>
              </label>
            );
          })}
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

        <div className="action-row">
          <button
            type="button"
            onClick={onCreateMission}
            disabled={!canCreate}
            aria-describedby="mission-create-hint"
            data-testid="mission-create"
          >
            Create project-bound mission
          </button>
          <span className="help" id="mission-create-hint" data-testid="mission-create-hint">
            {canCreate ? "Ready to create the mission." : createHint ?? "Mission creation is not available yet."}
          </span>
        </div>
        <p className="muted">
          Agent registration is an internal prerequisite. Arkadia One registers a read-only
          SENTINEL agent automatically; it is not a user-facing step.
        </p>
      </Stage>

      <Stage
        id="mission-auth-title"
        eyebrow="Step 4"
        title="Human authorization"
        status={authorized ? "Recorded" : session ? "Awaiting a human act" : "Pending"}
        open={Boolean(session) && !authorized}
        testId="mission-authorization-stage"
      >
        <p className="muted">
          Authorization is a separate human act. It is not implied by selecting a project or by
          creating a mission.
        </p>
        <dl className="auth-terms">
          <div>
            <dt>Operations</dt>
            <dd>
              {authorizationOperations(enabled)
                .map((operation) => OPERATION_LABELS[operation])
                .join(", ") || "None selected"}
            </dd>
          </div>
          <div>
            <dt>Duration</dt>
            <dd>60 minutes, with server-enforced expiry</dd>
          </div>
          <div>
            <dt>Excluded</dt>
            <dd>merge, push, commit and deployment</dd>
          </div>
        </dl>
        {authorized ? (
          <p className="notice-ok" data-testid="mission-authorization-recorded">
            Authorization {session?.authorization_ref} is recorded. Execution remains read-only.
          </p>
        ) : null}
        <div className="action-row">
          <button
            type="button"
            onClick={onAuthorize}
            disabled={!canRecordAuthorization}
            aria-describedby="mission-authorize-hint"
            data-testid="mission-authorize"
          >
            Record human authorization
          </button>
          <span className="help" id="mission-authorize-hint" data-testid="mission-authorize-hint">
            {canRecordAuthorization
              ? "Records a 60-minute human authorization naming the selected operations."
              : authorizeHint ?? "Authorization is not available yet."}
          </span>
        </div>
      </Stage>

      <Stage
        id="mission-exec-title"
        eyebrow="Step 5"
        title="Execute permitted operations"
        status={run ? "Run recorded" : authorized ? "Ready" : "Pending"}
        open={authorized && !run}
        testId="mission-execution-stage"
      >
        <div className="action-row">
          <button
            type="button"
            onClick={onExecute}
            disabled={!canRun}
            aria-describedby="mission-execute-hint"
            data-testid="mission-execute"
          >
            Execute read-only mission
          </button>
          <span className="help" id="mission-execute-hint" data-testid="mission-execute-hint">
            {canRun
              ? "Executes only the selected READ, LIST and GIT_STATUS operations."
              : executeHint ?? "Execution is not available yet."}
          </span>
        </div>

        {session && needsWorker && runtimeKnown && !runtimeReady ? (
          <p className="blocked" data-testid="mission-runtime-gate">
            Execution is gated until the isolated runtime reports AVAILABLE. GIT_STATUS-only
            observation does not need it.
          </p>
        ) : null}

        <details className="technical" data-testid="mission-technical-diagnostics">
          <summary>Technical diagnostics</summary>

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
              <p className="error">
                Runtime health read failed: {runtimeHealthError ?? "detail unavailable"}.
              </p>
            ) : null}
            {runtimeHealth ? (
              <>
                <p className="muted">
                  state {runtimeHealth.capabilities?.isolated_execution?.state ?? "unknown"} ·
                  transport {runtimeDetail?.transport ?? "unknown"} · worker{" "}
                  {flag(runtimeDetail?.worker_reachable, "reachable", "not reachable")}
                </p>
                {runtimeDetail?.reason ? (
                  <p className="blocked" data-testid="runtime-health-reason">
                    {runtimeDetail.reason}
                  </p>
                ) : null}
                <dl>
                  <div>
                    <dt>worker</dt>
                    <dd>{flag(runtimeDetail?.worker_configured, "configured", "missing")}</dd>
                  </div>
                  <div>
                    <dt>transport</dt>
                    <dd>{runtimeDetail?.transport ?? "unknown"}</dd>
                  </div>
                  <div>
                    <dt>signature</dt>
                    <dd>{flag(runtimeDetail?.signature_configured, "configured", "missing")}</dd>
                  </div>
                  <div>
                    <dt>image digest</dt>
                    <dd>
                      {flag(runtimeDetail?.image_digest_configured, "pinned", "missing")}
                      {runtimeDetail?.image_digest_matches === false ? " · worker mismatch" : ""}
                    </dd>
                  </div>
                  <div>
                    <dt>worker key</dt>
                    <dd>
                      {runtimeDetail?.key_id_matches === false
                        ? "mismatch"
                        : runtimeDetail?.key_id_matches === true
                          ? "matched"
                          : "unknown"}
                    </dd>
                  </div>
                  <div>
                    <dt>image</dt>
                    <dd>{flag(runtimeDetail?.image_present, "present", "missing")}</dd>
                  </div>
                  <div>
                    <dt>runtime</dt>
                    <dd>{flag(runtimeDetail?.runtime_available, "available", "unavailable")}</dd>
                  </div>
                  <div>
                    <dt>smoke test</dt>
                    <dd>{flag(runtimeDetail?.smoke_test_passed, "passed", "not passed")}</dd>
                  </div>
                  {runtimeDetail?.transport === "worker" ? (
                    <>
                      <div>
                        <dt>work root</dt>
                        <dd>{flag(runtimeDetail?.work_root_writable, "writable", "not writable")}</dd>
                      </div>
                      <div>
                        <dt>state store</dt>
                        <dd>
                          {flag(runtimeDetail?.state_store_writable, "writable", "not writable")}
                        </dd>
                      </div>
                    </>
                  ) : null}
                </dl>
              </>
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
        </details>
      </Stage>

      <ResultsSection
        phase={progress.phase}
        session={session}
        view={view}
        run={run}
        events={events}
        evidence={evidence}
        artifacts={artifacts}
        evidenceState={evidenceState}
        evidenceError={evidenceError}
        repository={repository}
        repositoryError={repositoryError}
        onReviewEvidence={onReviewEvidence}
        reviewConfirmation={reviewConfirmation}
        onConfirmReview={onConfirmReview}
        onCancelReview={onCancelReview}
        reviewingEvidenceId={reviewingEvidenceId}
        reviewError={reviewError}
      />

      <div className="toolbar">
        <button
          type="button"
          className="ghost"
          onClick={onRefresh}
          disabled={!session || busy}
          data-testid="mission-refresh"
        >
          Refresh evidence
        </button>
      </div>

      {steps.length > 0 ? (
        <details className="technical" data-testid="mission-timeline">
          <summary>Operator timeline · {steps.length}</summary>
          <ol>
            {steps.map((step, index) => (
              <li key={`${step.at}-${index}`}>
                <span className="muted">{step.at}</span>{" "}
                <strong className={step.ok ? "" : "warn"}>{step.label}</strong>{" "}
                <span className="muted">{step.detail}</span>
              </li>
            ))}
          </ol>
        </details>
      ) : null}

      {resumeScopeKnown === false ? (
        <p className="blocked" data-testid="resume-scope-unknown">
          The server confirms this session and objective, but the original read targets are unknown.
          Execution stays disabled; reset and start a new mission to define targets.
        </p>
      ) : null}

      {error ? (
        <p className="error" data-testid="mission-error">
          {error}
        </p>
      ) : null}
    </section>
  );
}
