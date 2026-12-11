"""The mission workspace contract (ARKADIA Unified Engineering Lab MVP).

The mission workspace is the first surface that *writes* through the Lab API:
it creates a session, records an authorization, and executes a bounded run.
Every shape it depends on is therefore a load-bearing contract, and each one
below was measured against the running backend rather than inferred.

These are source-level assertions, matching the convention used by the other
console-contract guards in this repository. They pin the properties that would
be silently wrong rather than loudly broken:

* the execute endpoint must not be reachable without an authorization step;
* the session view is a WRAPPER, so reading `state` off the response is a bug;
* the surface must not claim acceptance for a run that stops at review.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONSOLE = REPO / "web" / "arkadia_console" / "src"
CONTRACT = CONSOLE / "components" / "lab" / "missionContract.ts"
WORKSPACE = CONSOLE / "components" / "lab" / "MissionWorkspace.tsx"
PAGE = CONSOLE / "pages" / "EngineeringLabPage.tsx"
DISPATCH = CONSOLE / "components" / "lab" / "LabWorkerDispatch.tsx"
LAB_ROUTES = REPO / "api" / "lab_routes.py"


def _read(path: Path) -> str:
    assert path.exists(), f"missing {path.relative_to(REPO)}"
    return path.read_text(encoding="utf-8")


# -- the served contract the UI depends on ------------------------------------


def test_session_view_is_a_wrapper_not_a_bare_session():
    """`GET /sessions/{id}` returns a wrapper; the UI must unwrap it.

    Measured: the handler returns `runtime.session_view(...)`, whose payload is
    `{session, agent, runs, events, evidence, artifacts, loop, ...}`. A caller
    that reads `.state` off that object gets `undefined` -- a silent wrong
    answer rather than an error. This asserts both sides: the served shape and
    the client's unwrapping of it.
    """
    routes = _read(LAB_ROUTES)
    assert "def session_view" in _read(REPO / "lab" / "engineering_lab" / "runtime.py")
    assert '"session": session,' in _read(REPO / "lab" / "engineering_lab" / "runtime.py")

    contract = _read(CONTRACT)
    assert "interface LabSessionView" in contract
    assert "session: LabSession;" in contract, "the wrapper must expose `session` as its own field"

    workspace = _read(WORKSPACE)
    assert "view.session" in workspace, (
        "the workspace must read the session off the view wrapper; reading it off "
        "the response directly yields undefined"
    )
    assert "getSessionView(" in workspace
    # The bare-session accessor must not exist: it encoded the wrong shape.
    assert not _detects_bare_session_read(contract), (
        "a bare `getSession` would hide the wrapper and reintroduce the undefined-state bug"
    )


def test_execute_is_gated_by_a_separate_authorization_call():
    """SESSION != AUTHORIZATION: the UI must not collapse the two steps.

    The backend refuses a PROPOSED session with 400. The surface therefore needs
    a distinct authorize call, and the execute call must not be reachable
    without it.
    """
    contract = _read(CONTRACT)
    assert "authorizeSession" in contract
    assert "executeBounded" in contract

    workspace = _read(WORKSPACE)
    # The execute button is enabled only when an authorization is present.
    # "Present" means the SUBSTRATE reports one (`session.authorization_ref`),
    # not that this component recorded one locally: a resumed session carries
    # the reference while the local object is empty, and gating on the local
    # object would let step 3 succeed and raise a false BOUNDARY NOT ENFORCED.
    assert re.search(
        r"const canExecute = Boolean\(session\) && sessionAuthorized && executableState && targetList\.length > 0 && !run && !busy;",
        workspace,
    ), "execution must require authorization, an executable substrate state, and no active/completed local run"
    assert "sessionAuthorized" in workspace
    assert "session?.authorization_ref" in workspace
    # And an explicit pre-authorization attempt exists, so the gate is observable.
    assert "onExecuteUnauthorized" in workspace
    assert "Attempt before authorization" in workspace

    routes = _read(LAB_ROUTES)
    assert "session must be AUTHORIZED or QUEUED to execute" in _read(
        REPO / "lab" / "engineering_lab" / "runtime.py"
    )
    assert "record_authorization" in routes


def test_run_is_presented_as_a_proposal_not_an_acceptance():
    """A run stops at the review boundary. The surface must not claim success."""
    workspace = _read(WORKSPACE)
    assert "awaiting human review" in workspace
    assert "not an acceptance" in workspace
    assert "cannot merge, deploy, or self-authorize" in workspace
    # The prohibited words must not appear as a completion claim.
    assert "Run succeeded" not in workspace
    assert "deployment complete" not in workspace.lower()


def test_workspace_is_read_only_by_construction():
    """The workspace admits read and bounded test operations, never writes."""
    contract = _read(CONTRACT)
    assert "requires_write: false" in contract, (
        "the mission workspace must keep bounded execution explicitly non-write"
    )
    assert 'kind: "read"' in contract
    assert 'kind: "test"' in contract
    assert not re.search(r'kind:\s*"write"', contract)


def test_authorization_is_surfaced_as_human_originated():
    """The recorded authorization must be shown as human-originated and bounded."""
    workspace = _read(WORKSPACE)
    assert "originated_by" in workspace
    assert "merge_prohibited" in _read(CONTRACT) or "merge" in _read(CONTRACT)


def _mission_mount(page: str) -> "re.Match[str] | None":
    """The ``<MissionWorkspace ... />`` mount, with or without props.

    The invariant is *mounted, not merely imported* — the surface passes the
    shared router down as ``onNavigate`` so the Lab can send an operator to the
    project selector instead of naming a rail it does not render. Pinning the
    propless literal made that prop a test failure rather than a behaviour.
    """
    return re.search(r"<MissionWorkspace(?:\s[^>]*)?/>", page)


def test_workspace_is_mounted_on_the_engineering_lab_surface():
    page = _read(PAGE)
    assert "MissionWorkspace" in page
    assert _mission_mount(page) is not None, "the workspace must actually render, not merely be imported"
    # Negative control: an import alone must not satisfy the mount assertion.
    assert _mission_mount('import { MissionWorkspace } from "./MissionWorkspace";') is None


def test_substrate_event_stream_is_rendered_not_narrated():
    """The timeline must read the backend's own events.

    A client-side narration of what the operator clicked is not evidence. The
    surface renders the session's recorded events and says whose sequence it is.
    """
    workspace = _read(WORKSPACE)
    assert "mission-event-stream" in workspace
    assert "backendEvents" in workspace
    assert "recorded by the substrate, not narrated by this surface" in workspace
    assert "view.events" in workspace


def test_mission_paths_come_from_the_one_endpoint_registry():
    """The mission contract must not inline endpoint paths.

    Measured defect: the first cut passed five raw literals to `apiRequest`
    (`"/api/lab/engineering/agents"`, the session collection, and the
    authorize/execute sub-resources), which
    `tests/test_console_endpoint_registry_contract.py` rejects — a literal is a
    second, unreviewed endpoint contract. The paths now derive from
    `endpoints.labAgents` / `endpoints.labSessions`, so a registry rename is a
    single edit.
    """
    contract = _read(CONTRACT)
    assert 'from "../../lib/endpoints"' in contract
    assert "endpoints.labAgents" in contract
    assert "endpoints.labSessions" in contract
    # The declared builder is used for the session view rather than re-derived.
    assert "labSession(sessionId)" in contract
    # No raw Lab path literal may remain.
    literals = re.findall(r'apiRequest<[^>]*>\(\s*(["`])/api/', contract)
    assert literals == [], f"apiRequest is given a raw path literal: {literals}"


def test_negative_control_detector_flags_the_bare_session_read():
    """Negative control: the guard must detect the exact defect it claims to.

    The defect is a client that types the session endpoint as a bare
    `LabSession` and reads `.state` off the wrapper, yielding `undefined`.
    This feeds the detector that pre-repair shape and asserts it is reported,
    then feeds it the repaired shape and asserts it is not. A guard that is
    silent on both is not a guard.
    """
    detector = _detects_bare_session_read

    broken = (
        "export function getSession(sessionId: string): Promise<LabSession> {\n"
        "  return apiRequest<LabSession>(`/api/lab/engineering/sessions/${sessionId}`);\n"
        "}\n"
    )
    assert detector(broken) is True, "the detector must flag the bare-session accessor"

    # The mutation that actually reintroduces the bug: the *view* accessor with
    # the wrong return type. The first cut of this detector matched the name
    # `getSession` only, so it passed this exact mutation -- measured, the live
    # file stayed green with `Promise<LabSession>` planted on `getSessionView`.
    mistyped_view = (
        "export function getSessionView(sessionId: string): Promise<LabSession> {\n"
        "  return apiRequest<LabSession>(labSession(sessionId));\n"
        "}\n"
    )
    assert detector(mistyped_view) is True, (
        "the detector must flag the view accessor mistyped as a bare session"
    )

    # A bare-session return is legitimate when it reads the *collection*: POST
    # /sessions really does respond with a session, not a view.
    legitimate_create = (
        "export function createSession(): Promise<LabSession> {\n"
        "  return apiRequest<LabSession>(endpoints.labSessions, { method: \"POST\" });\n"
        "}\n"
    )
    assert detector(legitimate_create) is False, (
        "the detector must not flag the collection create, which returns a real bare session"
    )

    repaired = (
        "export function getSessionView(sessionId: string): Promise<LabSessionView> {\n"
        "  return apiRequest<LabSessionView>(labSession(sessionId));\n"
        "}\n"
    )
    assert detector(repaired) is False, "the detector must accept the unwrapping accessor"

    # And the live file must be in the accepted state.
    assert detector(_read(CONTRACT)) is False


def _detects_bare_session_read(source: str) -> bool:
    """True when a function reads the session *view* endpoint as a bare session.

    The defect is a shape, not a name: any function whose body reads
    `GET /sessions/{id}` (the wrapper) while declaring its return type as the
    bare `LabSession` will hand callers an object with no `.session`, so
    `view.state` is `undefined` — a silent wrong answer.

    Matching on the name `getSession` alone was the first cut's defect: it
    accepted the live file for the wrong reason and stayed silent when the
    wrong return type was planted on `getSessionView`, which is the mutation
    that actually reintroduces the bug. The detector now judges the shape.
    """
    for match in re.finditer(
        r"function\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*:\s*Promise<\s*([A-Za-z_$][\w$]*)\s*>",
        source,
    ):
        name, returned = match.group(1), match.group(2)
        if returned != "LabSession":
            continue
        # `createSession` legitimately returns a bare session: POST /sessions
        # really does respond with one. Only a *view* read is the defect.
        brace = source.find("{", match.end())
        if brace == -1:
            continue
        body = _function_body(source, brace)
        if body is None:
            continue
        reads_view = "labSession(" in body or re.search(r"sessions/\$\{", body) is not None
        if reads_view:
            return True
    return False


def _function_body(source: str, brace_at: int) -> str | None:
    """The brace-balanced body starting at *brace_at*, or ``None``."""
    depth = 0
    for i in range(brace_at, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[brace_at : i + 1]
    return None


# -- resume across a reload ---------------------------------------------------


def test_resume_never_reconstructs_an_authorization():
    """A resumed session must not fabricate an authorization record.

    Measured against the running backend: no served route reads an
    authorization back. `GET /sessions/{id}/authorize` is `405`, there is no
    `/authorizations` collection (`404`), and the session view carries only
    `authorization_ref` — not the record. The original `originated_by`,
    `operations_allowed`, and duration are therefore unknowable client-side.

    A surface that rebuilt an `LabAuthorization` from the stored id would be
    asserting `originated_by: "human"` on evidence it does not have — inventing
    the very claim the substrate exists to keep. Resume must read the session
    and its state from the server and leave the authorization absent.
    """
    workspace = _read(WORKSPACE)
    contract = _read(CONTRACT)

    # The resume handler must not set an authorization.
    body = _resume_handler_body(workspace)
    assert body is not None, "the resume handler must exist"
    assert "setAuthorization" not in body, (
        "resume must not reconstruct an authorization; no route can read one back"
    )
    # The same property through `_resume_reconstructs_authorization` — the
    # detector the file's own control is written against. Without this call the
    # detector is reached only by its control, so weakening the shared detector
    # reddens nothing but a node labelled a control.
    assert not _resume_reconstructs_authorization(workspace), (
        "the resume path reconstructs an authorization it cannot have read"
    )
    assert "applySessionView(view)" in body and "getSessionView" in body, (
        "resume must apply the session view re-read from the server"
    )

    # And the client must not offer an authorization accessor at all.
    assert "getAuthorization" not in contract, (
        "there is no served authorization read; a client accessor would be a fabrication"
    )
    # The session view is the only source of authorization *identity*.
    assert "authorization_ref" in contract


def test_resume_does_not_treat_a_stored_id_as_authority():
    """A stored id is a hint. It must be confirmed by a real read.

    The id lives in localStorage, which any script on the origin can write. If
    the surface adopted it without a read, a forged id would present as a live
    mission. The mount effect must confirm it and discard it on failure.
    """
    workspace = _read(WORKSPACE)
    effect = _resume_effect_body(workspace)
    assert effect is not None, "the mount effect must exist"
    assert "getSessionView(retained.session_id)" in effect, "the retained id must be confirmed by a real read"
    assert re.search(
        r"if \(!view\.session\) \{\s*forgetMissionSession\(uid\);",
        effect,
    ), "a missing server session must discard its stale local resume hint"
    assert "forgetMissionSession(uid);" in effect, (
        "a failed server read must also discard the stale local resume hint"
    )
    # The offer is held separately from the live session.
    assert "resumable" in workspace
    assert re.search(r"setResumable\(\{\s*\.\.\.retained,\s*session_id:\s*view\.session\.session_id,\s*objective:\s*view\.session\.objective\s*\}\)", workspace), (
        "the offer must be set from the server's own session, not from storage"
    )


def test_authorized_state_is_read_from_the_substrate_not_local_state():
    """The gates must ask the substrate whether an authorization exists.

    Measured defect in this slice's own first cut: `canAttempt`/`canAuthorize`
    were keyed off the local `authorization` object. A resumed session carries
    `authorization_ref` while that object is empty, so step 3 would have
    *succeeded* and the surface would have reported "BOUNDARY NOT ENFORCED" —
    a false alarm about a gate that held, which is worse than a missed check
    because it destroys the operator's trust in the one signal that matters.
    """
    workspace = _read(WORKSPACE)
    assert "sessionAuthorized" in workspace
    assert "session?.authorization_ref" in workspace, (
        "the authorization test must consult the server-reported reference"
    )
    assert re.search(r"const canAttempt = Boolean\(session\) && targetList\.length > 0 && !sessionAuthorized", workspace)
    assert re.search(r"const canAuthorize = Boolean\(session\) && targetList\.length > 0 && !sessionAuthorized", workspace)
    assert re.search(r"const canExecute = Boolean\(session\) && sessionAuthorized && executableState && targetList\.length > 0", workspace)
    # The bare-object form must be gone.
    assert not re.search(r"const canExecute = Boolean\(session && authorization\)", workspace), (
        "gating on the local object reintroduces the false BOUNDARY NOT ENFORCED alarm"
    )


def test_resume_is_scoped_per_operator():
    """One operator's stored session id must not be offered to another."""
    contract = _read(CONTRACT)
    assert "resumeKey(uid)" in contract or "`${RESUME_KEY}:${uid}`" in contract, (
        "the stored id must be namespaced by uid"
    )
    workspace = _read(WORKSPACE)
    assert "uid" in workspace
    assert "recallMissionSession(uid)" in workspace
    assert "rememberMissionSession(uid" in workspace


