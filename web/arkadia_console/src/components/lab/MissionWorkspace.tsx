/**
 * The mission workspace: one complete, deterministic mission lifecycle.
 *
 * This is the wired vertical slice. It creates a real session, records a real
 * human authorization, executes a real bounded read-only investigation, and
 * renders the real evidence the substrate returned.
 *
 * Three boundaries this surface makes explicit rather than smooths over:
 *
 *  1. **The authority boundary is a step, not a dialog.** Authorization is a
 *     distinct button that calls a distinct endpoint. There is no "create and
 *     run" affordance, because that would collapse a human decision into a
 *     side effect.
 *  2. **The gate is demonstrated, not described.** Before authorizing, the
 *     operator can press Execute and watch the backend refuse with its own
 *     message. A boundary the user cannot observe is a claim.
 *  3. **A completed run is a proposal.** The terminal state is rendered as
 *     awaiting human review, never as success. Nothing here merges or deploys.
 *  4. **A reload is not a reset.** The substrate retains the session, so the
 *     surface offers to resume it rather than silently presenting a blank form
 *     that hides a live mission. Resume restores only what the server will
 *     still confirm — it re-reads the view and never reconstructs an
 *     authorization from a stored id, because no route can read one back.
 *  5. **A long request must not freeze the panel.** Mutating controls for the
 *     active step are disabled; prior steps, substrate events, and evidence
 *     stay visible. While an execute request is in flight the surface polls
 *     the existing session view so events appear as soon as the server will
 *     serve them. There is no SSE/WebSocket transport and no decorative LIVE
 *     indicator — only "request in flight" and substrate-reported state.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Panel } from "../ui";
import { ApiError } from "../../lib/apiClient";
import { useAuth } from "../../contexts/AuthContext";
import { useProjectContext } from "../../lib/projectContext";
import type { SurfaceId } from "../../lib/surfaces";
import { clearMissionDraft, readMissionDraft } from "../../lib/missionHandoff";
import {
  appendProjectTurn,
  composeLabOutcomeTurn,
  ensureProjectConversation,
} from "../../lib/projectConversation";
import {
  AGENT_ROLES,
  READ_ONLY_ROLES,
  SESSION_STATE_MEANING,
  authorizeSession,
  createSession,
  executeBounded,
  forgetMissionSession,
  getSessionView,
  recallMissionSession,
  registerAgent,
  rememberMissionSession,
  type AgentRole,
  type LabEvent,
  type LabRunResult,
  type LabSession,
  type LabSessionView,
  type MissionSessionHint,
  MISSION_WORKSPACE_REF,
} from "./missionContract";
import { LabWorkerDispatch } from "./LabWorkerDispatch";
import { LabBoundedTest } from "./LabBoundedTest";
import { LabRunTrace } from "./LabRunTrace";
import { clipForDisplay } from "./renderClip";
import type { LabArtifactRecord, LabEvidenceRecord } from "./labRunTrace";

/** Which mutating act is currently awaiting a server response.
 *  Only that act's controls are blocked; the rest of the panel stays readable.
 *  This is a client request state — not a substrate session state. */
type ActiveAction =
  | null
  | "deploy"
  | "create"
  | "attempt"
  | "authorize"
  | "execute"
  | "resume";

/** Poll interval while an execute request is in flight (ms). */
const EXECUTE_POLL_MS = 1500;

interface StepRecord {
  label: string;
  detail: string;
  ok: boolean;
  at: string;
}

function stamp(): string {
  return new Date().toISOString().replace("T", " ").slice(0, 19);
}

function describeError(error: unknown): string {
  if (error instanceof ApiError) return `${error.status ?? "—"} ${error.kind}: ${error.message}`;
  return error instanceof Error ? error.message : String(error);
}

type EvidencePanelState = "IDLE" | "LOADING" | "LIVE" | "EMPTY" | "UNAVAILABLE" | "FAILED";

function classifyEvidenceFailure(error: unknown): EvidencePanelState {
  if (
    error instanceof ApiError &&
    (error.kind === "NETWORK_ERROR" || [401, 403, 404, 503].includes(error.status ?? 0))
  ) {
    return "UNAVAILABLE";
  }
  return "FAILED";
}