def test_negative_control_resume_detector_flags_a_reconstructed_authorization():
    """Negative control: the detector must bite on the defect it claims to.

    The defect is a resume handler that sets an authorization object it cannot
    have read. Fed that shape the detector must report it; fed the repaired
    shape it must not. A guard silent on both is not a guard.
    """
    broken = (
        "const onResume = useCallback(async () => {\n"
        "  const view = await getSessionView(resumable);\n"
        "  setSession(view.session);\n"
        "  setAuthorization({ authorization_id: view.session.authorization_ref,\n"
        "    originated_by: 'human', operations_allowed: ['read'], duration_minutes: 60 });\n"
        "}, [resumable]);\n"
    )
    assert _resume_reconstructs_authorization(broken) is True, (
        "the detector must flag a reconstructed authorization"
    )

    repaired = (
        "const onResume = useCallback(async () => {\n"
        "  const view = await getSessionView(resumable);\n"
        "  setSession(view.session);\n"
        "  setBackendEvents(view.events ?? []);\n"
        "}, [resumable]);\n"
    )
    assert _resume_reconstructs_authorization(repaired) is False, (
        "the detector must accept a resume that only re-reads"
    )

    # And the live file must be in the accepted state.
    assert _resume_reconstructs_authorization(_read(WORKSPACE)) is False


def _resume_handler_body(source: str) -> str | None:
    """The body of the `onResume` callback, or ``None``."""
    match = re.search(r"const onResume = useCallback\(", source)
    if match is None:
        return None
    brace = source.find("{", match.end())
    if brace == -1:
        return None
    return _function_body(source, brace)


def _resume_effect_body(source: str) -> str | None:
    """Find the mount effect that confirms a retained session.

    MissionWorkspace also has an execute-polling effect. Select by the
    resume-specific reads rather than assuming the resume effect is first.
    """
    for match in re.finditer(r"useEffect\(\(\) => \{", source):
        brace = source.find("{", match.end() - 1)
        if brace == -1:
            continue
        body = _function_body(source, brace)
        if body is None:
            continue
        if "recallMissionSession(uid)" in body and "getSessionView(retained.session_id)" in body:
            return body
    return None


def _resume_reconstructs_authorization(source: str) -> bool:
    """True when a resume handler sets an authorization it cannot have read.

    The defect is a *shape*: a resume path that writes an authorization object
    while no served route returns one. Matching the handler name alone would
    pass any rename; this judges what the handler does.
    """
    body = _resume_handler_body(source)
    if body is None:
        return False
    return re.search(r"setAuthorization\s*\(", body) is not None


def test_resumed_review_boundary_does_not_offer_reexecution():
    """A resumed READY_FOR_REVIEW session must expose review, not a false execute affordance."""
    workspace = _read(WORKSPACE)
    assert 'const executableState = session?.state === "AUTHORIZED" || session?.state === "QUEUED";' in workspace
    assert 'session.state === "READY_FOR_REVIEW"' in workspace
    assert 'data-testid="mission-next-decision"' in workspace
    assert "cannot execute again" in workspace