function recordText(record: object, key: string, fallback = "—"): string {
  const value = (record as Record<string, unknown>)[key];
  if (typeof value === "string" && value.trim()) return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

function recordJson(record: object, key: string, fallback: string): string {
  const value = (record as Record<string, unknown>)[key];
  if (value === undefined || value === null) return fallback;
  try {
    const encoded = JSON.stringify(value);
    return typeof encoded === "string" ? clipForDisplay(encoded, 400) : fallback;
  } catch {
    return fallback;
  }
}

function StateChip({ state }: { state: string }) {
  const tone =
    state === "AUTHORIZED" || state === "COMPLETED"
      ? "border-emerald/40 text-emerald"
      : state === "BLOCKED"
        ? "border-red-400/40 text-red-300"
        : state === "VERIFYING" || state === "READY_FOR_REVIEW"
          ? "border-gold/40 text-gold"
          : "border-white/20 text-white/60";
  return (
    <span className={`rounded border px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest ${tone}`}>
      {state}
    </span>
  );
}

export function MissionWorkspace({
  onNavigate,
}: {
  /** Used to send the operator to the surface that selects a project, rather than
   *  pointing at a rail this surface does not render. */
  onNavigate?: (id: SurfaceId, section?: string) => void;
} = {}) {
  const { user } = useAuth();
  const uid = user?.uid ?? null;

  // The active project and the canonical workspace are the shared context's.
  // A session created while a project is active is bound to that project
  // (`project_ref`), and the server requires the canonical workspace id in that
  // case — so the binding is only offered when both are known.
  const { activeProjectId, activeProject, workspaceRef, canBindProject } = useProjectContext();

  const [activeAction, setActiveAction] = useState<ActiveAction>(null);
  const [role, setRole] = useState<AgentRole>("SENTINEL");
  const [objective, setObjective] = useState("Read-only investigation of repository entry points");
  const [targets, setTargets] = useState("README.md");
  /**
   * Seed the form from a mission the conversation proposed.
   *
   * The draft is consumed on read: it pre-fills the objective and the paths the
   * instruction named, then is discarded so a reload does not re-apply an
   * instruction the operator has already seen and possibly edited. Nothing is
   * created here — Create mission, Authorize and Execute remain three separate
   * human acts below.
   */
  const [seededFrom, setSeededFrom] = useState<string | null>(null);
  useEffect(() => {
    if (!uid) return;
    const draft = readMissionDraft(uid);
    if (!draft) return;
    setObjective(draft.objective);
    if (draft.targets.length) setTargets(draft.targets.join(", "));
    setSeededFrom(draft.from);
    clearMissionDraft();
  }, [uid]);
  const [returnState, setReturnState] = useState<"idle" | "returning" | "returned" | "failed">("idle");
  const [returnNote, setReturnNote] = useState<string | null>(null);

  const [agentId, setAgentId] = useState<string | null>(null);
  const [session, setSession] = useState<LabSession | null>(null);
  // Bind asynchronous session-view reads to the mission selected when they began.
  // A reset or switch advances the generation before an older response can land.
  const activeSessionIdRef = useRef<string | null>(null);
  const activeSessionGenerationRef = useRef(0);
  const setActiveSession = useCallback((next: LabSession | null) => {
    const nextSessionId = next?.session_id ?? null;
    if (activeSessionIdRef.current !== nextSessionId) {
      activeSessionGenerationRef.current += 1;
    }
    activeSessionIdRef.current = nextSessionId;
    setSession(next);
  }, []);
  const [run, setRun] = useState<LabRunResult | null>(null);
  const [steps, setSteps] = useState<StepRecord[]>([]);
  const [backendEvents, setBackendEvents] = useState<LabEvent[]>([]);
  const [sessionEvidence, setSessionEvidence] = useState<LabEvidenceRecord[]>([]);
  const [sessionArtifacts, setSessionArtifacts] = useState<LabArtifactRecord[]>([]);
  const [evidenceState, setEvidenceState] = useState<EvidencePanelState>("IDLE");
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [traceView, setTraceView] = useState<LabSessionView | null>(null);
  const [traceState, setTraceState] = useState<EvidencePanelState>("IDLE");
  const [traceError, setTraceError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  /** A retained session this operator could resume, if the server still serves
   *  it. Held separately from `session` so nothing renders as live until the
   *  server confirms it. */
  const [resumable, setResumable] = useState<MissionSessionHint | null>(null);
  const [resumeScopeKnown, setResumeScopeKnown] = useState<boolean | null>(null);

  /** Guards against applying poll results after unmount or after execute ends. */
  const executePollGeneration = useRef(0);

  const note = useCallback((label: string, detail: string, ok = true) => {
    setSteps((prev) => [...prev, { label, detail, ok, at: stamp() }]);
  }, []);

  /** Apply only the canonical session-view response; evidence is never synthesized locally. */
  const applySessionView = useCallback((view: LabSessionView) => {
    if (!view.session) {
      setTraceView(null);
      setTraceState("UNAVAILABLE");
      setTraceError("The session-view response did not include a session.");
      setEvidenceState("UNAVAILABLE");
      setEvidenceError("The session-view response did not include a session.");
      setBackendEvents(view.events ?? []);
      setSessionEvidence([]);
      setSessionArtifacts([]);
      return;
    }
    setActiveSession(view.session);
    setBackendEvents(view.events ?? []);

    // The active review trace is available only when every canonical collection
    // is present and its records carry the identifiers the projection joins on.
    const traceRuns = Array.isArray(view.runs) ? view.runs : null;
    const traceEvents = Array.isArray(view.events) ? view.events : null;
    const traceEvidence = Array.isArray(view.evidence) ? view.evidence : null;
    const traceArtifacts = Array.isArray(view.artifacts) ? view.artifacts : null;
    const traceCollectionsComplete =
      traceRuns !== null &&
      traceEvents !== null &&
      traceEvidence !== null &&
      traceArtifacts !== null &&
      traceRuns.every((record) => typeof record.run_id === "string" && record.run_id.length > 0) &&
      traceEvents.every((record) => typeof record.event_id === "string" && record.event_id.length > 0) &&
      traceEvidence.every((record) => typeof record.evidence_id === "string" && record.evidence_id.length > 0) &&
      traceArtifacts.every((record) => typeof record.artifact_id === "string" && record.artifact_id.length > 0);

    if (!traceCollectionsComplete) {
      setTraceView(null);
      setTraceState("UNAVAILABLE");
      setTraceError(
        "The canonical session view omitted or malformed one or more collections required for run-to-evidence review.",
      );
    } else {
      const completeView: LabSessionView = {
        ...view,
        runs: traceRuns,
        events: traceEvents,
        evidence: traceEvidence,
        artifacts: traceArtifacts,
      };
      setTraceView(completeView);
      const hasTraceRecords =
        traceRuns.length > 0 ||
        traceEvents.length > 0 ||
        traceEvidence.length > 0 ||
        traceArtifacts.length > 0;
      setTraceState(hasTraceRecords ? "LIVE" : "EMPTY");
      setTraceError(null);
    }

    const hasEvidenceCollection = Array.isArray(view.evidence);
    const hasArtifactCollection = Array.isArray(view.artifacts);
    if (!hasEvidenceCollection && !hasArtifactCollection) {
      setSessionEvidence([]);
      setSessionArtifacts([]);
      setEvidenceState("UNAVAILABLE");
      setEvidenceError("The session view did not return both evidence and artifact collections.");
      return;
    }
    const evidence = Array.isArray(view.evidence) ? view.evidence : [];
    const artifacts = Array.isArray(view.artifacts) ? view.artifacts : [];
    setSessionEvidence(evidence);
    setSessionArtifacts(artifacts);
    const incompleteCollections = !hasEvidenceCollection || !hasArtifactCollection;
    setEvidenceState(evidence.length > 0 || artifacts.length > 0 ? "LIVE" : "EMPTY");
    setEvidenceError(
      incompleteCollections
        ? "The session view omitted one or more evidence collections; only returned records are shown."
        : null,
    );
  }, []);

  /** Pull the session view so the timeline and evidence panel reflect server records. */
  const refreshView = useCallback(async (sessionId: string) => {
    if (activeSessionIdRef.current !== sessionId) return;
    const sessionGeneration = activeSessionGenerationRef.current;
    const isCurrentSessionRead = () =>
      activeSessionIdRef.current === sessionId &&
      activeSessionGenerationRef.current === sessionGeneration;

    setEvidenceState("LOADING");
    setEvidenceError(null);
    setTraceState("LOADING");
    setTraceError(null);
    setTraceView(null);
    try {
      const view = await getSessionView(sessionId);
      if (!isCurrentSessionRead()) return;
      applySessionView(view);
      if (view.session && Array.isArray(view.runs)) {
        const runs = view.runs;
        const last = runs.length > 0 ? (runs[runs.length - 1] as unknown as LabRunResult) : null;
        setRun(last);
      }
    } catch (e) {
      if (!isCurrentSessionRead()) return;
      setEvidenceState(classifyEvidenceFailure(e));
      setEvidenceError(describeError(e));
      setTraceView(null);
      setTraceState(classifyEvidenceFailure(e));
      setTraceError(describeError(e));
      throw e;
    }
  }, [applySessionView]);

  useEffect(() => {
    if (!uid) return;
    const retained = recallMissionSession(uid);
    if (!retained) return;
    let cancelled = false;
    getSessionView(retained.session_id)
      .then((view) => {
        if (cancelled) return;
        if (!view.session) {
          forgetMissionSession(uid);
          setResumable(null);
          return;
        }
        setResumable({ ...retained, session_id: view.session.session_id, objective: view.session.objective });
      })
      .catch(() => {
        if (cancelled) return;
        forgetMissionSession(uid);
      });
    return () => {
      cancelled = true;
    };
  }, [uid]);

  /**
   * While an execute HTTP request is in flight, poll the existing session view.
   * This is not a live event stream: there is no SSE/WebSocket endpoint. The
   * poll only surfaces whatever the server will already return on GET. It stops
   * when the execute request settles or the component unmounts.
   */
  useEffect(() => {
    if (activeAction !== "execute" || !session?.session_id) return;
    const sessionId = session.session_id;
    const sessionGeneration = activeSessionGenerationRef.current;
    const isCurrentSessionRead = () =>
      activeSessionIdRef.current === sessionId &&
      activeSessionGenerationRef.current === sessionGeneration;
    const generation = ++executePollGeneration.current;
    let cancelled = false;

    const tick = async () => {
      if (cancelled || executePollGeneration.current !== generation || !isCurrentSessionRead()) return;
      try {
        const view = await getSessionView(sessionId);
        if (cancelled || executePollGeneration.current !== generation || !isCurrentSessionRead()) return;
        applySessionView(view);
        const runs = view.runs ?? [];
        if (runs.length > 0) {
          const last = runs[runs.length - 1] as unknown as LabRunResult;
          if (last?.run_id) setRun((prev) => prev ?? last);
        }
      } catch {
        /* poll failures are non-fatal; the primary execute request still owns the outcome */
      }
    };

    void tick();
    const handle = window.setInterval(() => {
      void tick();
    }, EXECUTE_POLL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(handle);
    };
  }, [activeAction, session?.session_id, applySessionView]);

  const onResume = useCallback(async () => {
    if (!uid || !resumable) return;
    setActiveAction("resume");
    setError(null);
    setEvidenceState("LOADING");
    setEvidenceError(null);
    setTraceState("LOADING");
    setTraceError(null);
    setTraceView(null);
    try {
      const view = await getSessionView(resumable.session_id);
      applySessionView(view);
      // Restore server-confirmed mission context; this is not an authorization.
      setAgentId(view.session.agent_id);
      setObjective(view.session.objective);
      if (resumable.targets && resumable.targets.length > 0) {
        setTargets(resumable.targets.join(", "));
        setResumeScopeKnown(true);
      } else {
        setTargets("");
        setResumeScopeKnown(false);
      }
      setResumable(null);
      const runs = view.runs ?? [];
      const last = runs.length > 0 ? (runs[runs.length - 1] as unknown as LabRunResult) : null;
      if (last) setRun(last);
      note(
        "Mission resumed",
        `${view.session.session_id} · state ${view.session.state} · ` +
          `${runs.length} run(s) · ${(view.events ?? []).length} substrate event(s) · ` +
          `authorization ${view.session.authorization_ref ?? "none attached"}`,
      );
      if (view.session.authorization_ref && !last) {
        note(
          "Authorization not re-read",
          `${view.session.authorization_ref} is attached to this session, but no served route reads an ` +
            `authorization back. Its original terms are not reconstructed here.`,
          false,
        );
      }
    } catch (e) {
      const detail = describeError(e);
      setError(detail);
      setEvidenceState(classifyEvidenceFailure(e));
      setEvidenceError(detail);
      setTraceView(null);
      setTraceState(classifyEvidenceFailure(e));
      setTraceError(detail);
      forgetMissionSession(uid);
      setResumable(null);
      note("Resume failed", detail, false);
    } finally {
      setActiveAction(null);
    }
  }, [uid, resumable, note, applySessionView]);

  const onDismissResume = useCallback(() => {
    if (uid) forgetMissionSession(uid);
    setResumable(null);
  }, [uid]);

  const reset = useCallback(() => {
    if (uid) forgetMissionSession(uid);
    setAgentId(null);
    setActiveSession(null);
    setRun(null);
    setResumeScopeKnown(null);
    setSteps([]);
    setBackendEvents([]);
    setSessionEvidence([]);
    setSessionArtifacts([]);
    setEvidenceState("IDLE");
    setEvidenceError(null);
    setTraceView(null);
    setTraceState("IDLE");
    setTraceError(null);
    setError(null);
  }, [uid]);

  const onRefreshEvidence = useCallback(() => {
    if (!session?.session_id) return;
    void refreshView(session.session_id).catch(() => {
      /* refreshView records the failure state and message */
    });
  }, [session?.session_id, refreshView]);

  const targetList = useMemo(
    () =>
      targets
        .split(/[,\n]/)
        .map((t) => t.trim())
        .filter(Boolean),
    [targets],
  );

  const onCreateAgent = useCallback(async () => {
    setActiveAction("deploy");
    setError(null);
    try {
      const agent = await registerAgent(role, `${role} mission agent`);
      setAgentId(agent.agent_id);
      note("Agent deployed", `${agent.agent_id} · role ${agent.role} · caps ${(agent.capabilities ?? []).join(",")}`);
    } catch (e) {
      setError(describeError(e));
      note("Agent deployment failed", describeError(e), false);
    } finally {
      setActiveAction(null);
    }
  }, [role, note]);

  const onCreateSession = useCallback(async () => {
    if (!agentId) return;
    setActiveAction("create");
    setError(null);
    try {
      // A project-bound session uses the canonical workspace id the server
      // enforces; an unbound session keeps the operator-scoped reference. The
      // binding is never claimed when the canonical workspace is unknown.
      const bound = canBindProject && workspaceRef ? activeProjectId : null;
      const workspace = bound && workspaceRef ? workspaceRef.id : MISSION_WORKSPACE_REF;
      const created = await createSession(workspace, agentId, objective, bound);
      setActiveSession(created);
      if (uid) rememberMissionSession(uid, created.session_id, created.objective || objective, targetList);
      setResumeScopeKnown(true);
      note(
        "Mission created",
        `${created.session_id} · state ${created.state}${bound ? ` · project ${bound}` : " · unbound"}`,
      );
      await refreshView(created.session_id);
    } catch (e) {
      setError(describeError(e));
      note("Mission creation failed", describeError(e), false);
    } finally {
      setActiveAction(null);
    }
  }, [agentId, objective, note, uid, targetList, refreshView, canBindProject, workspaceRef, activeProjectId]);

  /**
   * Return this session's outcome to its project conversation thread.
   *
   * This is the reverse edge of the journey. The session was created with this
   * project's `project_ref`, so its outcome belongs in this project's thread.
   * The turn is appended through the same canonical bridge as any other turn —
   * there is no separate mission log. The recorded body is composed from the
   * substrate's own report, so a run that stopped at the review boundary is
   * recorded as a proposal awaiting review, never as an acceptance.
   */
  const onReturnToThread = useCallback(async () => {
    if (!session || !activeProjectId) return;
    setReturnState("returning");
    setReturnNote(null);
    try {
      const conversation = await ensureProjectConversation(
        activeProjectId,
        `${activeProject?.name ?? "Project"} conversation`,
      );
      const outcome = {
        sessionId: session.session_id,
        state: session.state,
        runId: run?.run_id ?? null,
        resultState: run?.state ?? null,
        summary: run?.summary ?? null,
      };
      const result = await appendProjectTurn(
        activeProjectId,
        conversation.id,
        "arkana",
        composeLabOutcomeTurn(outcome),
      );
      setReturnState("returned");
      setReturnNote(
        result.knowledge.status === "ingested"
          ? `Outcome recorded in the project thread (${conversation.id}) and ingested into Knowledge OS.`
          : `Outcome recorded in the project thread (${conversation.id}). Knowledge OS ingestion reported: ${result.knowledge.status}.`,
      );
      note("Outcome returned to thread", `${conversation.id} · knowledge ${result.knowledge.status}`);
    } catch (e) {
      setReturnState("failed");
      setReturnNote(describeError(e));
      note("Outcome return failed", describeError(e), false);
    }
  }, [session, activeProjectId, activeProject?.name, run, note]);

  const onExecuteUnauthorized = useCallback(async () => {
    if (!session) return;
    setActiveAction("attempt");
    setError(null);
    try {
      const result = await executeBounded(session.session_id, objective, targetList, ["read succeeds"]);
      setRun(result);
      note("BOUNDARY NOT ENFORCED", "execution succeeded without an authorization record", false);
    } catch (e) {
      const detail = describeError(e);
      note("Execution refused (expected)", detail, false);
    } finally {
      setActiveAction(null);
    }
  }, [session, objective, targetList, note]);

  const onAuthorize = useCallback(async () => {
    if (!session) return;
    setActiveAction("authorize");
    setError(null);
    try {
      const result = await authorizeSession(session.session_id, ["read", "test"], 60);
      setActiveSession(result.session);
      await refreshView(result.session.session_id);
      note(
        "Authorization recorded",
        `${result.authorization.authorization_id} · originated_by ${result.authorization.originated_by} · ` +
          `merge ${String(result.authorization.merge)} · production ${String(result.authorization.production)}`,
      );
    } catch (e) {
      setError(describeError(e));
      note("Authorization failed", describeError(e), false);
    } finally {
      setActiveAction(null);
    }
  }, [session, note, refreshView]);

  const onExecute = useCallback(async () => {
    if (!session) return;
    setActiveAction("execute");
    setError(null);
    note("Execute request in flight", "Polling session view for substrate events until the request settles. Not a live stream.");
    try {
      const result = await executeBounded(session.session_id, objective, targetList, ["read succeeds"]);
      setRun(result);
      note(
        "Bounded run complete",
        `${result.run_id} · state ${result.state} · result ${result.result_state}`,
      );
      try {
        await refreshView(session.session_id);
      } catch {
        /* the run result is authoritative for this step; leave the state as-is */
      }
    } catch (e) {
      setError(describeError(e));
      note("Bounded run failed", describeError(e), false);
      try {
        await refreshView(session.session_id);
      } catch {
        /* leave last known view */
      }
    } finally {
      executePollGeneration.current += 1;
      setActiveAction(null);
    }
  }, [session, objective, targetList, note, refreshView]);

  const busy = activeAction !== null;
  const mutating = busy;
  const executeInFlight = activeAction === "execute";
  const sessionAuthorized = Boolean(session?.authorization_ref);
  const executableState = session?.state === "AUTHORIZED" || session?.state === "QUEUED";
  const canCreateSession = Boolean(agentId) && objective.trim().length > 0 && targetList.length > 0 && !session && !busy;
  const canAttempt = Boolean(session) && targetList.length > 0 && !sessionAuthorized && !busy;
  const canAuthorize = Boolean(session) && targetList.length > 0 && !sessionAuthorized && !busy;
  const canExecute = Boolean(session) && sessionAuthorized && executableState && targetList.length > 0 && !run && !busy;
  const nextDecision = !agentId
    ? "Deploy the mission agent."
    : !session
      ? "Confirm the scope, then create the mission."
      : session.state === "READY_FOR_REVIEW"
        ? "This mission is at READY_FOR_REVIEW and cannot execute again. Review its evidence and record a separate human decision."
        : !sessionAuthorized
          ? "Review the scope and record a separate human authorization."
          : !executableState
            ? `The substrate reports ${session.state}; execution is not available in this state.`
            : !run
              ? "Execute the bounded run, then review its returned evidence."
              : "Review the run and its evidence; acceptance remains a human decision.";

  return (
    <div className="space-y-4" data-testid="mission-workspace">
      <Panel>
        <div className="mb-3 flex items-center justify-between">
          <p className="font-mono text-[11px] uppercase tracking-widest text-white/40">Mission Control</p>
          <button
            type="button"
            onClick={reset}
            disabled={mutating || steps.length === 0}
            data-testid="mission-reset"
            className="font-mono text-[10px] uppercase tracking-widest text-white/40 hover:text-white/80 disabled:opacity-30"
          >
            Reset
          </button>
        </div>

        <div
          className="mb-4 rounded-lg border border-gold/25 bg-gold/5 px-3 py-3"
          data-testid="mission-next-decision"
        >
          <p className="font-mono text-[10px] uppercase tracking-widest text-gold/80">Next decision</p>
          <p className="mt-1 text-sm leading-6 text-white/75">{nextDecision}</p>
        </div>

        {resumable ? (
          <div
            className="mb-3 rounded border border-azure/40 bg-azure/5 px-3 py-2"
            data-testid="mission-resume-offer"
          >
            <p className="text-xs text-white/70">
              A mission from a previous visit is still on the substrate:{" "}
              <span className="font-mono text-azure">{resumable.session_id}</span>. Resuming re-reads its session and objective from the server. Targets come from a user-scoped local hint because the session contract does not return them; if the hint is absent, execution remains disabled. Authorization is not reconstructed.
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={onResume}
                disabled={mutating}
                data-testid="mission-resume"
                className="rounded border border-azure/50 px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-azure hover:border-azure disabled:opacity-30"
              >
                Resume mission
              </button>
              <button
                type="button"
                onClick={onDismissResume}
                disabled={mutating}
                data-testid="mission-resume-dismiss"
                className="rounded border border-white/20 px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-white/50 hover:border-white/40 disabled:opacity-30"
              >
                Start fresh
              </button>
            </div>
          </div>
        ) : null}

        {activeAction ? (
          <div
            className="mb-3 rounded border border-white/15 bg-white/5 px-3 py-2"
            data-testid="mission-request-in-flight"
          >
            <p className="font-mono text-[10px] uppercase tracking-widest text-white/50">
              Request in flight · {activeAction}
            </p>
            <p className="mt-1 text-xs text-white/55">
              {executeInFlight
                ? "Execute is awaiting the server response. Session view is being polled for substrate events. This is not a live stream and is not a LIVE indicator."
                : "A mutating step is awaiting the server. Prior steps and events stay visible."}
            </p>
          </div>
        ) : null}

        <div className="grid gap-3 md:grid-cols-2">
          <label className="block">
            <span className="font-mono text-[10px] uppercase tracking-widest text-white/40">Agent role</span>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as AgentRole)}
              disabled={Boolean(agentId) || mutating}
              data-testid="mission-role"
              className="mt-1 w-full rounded border border-line bg-ink px-2 py-1.5 text-sm text-white disabled:opacity-50"
            >
              {AGENT_ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                  {READ_ONLY_ROLES.includes(r) ? " (read-only)" : ""}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="font-mono text-[10px] uppercase tracking-widest text-white/40">
              Read targets (comma separated)
            </span>
            <input
              value={targets}
              onChange={(e) => setTargets(e.target.value)}
              disabled={Boolean(session) || Boolean(run) || busy}
              data-testid="mission-targets"
              className="mt-1 w-full rounded border border-line bg-ink px-2 py-1.5 font-mono text-xs text-white disabled:opacity-50"
            />
          </label>
        </div>

        <label className="mt-3 block">
          <span className="font-mono text-[10px] uppercase tracking-widest text-white/40">Objective</span>
          <input
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
            disabled={Boolean(session) || Boolean(run) || busy}
            data-testid="mission-objective"
            className="mt-1 w-full rounded border border-line bg-ink px-2 py-1.5 text-sm text-white disabled:opacity-50"
          />
        </label>

        {seededFrom ? (
          <p
            className="mt-3 rounded border border-gold/25 bg-gold/5 px-3 py-2 text-xs text-white/70"
            data-testid="mission-seeded-from"
          >
            Objective proposed from the <span className="font-mono text-gold">{seededFrom}</span>{" "}
            conversation. It is a draft: nothing is created or authorized until you press Create
            mission, then Authorize.
          </p>
        ) : null}

        <div className="mt-4 rounded-lg border border-azure/25 bg-azure/5 p-3" data-testid="mission-scope-preview">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-mono text-[10px] uppercase tracking-widest text-azure/90">Scope preview</p>
            <span className="font-mono text-[10px] uppercase tracking-widest text-white/45">
              {!session ? "LOCAL DRAFT · NOT PERSISTED" : resumeScopeKnown === false ? "SESSION CONFIRMED · TARGETS UNKNOWN" : "SESSION CONFIRMED · TARGETS FROM LOCAL SCOPE"}
            </span>
          </div>
          <dl className="mt-3 grid gap-3 sm:grid-cols-2">
            <div className="min-w-0">
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">Intent</dt>
              <dd className="mt-1 break-words text-sm text-white/80">{objective.trim() || "No intent entered."}</dd>
            </div>
            <div className="min-w-0">
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">Agent role</dt>
              <dd className="mt-1 break-words text-sm text-white/80">
                {role} · {READ_ONLY_ROLES.includes(role) ? "read-only role" : "broader registered role; this mission still requests read operations only"}
              </dd>
            </div>
            <div className="min-w-0 sm:col-span-2">
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">Read targets</dt>
              <dd className="mt-1">
                {targetList.length === 0 ? (
                  <p className="text-sm text-amber-300/90">No targets configured. Add at least one read target before creating an executable mission.</p>
                ) : (
                  <ul className="flex flex-wrap gap-2">
                    {targetList.map((target, index) => (
                      <li key={`${target}-${index}`} className="max-w-full break-all rounded border border-line bg-ink/50 px-2 py-1 font-mono text-xs text-white/70">
                        {target}
                      </li>
                    ))}
                  </ul>
                )}
              </dd>
            </div>
            <div>
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">Operation ceiling</dt>
              <dd className="mt-1 text-sm text-white/75">READ only · {targetList.length} target(s) · requires_write: false</dd>
            </div>
            <div>
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">Human gate</dt>
              <dd className="mt-1 text-sm text-white/75">Authorization is separate. Merge and production deployment are not available here.</dd>
            </div>
          </dl>
          <p className="mt-3 text-xs leading-5 text-white/45">
            {session
              ? resumeScopeKnown === false
                ? "The server confirms the session and objective, but the original read targets are unavailable from the session contract and no saved local scope hint was found. Execution remains disabled; reset this view and start a new mission to define targets."
                : "The server confirms the session and objective. Read targets are retained as a user-scoped local hint, not returned by the server. Intent and targets are locked to prevent scope drift; authorization remains a separate human action."
              : "This is a local draft preview, not a backend-generated plan or evidence. The mission is persisted only after the server confirms Create mission. Authorization remains a separate human action."}
          </p>
        </div>

        {/*
          Session scope, stated *before* the authorization control. The Lab used
          to say only "select a project in the rail", and this surface renders no
          rail: the instruction named a control the operator could not see. The
          three concepts are stated apart here — selected, lifecycle, and what
          this session will actually be bound to.
        */}
        <div
          className="mt-4 rounded-lg border border-line bg-ink/40 px-3 py-3"
          data-testid="mission-session-scope"
        >
          <p className="font-mono text-[10px] uppercase tracking-widest text-white/40">Session scope</p>
          <dl className="mt-2 grid grid-cols-[minmax(0,7rem)_1fr] gap-x-3 gap-y-1.5 text-xs">
            <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">selected</dt>
            <dd className="min-w-0 break-words text-white/75">
              {activeProject ? (
                <span>
                  {activeProject.name}
                  <span className="ml-2 font-mono text-[10px] text-white/30">{activeProject.id}</span>
                </span>
              ) : (
                <span className="text-white/45">none selected</span>
              )}
            </dd>
            <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">lifecycle</dt>
            <dd className="min-w-0 break-words text-white/60">
              {activeProject ? (activeProject.status ?? "UNKNOWN") : "— "}
              <span className="ml-2 text-[11px] text-white/30">project status, not a binding</span>
            </dd>
            <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">session</dt>
            <dd className="min-w-0 break-words" data-testid="mission-session-binding">
              {session ? (
                <span className="text-white/75">
                  {session.project_ref ? `bound to ${session.project_ref}` : "UNBOUND — this session carries no project_ref"}
                  <span className="ml-2 font-mono text-[10px] text-white/30">{session.session_id}</span>
                </span>
              ) : activeProjectId && canBindProject && workspaceRef ? (
                <span className="text-white/60">
                  will bind to {activeProjectId} in workspace {workspaceRef.id} when created
                </span>
              ) : activeProjectId ? (
                <span className="text-gold/80">
                  will be created UNBOUND — the canonical workspace could not be read, so no binding is claimed
                </span>
              ) : (
                <span className="text-white/45">will be created UNBOUND — no project is selected</span>
              )}
            </dd>
          </dl>
          {!activeProject ? (
            onNavigate ? (
              <button
                type="button"
                onClick={() => onNavigate("projects")}
                data-testid="mission-select-project"
                className="mt-3 rounded border border-white/20 px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-white/60 transition hover:border-gold/40 hover:text-white"
              >
                Select a project
              </button>
            ) : null
          ) : null}
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={onCreateAgent}
            disabled={Boolean(agentId) || mutating}
            data-testid="mission-deploy-agent"
            className="rounded border border-white/20 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-white/70 hover:border-white/40 disabled:opacity-30"
          >
            1 · Deploy agent
          </button>
          <button
            type="button"
            onClick={onCreateSession}
            disabled={!canCreateSession}
            data-testid="mission-create"
            className="rounded border border-white/20 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-white/70 hover:border-white/40 disabled:opacity-30"
          >
            2 · Create mission
          </button>
          <button
            type="button"
            onClick={onExecuteUnauthorized}
            disabled={!canAttempt}
            data-testid="mission-attempt"
            title="Attempts execution before authorization, to show the boundary refusing."
            className="rounded border border-amber-400/40 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-amber-300/90 hover:border-amber-400/70 disabled:opacity-30"
          >
            3 · Attempt before authorization
          </button>
          <button
            type="button"
            onClick={onAuthorize}
            disabled={!canAuthorize}
            data-testid="mission-authorize"
            className="rounded border border-gold/50 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-gold hover:border-gold disabled:opacity-30"
          >
            4 · Record human authorization
          </button>
          <button
            type="button"
            onClick={onExecute}
            disabled={!canExecute}
            data-testid="mission-execute"
            className="rounded border border-emerald/40 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-emerald hover:border-emerald disabled:opacity-30"
          >
            5 · Execute bounded run
          </button>
          <button
            type="button"
            onClick={onReturnToThread}
            disabled={!session || !activeProjectId || returnState === "returning"}
            data-testid="mission-return-to-thread"
            title={
              activeProjectId
                ? "Record this session's outcome in the active project's conversation thread."
                : "Select a project first — an outcome returns to the thread it belongs to."
            }
            className="rounded border border-azure/40 px-3 py-1.5 font-mono text-[10px] uppercase tracking-widest text-azure hover:border-azure disabled:opacity-30"
          >
            6 · Return outcome to thread
          </button>
        </div>

        <p className="mt-3 text-xs leading-5 text-white/45" data-testid="mission-binding">
          {activeProjectId
            ? canBindProject
              ? `Project binding: this session is created with project_ref = ${activeProjectId} and the canonical workspace ${workspaceRef?.id}.`
              : `Project ${activeProjectId} is selected, but the canonical workspace could not be read, so the session is created unbound rather than claiming a binding the server would refuse.`
            : "No project is selected, so a session is created unbound. Select a project in Projects or Solariun to bind it."}
        </p>

        {returnNote ? (
          <p
            className={`mt-2 text-xs ${returnState === "failed" ? "text-red-300" : "text-white/60"}`}
            data-testid="mission-return-note"
          >
            {returnNote}
          </p>
        ) : null}

        {error ? (
          <p className="mt-3 text-xs text-red-300" data-testid="mission-error">
            {error}
          </p>
        ) : null}

        {session ? (
          <div className="mt-4 flex flex-wrap items-center gap-2 text-xs" data-testid="mission-session-meta">
            <StateChip state={session.state} />
            <span className="font-mono text-white/50">{session.session_id}</span>
            {session.authorization_ref ? (
              <span className="font-mono text-white/40">auth {session.authorization_ref}</span>
            ) : null}
            <span className="text-white/35">{SESSION_STATE_MEANING[session.state] ?? session.state}</span>
          </div>
        ) : null}
      </Panel>

      {session ? (
        <LabWorkerDispatch
          key={session.session_id}
          sessionId={session.session_id}
          authorized={sessionAuthorized}
          objective={objective}
          onSettled={() =>
            activeSessionIdRef.current === session.session_id
              ? refreshView(session.session_id)
              : Promise.resolve()
          }
        />
      ) : null}

      {session ? (
        <LabBoundedTest
          key={session.session_id}
          sessionId={session.session_id}
          sessionState={session.state}
          namedOperations={null}
          objective={objective}
          onSettled={() =>
            activeSessionIdRef.current === session.session_id
              ? refreshView(session.session_id)
              : Promise.resolve()
          }
        />
      ) : null}


      {session ? (
        <div data-testid="mission-trace-review">
          {traceState === "IDLE" ? (
            <Panel>
              <p className="text-xs text-white/40">Run-to-evidence trace has not been loaded for this session.</p>
            </Panel>
          ) : null}
          {traceState === "LOADING" ? (
            <Panel>
              <p className="text-xs text-white/40" aria-live="polite">
                Loading runs, work events, evidence and artifacts from the canonical session view…
              </p>
            </Panel>
          ) : null}
          {traceState === "UNAVAILABLE" ? (
            <Panel>
              <p className="text-xs text-amber-200/80">
                Run-to-evidence trace unavailable. The canonical session view did not supply every required collection;
                no local substitute is shown.{traceError ? ` ${traceError}` : ""}
              </p>
            </Panel>
          ) : null}
          {traceState === "FAILED" ? (
            <Panel>
              <p className="text-xs text-red-300">
                Run-to-evidence trace read failed: {traceError ?? "failure detail unavailable"}. No local substitute is shown.
              </p>
            </Panel>
          ) : null}
          {(traceState === "LIVE" || traceState === "EMPTY") && traceView ? (
            <LabRunTrace view={traceView} />
          ) : null}
        </div>
      ) : null}

      {steps.length > 0 ? (
        <Panel>
          <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">Operator timeline</p>
          <ol className="space-y-2" data-testid="mission-steps">
            {steps.map((s, i) => (
              <li key={`${s.at}-${i}`} className="flex gap-3 text-xs">
                <span className="shrink-0 font-mono text-[10px] text-white/30">{s.at}</span>
                <span
                  className={`shrink-0 font-mono text-[10px] uppercase tracking-widest ${
                    s.ok ? "text-emerald" : "text-amber-300"
                  }`}
                >
                  {s.label}
                </span>
                <span className="min-w-0 break-words font-mono text-[11px] text-white/60">{s.detail}</span>
              </li>
            ))}
          </ol>
        </Panel>
      ) : null}

      {backendEvents.length > 0 ? (
        <Panel>
          <div data-testid="mission-event-stream">
            <p className="mb-1 font-mono text-[11px] uppercase tracking-widest text-white/40">
              Substrate events · {backendEvents.length}
            </p>
            <p className="mb-3 text-xs text-white/35">Events recorded by the substrate, not narrated by this surface.</p>
          </div>
          <ol className="space-y-1" data-testid="mission-backend-events">
            {backendEvents.map((ev) => (
              <li key={ev.event_id} className="font-mono text-[11px] text-white/55">
                <span className="text-white/30">{ev.sequence}</span> {ev.event_type}
                {ev.run_id ? ` · run ${ev.run_id}` : ""}
              </li>
            ))}
          </ol>
        </Panel>
      ) : null}

      {run ? (
        <Panel>
          <p className="mb-3 font-mono text-[11px] uppercase tracking-widest text-white/40">
            Evidence · {run.result_state}
          </p>
          <dl className="mb-3 grid gap-2 text-xs sm:grid-cols-3">
            <div>
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">run</dt>
              <dd className="font-mono text-white/80" data-testid="mission-run-id">{run.run_id}</dd>
            </div>
            <div>
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">state</dt>
              <dd className="mt-0.5">
                <StateChip state={run.state} />
              </dd>
            </div>
            <div>
              <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">evidence</dt>
              <dd className="font-mono text-white/80" data-testid="mission-evidence-ref">
                {(run.evidence_refs ?? []).join(", ") || "—"}
              </dd>
            </div>
          </dl>

          {(run.observations ?? []).length === 0 ? (
            <p className="text-xs text-white/35">The run recorded no observations.</p>
          ) : (
            <ul className="space-y-2">
              {(run.observations ?? []).map((o, i) => (
                <li key={i} className="rounded border border-line bg-ink/60 p-2">
                  <p className="font-mono text-[10px] uppercase tracking-widest text-white/40">
                    {o.kind} · {o.target ?? "—"} · {o.ok ? "ok" : "failed"}
                  </p>
                  {o.error ? (
                    <p className="mt-1 text-xs text-red-300">{o.error}</p>
                  ) : (
                    <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-white/60">
                      {o.content ? clipForDisplay(o.content) : "— empty —"}
                    </pre>
                  )}
                </li>
              ))}
            </ul>
          )}

          <p className="mt-3 rounded border border-gold/30 bg-gold/5 px-3 py-2 text-xs text-gold/90">
            This run reached <span className="font-mono">{run.state}</span> — a proposal awaiting human review. It is
            not an acceptance, and the substrate cannot merge, deploy, or self-authorize.
          </p>
        </Panel>
      ) : null}

      {session ? (
        <div data-testid="mission-recorded-evidence">
        <Panel>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-widest text-white/40">Recorded evidence &amp; artifacts</p>
              <p className="mt-1 text-xs text-white/35">Server-returned records linked to this session; missing records are not inferred.</p>
            </div>
            <div className="flex items-center gap-2">
              <StateChip state={evidenceState} />
              <button
                type="button"
                onClick={onRefreshEvidence}
                disabled={mutating || evidenceState === "LOADING"}
                className="rounded border border-white/20 px-2 py-1 font-mono text-[10px] uppercase tracking-widest text-white/55 hover:border-white/40 disabled:opacity-30"
              >
                Refresh evidence
              </button>
            </div>
          </div>

          {evidenceState === "IDLE" ? (
            <p className="text-xs text-white/40">Evidence has not been loaded for this session view yet.</p>
          ) : null}
          {evidenceState === "LOADING" ? (
            <p className="text-xs text-white/40" aria-live="polite">Loading server-recorded evidence…</p>
          ) : null}
          {evidenceState === "EMPTY" ? (
            <p className="text-xs text-white/40">The server returned no evidence records or artifacts for this session yet.</p>
          ) : null}
          {evidenceState === "UNAVAILABLE" ? (
            <p className="text-xs text-amber-200/80">Server evidence is unavailable. No local substitute is shown.{evidenceError ? ` ${evidenceError}` : ""}</p>
          ) : null}
          {evidenceState === "FAILED" ? (
            <p className="text-xs text-red-300">The evidence read failed: {evidenceError ?? "failure detail unavailable"}.</p>
          ) : null}

          {evidenceState === "LIVE" && evidenceError ? (
            <p className="mb-3 text-xs text-amber-200/80">{evidenceError}</p>
          ) : null}
          {evidenceState === "LIVE" ? (
            <div className="space-y-4">
              {sessionEvidence.length > 0 ? (
                <section>
                  <p className="mb-2 font-mono text-[10px] uppercase tracking-widest text-white/40">Evidence records ({sessionEvidence.length})</p>
                  <ul className="space-y-2">
                    {sessionEvidence.map((record, index) => (
                      <li key={recordText(record, "evidence_id", `evidence-${index}`)} className="rounded border border-line bg-ink/50 p-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="break-all font-mono text-[11px] text-azure">{recordText(record, "evidence_id", "Evidence ID unavailable")}</span>
                          <StateChip state={recordText(record, "state", "UNKNOWN")} />
                        </div>
                        <p className="mt-2 text-sm text-white/75">{recordText(record, "summary", "Summary not supplied by the server.")}</p>
                        <dl className="mt-2 grid gap-2 text-xs sm:grid-cols-2">
                          <div>
                            <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">run reference</dt>
                            <dd className="mt-0.5 break-all font-mono text-white/60">{recordText(record, "run_ref", "Not supplied")}</dd>
                          </div>
                          <div>
                            <dt className="font-mono text-[10px] uppercase tracking-widest text-white/35">recorded at</dt>
                            <dd className="mt-0.5 break-all font-mono text-white/60">{recordText(record, "timestamp_utc", "Timestamp unavailable")}</dd>
                          </div>
                        </dl>
                        <details className="mt-2">
                          <summary className="cursor-pointer font-mono text-[10px] uppercase tracking-widest text-white/45">Provenance &amp; detail</summary>
                          <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-[10px] text-white/50">provenance: {recordJson(record, "provenance", "not supplied by the server")}
detail: {recordJson(record, "detail", "not supplied by the server")}</pre>
                        </details>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}

              {sessionArtifacts.length > 0 ? (
                <section>
                  <p className="mb-2 font-mono text-[10px] uppercase tracking-widest text-white/40">Artifacts ({sessionArtifacts.length})</p>
                  <ul className="space-y-2">
                    {sessionArtifacts.map((artifact, index) => (
                      <li key={recordText(artifact, "artifact_id", `artifact-${index}`)} className="rounded border border-line bg-ink/50 p-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="break-all font-mono text-[11px] text-azure">{recordText(artifact, "artifact_id", "Artifact ID unavailable")}</span>
                          <span className="font-mono text-[10px] uppercase tracking-widest text-white/45">{recordText(artifact, "kind", "Kind unavailable")}</span>
                        </div>
                        <p className="mt-2 text-sm text-white/75">{recordText(artifact, "title", "Title not supplied by the server.")}</p>
                        <p className="mt-1 break-all font-mono text-[10px] text-white/40">run {recordText(artifact, "run_id", "reference unavailable")} · {recordText(artifact, "created_at", "timestamp unavailable")}</p>
                        <details className="mt-2">
                          <summary className="cursor-pointer font-mono text-[10px] uppercase tracking-widest text-white/45">Artifact content</summary>
                          <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-[10px] text-white/50">{recordJson(artifact, "content", "Content not supplied by the server.")}</pre>
                        </details>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
            </div>
          ) : null}
        </Panel>
      </div>
      ) : null}
    </div>
  );
}