def test_scope_preview_is_truthful_and_locks_persisted_intent():
    """The operator can inspect the exact draft scope, and persisted intent cannot drift."""
    workspace = _read(WORKSPACE)
    contract = _read(CONTRACT)
    assert 'data-testid="mission-scope-preview"' in workspace
    assert "LOCAL DRAFT · NOT PERSISTED" in workspace
    assert "not a backend-generated plan or evidence" in workspace
    assert 'const canCreateSession = Boolean(agentId) && objective.trim().length > 0 && targetList.length > 0 && !session && !busy;' in workspace
    assert workspace.count("disabled={Boolean(session) || Boolean(run) || busy}") >= 2
    assert "requires_write: false" in contract
    assert 'kind: "read"' in contract


def _ts_function(source: str, name: str) -> str:
    marker = f"export function {name}"
    start = source.find(marker)
    assert start != -1, name
    nxt = source.find("\nexport ", start + len(marker))
    return source[start:] if nxt == -1 else source[start:nxt]


def test_bounded_test_uses_the_execute_route_and_does_not_send_a_command():
    """A test run is one operation on the existing execute route.

    The client may name a selector. It must not choose the process, open a new
    endpoint, or hand the operation to the model loop.
    """
    contract = _read(CONTRACT)
    body = _ts_function(contract, "executeBoundedTest")
    assert 'sessionAction(sessionId, "execute")' in body
    assert 'kind: "test"' in body
    assert "requires_write: false" in body
    assert "argv" not in body
    assert "run-agent" not in body
    assert "localTestSelectorRefusal" in contract
    assert "must not start with '-'" in contract

    panel = _read(CONSOLE / "components" / "lab" / "LabBoundedTest.tsx")
    workspace = _read(WORKSPACE)
    assert "executeBoundedTest" in panel
    assert "dispatchWorker" not in panel
    assert 'data-testid="mission-test-panel"' in panel
    assert "not an independent verification" in panel
    assert "UNAVAILABLE" in panel
    assert "does not send a command" in panel
    assert "LIVE" not in panel
    assert "VERIFIED" not in panel
    assert "ACCEPTED" not in panel
    mount = re.search(r"<LabBoundedTest[\s\S]*?/>", workspace)
    assert mount, "the mission workspace must mount the bounded test panel"
    assert "busy" not in mount.group(0), "a test request must not take the workspace busy lock"
    assert "sessionState={session.state}" in mount.group(0)
    assert "namedOperations={null}" in mount.group(0), (
        "the client must not reconstruct authorization terms the server does not return"
    )
    assert "activeSessionIdRef.current === session.session_id" in mount.group(0)
    assert "refreshView(session.session_id)" in mount.group(0)


def test_resume_restores_server_intent_and_scoped_local_target_hint():
    """Resume re-reads authoritative intent and never invents unavailable targets."""
    contract = _read(CONTRACT)
    workspace = _read(WORKSPACE)
    assert "interface MissionSessionHint" in contract
    assert "JSON.stringify(hint)" in contract
    assert "candidate.session_id" in contract
    assert "return { session_id: stored }" in contract  # legacy id-only hint
    assert "getSessionView(retained.session_id)" in workspace
    assert "setObjective(view.session.objective)" in workspace
    assert 'resumable.targets.join(", ")' in workspace
    assert 'setTargets("")' in workspace
    assert "resumeScopeKnown === false" in workspace
    assert "const canExecute = Boolean(session) && sessionAuthorized && executableState && targetList.length > 0 && !run && !busy;" in workspace

def test_resume_restores_server_confirmed_agent_context():
    """A resumed mission must not keep showing the pre-session 'deploy agent' decision."""
    workspace = _read(WORKSPACE)
    body = _resume_handler_body(workspace)
    assert body is not None
    assert "setAgentId(view.session.agent_id)" in body

def test_engineering_lab_leads_with_mission_control_and_discloses_diagnostics():
    """Mission Control is primary; existing technical surfaces remain reachable on demand."""
    page = _read(PAGE)
    workspace = _read(WORKSPACE)
    mount = _mission_mount(page)
    assert mount is not None, "Mission Control must be mounted"
    mission_at = mount.start()
    details_at = page.index("<details", mission_at)
    details_end = page.index("</details>", details_at)
    diagnostics = page[details_at:details_end]

    assert mission_at < details_at
    assert 'data-testid="lab-engineering-details"' in diagnostics
    assert "Engineering evidence &amp; diagnostics" in diagnostics
    assert 'subtitle="Plan and run bounded engineering work' in page
    assert "Mission Control" in workspace
    for surface in (
        "Lab overview",
        "<LabOperationalSurfaces",
        "<ExecutionLoop",
        "<LabAuthorityReadings",
        "<LabSessionList",
        "<LabArtifactCanvas",
        "<LabAgentRegistry",
        "<LabModelGateway",
        "<LabAutomationGrammar",
        "<LabCapabilityDisclosure />",
    ):
        assert surface in diagnostics, f"{surface} must remain reachable in the disclosure"

def test_mission_control_reads_server_evidence_and_artifacts_with_truthful_states():
    """Evidence is rendered from the session-view response, never fabricated locally."""
    workspace = _read(WORKSPACE)
    contract = _read(CONTRACT)

    assert "interface LabSessionView" in contract
    assert "evidence?: LabEvidenceRecord[]" in contract
    assert "artifacts?: LabArtifactRecord[]" in contract
    assert "Array.isArray(view.evidence)" in workspace
    assert "Array.isArray(view.artifacts)" in workspace
    assert "The session view did not return both evidence and artifact collections." in workspace
    assert "The session view omitted one or more evidence collections; only returned records are shown." in workspace
    assert 'data-testid="mission-recorded-evidence"' in workspace
    for state in ('"LOADING"', '"LIVE"', '"EMPTY"', '"UNAVAILABLE"', '"FAILED"'):
        assert state in workspace
    assert 'recordText(record, "evidence_id"' in workspace
    assert 'recordText(artifact, "artifact_id"' in workspace
    assert 'recordJson(record, "provenance"' in workspace
    assert 'recordJson(artifact, "content"' in workspace
    assert "No local substitute is shown." in workspace



def test_session_creation_persists_current_scope_hint():
    """The persisted resume hint must capture the current targets, not a stale callback closure."""
    workspace = _read(WORKSPACE)
    target_start = workspace.index("const targetList = useMemo(")
    target_end = workspace.index(";", target_start)
    target_block = workspace[target_start:target_end + 1]
    assert "targets" in target_block and "[targets]" in target_block, (
        "the parsed target list must be memoized against the editable target input"
    )

    callback_start = workspace.index("const onCreateSession = useCallback")
    callback_end = workspace.index("const onExecuteUnauthorized", callback_start)
    callback = workspace[callback_start:callback_end]
    assert "rememberMissionSession(uid, created.session_id, created.objective || objective, targetList);" in callback, (
        "session creation must persist the current parsed target list"
    )
    # The dependency array is asserted by *membership*, not by exact literal: the
    # contract is that these dependencies are tracked, and the callback has since
    # gained the shared project-context dependencies (canBindProject, workspaceRef,
    # activeProjectId) that bind a session to a project. Pinning the whole array
    # would fail on any legitimate addition while catching no real defect.
    deps_start = callback.index("}, [", callback.index("rememberMissionSession("))
    deps_end = callback.index("]);", deps_start)
    deps = callback[deps_start:deps_end]
    for required in ("agentId", "objective", "note", "uid", "targetList", "refreshView"):
        assert required in deps, (
            f"session creation must track the {required} dependency"
        )



def test_worker_dispatch_distinguishes_gateway_catalog_states():
    """An empty provider catalog is EMPTY, not an endless loading indicator."""
    dispatch = _read(DISPATCH)

    assert 'type GatewayPanelState = "LOADING" | "LIVE" | "EMPTY" | "UNAVAILABLE" | "FAILED";' in dispatch
    assert 'setGatewayState(providers.length > 0 ? "LIVE" : "EMPTY");' in dispatch
    assert 'setGatewayState("UNAVAILABLE");' in dispatch
    assert 'setGatewayState(classifyGatewayFailure(err));' in dispatch
    assert 'gatewayState === "LOADING"' in dispatch
    assert 'gatewayState === "EMPTY"' in dispatch
    assert 'gatewayState === "UNAVAILABLE"' in dispatch
    assert 'gatewayState === "FAILED"' in dispatch
    assert 'data-state="LIVE"' in dispatch
    assert "The gateway returned an empty provider catalog." in dispatch
    assert "The gateway response did not include a provider catalog." in dispatch
    assert 'catalog.length === 0 ? (' not in dispatch, (
        "an empty catalog must not be rendered as a still-loading gateway read"
    )


def test_worker_dispatch_reconciles_canonical_session_view_after_settlement():
    """A dispatch result must be reconciled with the canonical session read.

    The dispatch panel owns its immediate response, but Mission Control owns
    session state, run summary, events, evidence and artifacts. After the
    worker request settles, the parent must re-read that canonical view rather
    than leave the rest of the workspace showing the pre-dispatch snapshot.
    """
    dispatch = _read(DISPATCH)
    workspace = _read(WORKSPACE)

    assert "onSettled: () => Promise<void>" in dispatch
    assert "await onSettled();" in dispatch
    dispatch_mount = re.search(r"<LabWorkerDispatch\b[\s\S]*?/>", workspace)
    assert dispatch_mount
    assert "activeSessionIdRef.current === session.session_id" in dispatch_mount.group(0)
    assert "refreshView(session.session_id)" in dispatch_mount.group(0)

    refresh_start = workspace.index("const refreshView = useCallback")
    refresh_end = workspace.index("}, [applySessionView]);", refresh_start)
    refresh = workspace[refresh_start:refresh_end]
    assert "const view = await getSessionView(sessionId);" in refresh
    assert "if (view.session && Array.isArray(view.runs))" in refresh
    assert "setRun(last);" in refresh


def test_engineering_lab_capability_disclosure_matches_wired_mission_controls():
    """The diagnostic notice must not describe already-mounted controls as unwired."""
    page = _read(PAGE)
    workspace = _read(WORKSPACE)
    dispatch = _read(DISPATCH)
    contract = _read(CONTRACT)
    disclosure = _read(CONSOLE / "components" / "lab" / "LabCapabilityDisclosure.tsx")

    assert "<LabCapabilityDisclosure />" in page
    assert "<LabWorkerDispatch" in workspace
    assert "<LabBoundedTest" in workspace
    assert "dispatchWorker" in dispatch
    assert "executeBoundedTest" in contract
    assert "selector-only bounded test" in disclosure
    assert "run-agent dispatch" in disclosure
    assert (
        "Not wired here: session transition, repository mutation, merge, and production deployment."
        in disclosure
    )


def test_session_state_labels_match_the_canonical_checkpoint_vocabulary():
    """The UI may not invent session states or omit the human-accepted terminal."""
    canonical = _read(REPO / "lab" / "engineering_lab" / "contracts.py")
    contract = _read(CONTRACT)
    workspace = _read(WORKSPACE)

    canonical_block = canonical.split(
        "CHECKPOINT_STATES: tuple[str, ...] = (", 1
    )[1].split(")", 1)[0]
    canonical_states = set(re.findall(r'^\s+"([A-Z_]+)",$', canonical_block, re.M))

    meaning_block = contract.split(
        "export const SESSION_STATE_MEANING: Record<string, string> = {", 1
    )[1].split("};", 1)[0]
    ui_states = set(re.findall(r"^\s{2}([A-Z_]+):", meaning_block, re.M))

    assert ui_states <= canonical_states
    assert "COMPLETED" in ui_states
    assert "VERIFIED" not in ui_states
    assert 'state === "AUTHORIZED" || state === "COMPLETED"' in workspace
    assert 'state === "VERIFIED"' not in workspace



def test_active_mission_workspace_mounts_traceable_review_from_the_canonical_session_view():
    """The active mission must expose the existing run/evidence trace, not only the
    historical read-only session list hidden under diagnostics.

    The trace is available only from a complete server-returned session view.
    Missing/malformed collections remain UNAVAILABLE; an empty view is distinct
    from a failed or unavailable read. The component is a pure projection and
    adds no request, endpoint, store, or authority path.
    """
    workspace = _read(WORKSPACE)
    contract = _read(CONTRACT)

    assert 'import { LabRunTrace } from "./LabRunTrace";' in workspace
    assert 'import type { LabArtifactRecord, LabEvidenceRecord } from "./labRunTrace";' in workspace
    assert 'const [traceView, setTraceView] = useState<LabSessionView | null>(null);' in workspace
    assert 'const [traceState, setTraceState] = useState<EvidencePanelState>("IDLE");' in workspace
    assert "runs?: LabRunRecord[];" in contract
    assert "evidence?: LabEvidenceRecord[];" in contract
    assert "artifacts?: LabArtifactRecord[];" in contract

    apply_start = workspace.index("const applySessionView")
    refresh_start = workspace.index("const refreshView", apply_start)
    apply = workspace[apply_start:refresh_start]
    for collection in ("runs", "events", "evidence", "artifacts"):
        assert f"Array.isArray(view.{collection})" in apply
    for identifier in ("run_id", "event_id", "evidence_id", "artifact_id"):
        assert f"record.{identifier}" in apply
    assert "setTraceView(completeView)" in apply
    assert 'setTraceState("UNAVAILABLE")' in apply
    assert 'setTraceState(hasTraceRecords ? "LIVE" : "EMPTY")' in apply

    refresh_end = workspace.index("useEffect(", refresh_start)
    refresh = workspace[refresh_start:refresh_end]
    assert 'setTraceState("LOADING")' in refresh
    assert "getSessionView(sessionId)" in refresh
    assert "applySessionView(view)" in refresh

    poll_start = workspace.index("While an execute HTTP request")
    poll_end = workspace.index("const onResume", poll_start)
    assert "applySessionView(view)" in workspace[poll_start:poll_end]

    assert '<LabRunTrace view={traceView} />' in workspace
    assert 'data-testid="mission-trace-review"' in workspace
    assert "Run-to-evidence trace unavailable" in workspace
    assert "Loading runs, work events, evidence and artifacts" in workspace
    assert "Run-to-evidence trace read failed" in workspace
    assert "apiRequest(" not in workspace

def test_operation_panels_are_scoped_to_the_active_mission():
    """A result from one session must not appear under another mission.

    The panel instances are keyed by canonical session id, and late settlement
    from an unmounted panel may refresh only the session that is still active.
    Every session update also synchronizes the ref used by that guard.
    """
    workspace = _read(WORKSPACE)

    assert "const activeSessionIdRef = useRef<string | null>(null);" in workspace
    setter_start = workspace.index("const setActiveSession = useCallback(")
    setter_end = workspace.index("}, []);", setter_start) + len("}, []);")
    setter = workspace[setter_start:setter_end]
    assert "const nextSessionId = next?.session_id ?? null;" in setter
    assert "activeSessionIdRef.current = nextSessionId;" in setter
    assert "setSession(next);" in setter
    assert len(re.findall(r"\bsetSession\(", workspace)) == 1, (
        "all session changes must pass through the ref-synchronizing setter"
    )

    for component in ("LabWorkerDispatch", "LabBoundedTest"):
        mount = re.search(rf"<{component}\b[\s\S]*?/>", workspace)
        assert mount, f"{component} must remain mounted in Mission Control"
        assert "key={session.session_id}" in mount.group(0), (
            f"{component} local results must reset when the active session changes"
        )
        assert "activeSessionIdRef.current === session.session_id" in mount.group(0), (
            f"{component} late settlement must not refresh a superseded session"
        )


def test_session_view_reads_cannot_reselect_a_superseded_mission():
    """Refresh and execute-poll responses must remain bound to their originating session.

    Reset is available while a manual evidence refresh is in flight. Without a
    session-generation check, that late GET can repopulate the cleared workspace
    with the old session. The poll path has the same response-after-switch risk.
    """
    workspace = _read(WORKSPACE)

    assert "const activeSessionGenerationRef = useRef(0);" in workspace

    setter_start = workspace.index("const setActiveSession = useCallback(")
    setter_end = workspace.index("}, []);", setter_start) + len("}, []);")
    setter = workspace[setter_start:setter_end]
    assert "const nextSessionId = next?.session_id ?? null;" in setter
    assert "if (activeSessionIdRef.current !== nextSessionId)" in setter
    assert "activeSessionGenerationRef.current += 1;" in setter
    assert "activeSessionIdRef.current = nextSessionId;" in setter

    refresh_start = workspace.index("const refreshView = useCallback")
    refresh_end = workspace.index("}, [applySessionView]);", refresh_start)
    refresh = workspace[refresh_start:refresh_end]
    assert "if (activeSessionIdRef.current !== sessionId) return;" in refresh
    assert "const sessionGeneration = activeSessionGenerationRef.current;" in refresh
    assert "const isCurrentSessionRead = () =>" in refresh
    assert "activeSessionIdRef.current === sessionId" in refresh
    assert "activeSessionGenerationRef.current === sessionGeneration" in refresh
    fetch_at = refresh.index("const view = await getSessionView(sessionId);")
    apply_at = refresh.index("applySessionView(view);", fetch_at)
    guard_at = refresh.index("if (!isCurrentSessionRead()) return;", fetch_at)
    assert fetch_at < guard_at < apply_at, "a stale response must be rejected before applying the session view"
    catch_at = refresh.index("} catch (e) {")
    catch = refresh[catch_at:]
    assert "if (!isCurrentSessionRead()) return;" in catch
    assert catch.index("if (!isCurrentSessionRead()) return;") < catch.index(
        "setEvidenceState(classifyEvidenceFailure(e));"
    ), "a stale failure must not overwrite the new session's state"

    # Negative control: remove the post-fetch guard from the real refresh shape.
    broken_refresh = refresh.replace("if (!isCurrentSessionRead()) return;", "", 1)
    broken_fetch = broken_refresh.index("const view = await getSessionView(sessionId);")
    broken_apply = broken_refresh.index("applySessionView(view);", broken_fetch)
    broken_guard = broken_refresh.find("if (!isCurrentSessionRead()) return;", broken_fetch)
    assert not (broken_fetch < broken_guard < broken_apply), (
        "the negative control must detect a refresh that applies a stale response"
    )

    poll_start = workspace.index("While an execute HTTP request")
    poll_end = workspace.index("const onResume", poll_start)
    poll = workspace[poll_start:poll_end]
    assert "const sessionGeneration = activeSessionGenerationRef.current;" in poll
    assert "activeSessionIdRef.current === sessionId" in poll
    assert "activeSessionGenerationRef.current === sessionGeneration" in poll
    assert (
        "if (cancelled || executePollGeneration.current !== generation || !isCurrentSessionRead()) return;"
        in poll
    )
    poll_fetch = poll.index("const view = await getSessionView(sessionId);")
    poll_apply = poll.index("applySessionView(view);", poll_fetch)
    poll_guard_text = "if (cancelled || executePollGeneration.current !== generation || !isCurrentSessionRead()) return;"
    poll_guard = poll.index(poll_guard_text, poll_fetch)
    assert poll_fetch < poll_guard < poll_apply

    broken_poll = (
        poll[:poll_guard]
        + poll[poll_guard:].replace(
            poll_guard_text,
            "if (cancelled || executePollGeneration.current !== generation) return;",
            1,
        )
    )
    assert poll_guard_text not in broken_poll[poll_fetch:poll_apply], (
        "the negative control must detect a poll without its post-fetch active-session guard"
    )


def test_mission_control_does_not_mislabel_authorization_as_approval():
    """The Lab session route records authorization, not an approval-ledger decision."""
    workspace = _read(WORKSPACE)
    routes = _read(LAB_ROUTES)

    assert "4 · Record human authorization" in workspace
    assert "4 · Record human approval" not in workspace
    assert '"/engineering/sessions/{session_id}/authorize"' in routes
    assert "runtime.record_authorization(" in routes


# -- bounded views must disclose their own truncation --------------------------


def _silent_clips(source: str) -> list[str]:
    """Return every bounded render in *source* that does not disclose its bound.

    A `slice(0, N)` on a string that reaches the reader is a silent cap: the
    reader sees a complete-looking value that is actually a prefix. The Lab's
    own convention is the opposite — `LabRepositoryContext` says "Showing the
    first N entries; the observation is capped at M", and `renderClip` appends
    "… truncated in this view; the server record is authoritative". A literal
    slice in a component bypasses that convention.

    Date formatting is not content: `toISOString().slice(0, 19)` trims a fixed
    ISO shape and hides nothing, so those lines are excluded. Pure source
    detector, so the controls below can feed it the pre-repair shape.
    """
    return [
        line.strip()
        for line in source.splitlines()
        if re.search(r"\.slice\(\s*0\s*,", line)
        and "toISOString" not in line
        and "clipForDisplay" not in line
    ]


def test_bounded_views_disclose_truncation():
    """No lane-4 surface caps a reader-visible string without saying so."""
    for path in (WORKSPACE, DISPATCH):
        source = _read(path)
        assert _silent_clips(source) == [], (
            f"{path.name} truncates a reader-visible string without disclosing it: "
            f"{_silent_clips(source)}"
        )


def _disclosure_bindings(source: str) -> dict[str, bool]:
    """Where the disclosure text actually lives in ``renderClip``.

    A bare ``"truncated in this view" in source`` is satisfied by the module
    *docstring*, which quotes the same sentence. Measured: replacing the real
    ``VIEW_CLIP_NOTICE`` constant with ``"CLIPPED"`` left the suite at 33 passed,
    so the assertion was pinned to prose rather than to the value the helper
    emits. The predicate below takes its domain as an argument so a control can
    feed it a defective module without touching the live tree.
    """
    declared = re.search(
        r'export const VIEW_CLIP_NOTICE\s*=\s*"([^"]*)"', source
    )
    return {
        "declared": bool(declared) and "truncated in this view" in declared.group(1),
        # The helper must *interpolate* the constant; a declaration nothing
        # reads is not a disclosure.
        "emitted": bool(
            re.search(r"\$\{VIEW_CLIP_NOTICE\}", source)
        ),
    }


def test_the_clip_helper_is_the_single_source_of_the_disclosure():
    """The disclosure text lives once, in `renderClip`, and is imported."""
    clip_source = _read(CONSOLE / "components" / "lab" / "renderClip.ts")
    assert "export function clipForDisplay" in clip_source
    bindings = _disclosure_bindings(clip_source)
    assert bindings["declared"], (
        "VIEW_CLIP_NOTICE must be declared with the disclosure text; a docstring "
        "mention is not the value the helper emits"
    )
    assert bindings["emitted"], "clipForDisplay must interpolate VIEW_CLIP_NOTICE"
    assert "import { clipForDisplay }" in _read(WORKSPACE)
    assert "import { clipForDisplay }" in _read(DISPATCH)
    # The bounded-test surface reuses the same helper rather than re-stating it.
    bounded = _read(CONSOLE / "components" / "lab" / "LabBoundedTest.tsx")
    assert "return clipForDisplay(value, limit);" in bounded


def test_negative_control_the_disclosure_binding_detects_a_neutered_constant():
    """The binding must flag the exact defect it was written for.

    Measured at head `75455e6`: replacing line 15's ``VIEW_CLIP_NOTICE`` value
    with ``"CLIPPED"`` — while the docstring on line 6 still quotes the sentence —
    left ``test_the_clip_helper_is_the_single_source_of_the_disclosure`` passing.
    Fed that module the predicate must report it.
    """
    real = _read(CONSOLE / "components" / "lab" / "renderClip.ts")
    neutered = re.sub(
        r'(export const VIEW_CLIP_NOTICE\s*=\s*)"[^"]*"', r'\1"CLIPPED"', real
    )
    assert neutered != real, "the control must actually change the constant"
    # The prose survives the neutering, so a substring check would still pass.
    assert "truncated in this view" in neutered
    assert _disclosure_bindings(neutered)["declared"] is False

    silent = real.replace("${VIEW_CLIP_NOTICE}", "")
    assert _disclosure_bindings(silent)["emitted"] is False

    # ...and it stays silent on the real module, so it cannot report always.
    assert _disclosure_bindings(real) == {"declared": True, "emitted": True}


def test_negative_control_detector_flags_a_silent_cap():
    """The detector must flag the exact pre-repair shape it removes.

    Measured at `main` `f9bd8da9`: `MissionWorkspace` rendered a run observation
    as `(o.content ?? "").slice(0, 4000)` and `LabWorkerDispatch` rendered a
    model turn as `(turn.text ?? "").slice(0, 2000)` — both complete-looking,
    neither stating the bound. Fed those shapes the detector must report them.
    """
    pre_repair_workspace = (
        '                      {(o.content ?? "").slice(0, 4000) || "— empty —"}'
    )
    pre_repair_dispatch = '                    {(turn.text ?? "").slice(0, 2000) || "—"}'
    assert _silent_clips(pre_repair_workspace), (
        "the detector must flag the pre-repair observation render"
    )
    assert _silent_clips(pre_repair_dispatch), (
        "the detector must flag the pre-repair model-turn render"
    )
    # ...and it must stay silent on the repaired form, so it cannot be a
    # detector that reports unconditionally.
    repaired = '                      {o.content ? clipForDisplay(o.content) : "— empty —"}'
    assert _silent_clips(repaired) == []
