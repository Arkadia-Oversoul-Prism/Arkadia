"""
Test-session isolation for the Knowledge OS runtime state.
=========================================================
Root-level pytest configuration for the repository.

Several test modules redirect `ARKADIA_DB_PATH` to a private tempdir at *import*
time, but `knowledge.vault` resolves `VAULT_ROOT = Path("vault")` relative to the
process cwd. A bare `pytest tests/` therefore writes real note files into the
repository's tracked-adjacent `vault/` tree — including synthetic
private-boundary canary material. `vault/` is not gitignored (only `*.db` is),
so those files are stageable by any routine `git add -A`, and an unattended
commit can fold synthetic private-vault material into canon.

This fixture closes that gap once, for every test module, without editing the
modules that already sandbox themselves.

The same shape of gap exists for the canonical SolSpire store. Thirteen modules
(`solspire/*.py`, `weaver/enterprise_orchestration.py`,
`lab/engineering_lab/store.py`) each snapshot

    _DB_PATH = os.environ.get("SOLSPIRE_PROJECTS_DB") or os.path.join(
        os.environ.get("SOLSPIRE_DATA_DIR", "data"), "solspire_projects.db"
    )

at *import* time. A test that patches only the two or three copies it happens to
import therefore leaves the rest writing to the repository's real
`data/solspire_projects.db` — a silent leak, because those tests still pass.
`test_eden_solspire_01_instantiation.py` and `test_enterprise_onboarding.py`
were both leaking this way. Patching thirteen module constants per test would be
permanently fragile: a fourteenth module added later reopens the hole. Rebinding
every copy once, at session scope, closes the class rather than the instances.
"""
from __future__ import annotations

import os
import sys
import tempfile

import pytest

_SESSION_STATE = tempfile.mkdtemp(prefix="arkadia_pytest_session_")


@pytest.fixture(scope="session", autouse=True)
def _sandbox_knowledge_runtime():
    """Redirect all Knowledge OS runtime state to a throwaway directory.

    Applied at session scope, before any test module is collected or imported,
    so that a module-level `os.environ["ARKADIA_DB_PATH"] = ...` (the existing
    convention in `tests/test_isolation.py` et al.) still takes precedence.
    """
    os.environ.setdefault("ARKADIA_DB_PATH", os.path.join(_SESSION_STATE, "knowledge.db"))

    import knowledge
    from knowledge import db as _db
    from knowledge import vault as _vault

    # `knowledge.db` snapshots the env var into a module constant at import time,
    # and `knowledge` re-exports that same constant object.
    _db._DB_PATH = _db.Path(os.environ["ARKADIA_DB_PATH"])
    knowledge._DB_PATH = _db._DB_PATH

    vault_root = _vault.Path(os.path.join(_SESSION_STATE, "vault"))
    _vault.VAULT_ROOT = vault_root
    knowledge.VAULT_ROOT = vault_root
    yield


@pytest.fixture(scope="session", autouse=True)
def _sandbox_solspire_store():
    """Point every module-level copy of the canonical store path at a throwaway DB.

    Rebinds the imported module constants directly rather than relying on the env
    var: the constants were already snapshotted at import time by the time this
    runs. Modules imported later inherit `SOLSPIRE_PROJECTS_DB` from the
    environment, so both the already-imported and not-yet-imported cases are
    covered.
    """
    db_path = os.path.join(_SESSION_STATE, "solspire_projects.db")
    # Forced, not setdefault: a later import must agree with the rebinds below.
    os.environ["SOLSPIRE_PROJECTS_DB"] = db_path

    for module in list(sys.modules.values()):
        if module is None:
            continue
        current = getattr(module, "_DB_PATH", None)
        if isinstance(current, str) and os.path.basename(current) == "solspire_projects.db":
            module._DB_PATH = db_path

    yield


@pytest.fixture(scope="session", autouse=True)
def _sandbox_canonical_database_url():
    """Remove DATABASE_URL so no test can write to a real PostgreSQL database.

    `lab/engineering_lab/store.py` and the SolSpire corpus both select
    PostgreSQL whenever DATABASE_URL is set. A developer shell, container or CI
    runner that happens to carry one — including another application's
    DATABASE_URL — would otherwise have the suite materialize Lab schema and
    write governed records into that database. Tests that need PostgreSQL set
    DATABASE_URL explicitly via monkeypatch; the disposable-database contract
    tests read ARKADIA_TEST_DATABASE_URL.
    """
    os.environ.pop("DATABASE_URL", None)
    yield


@pytest.fixture(scope="session", autouse=True)
def _sandbox_economic_seams_store():
    """Point the economic seam engine's store at a throwaway DB.

    `economic_seams/engine.py` snapshots

        DB_PATH = os.environ.get("ECONOMIC_SEAMS_DB") or os.path.join(
            os.environ.get("SOLSPIRE_DATA_DIR", "data"), "economic_seams.db"
        )

    at *import* time, so it inherited `data/` rather than a sandbox. A session that
    reached it left a SQLite rollback journal in the repository, and a `git add -A`
    folded 357 KB of it into lane commit `0bb4a18`. The env var is forced before
    the rebind so a later import agrees with it, mirroring the SolSpire fixture.
    """
    db_path = os.path.join(_SESSION_STATE, "economic_seams.db")
    os.environ["ECONOMIC_SEAMS_DB"] = db_path

    for module in list(sys.modules.values()):
        if module is None:
            continue
        current = getattr(module, "DB_PATH", None)
        if isinstance(current, str) and os.path.basename(current) == "economic_seams.db":
            module.DB_PATH = db_path

    yield


@pytest.fixture(scope="session", autouse=True)
def _sandbox_engineering_lab_events():
    """Point the Engineering Lab event log at a throwaway directory.

    `lab/engineering_lab/events.py` snapshots

        _DEFAULT_LOG = os.path.join(
            os.environ.get("ENGINEERING_LAB_DATA_DIR", "data/engineering_lab"),
            "agent_events.jsonl",
        )

    at *import* time, and several test modules call
    ``monkeypatch.setenv("ENGINEERING_LAB_DATA_DIR", ...)`` afterwards, which cannot
    reach an already-snapshotted constant. A default ``get_event_stream()`` therefore
    appended to the repository's ``data/engineering_lab/agent_events.jsonl``: a full
    suite left an untracked runtime log that ``.gitignore`` did not cover. The env var
    is forced before the rebind so a later import agrees with it, mirroring the
    SolSpire and economic-seam fixtures.
    """
    data_dir = os.path.join(_SESSION_STATE, "engineering_lab")
    log_path = os.path.join(data_dir, "agent_events.jsonl")
    os.environ["ENGINEERING_LAB_DATA_DIR"] = data_dir

    for module in list(sys.modules.values()):
        if module is None:
            continue
        current = getattr(module, "_DEFAULT_LOG", None)
        if isinstance(current, str) and os.path.basename(current) == "agent_events.jsonl":
            module._DEFAULT_LOG = log_path

    yield


@pytest.fixture()
def human_authorization(tmp_path_factory, monkeypatch):
    """An isolated enterprise store plus a helper that records a human decision.

    D1: a PassSpec *references* a human-originated authorization; it never is
    one. ``grant(spec)`` records a real ``HumanAuthorityEvent`` -> ``Authorization``
    pair (the canonical chain) and stamps the reference onto the spec. Pass
    ``origin=`` to record a non-human origin, ``scope_override=`` to build an
    authorization that does not match the spec, or ``checkout_ref=`` to bind a
    checkout that has no resolvable origin (a local fixture repo).
    """
    import weaver.enterprise_orchestration as mod
    from weaver.execution_authorization import build_engineering_scope

    # A sibling directory, not tmp_path: the store must not dirty a test repo
    # that K15 requires to have a clean working tree.
    db_dir = tmp_path_factory.mktemp("authorization")
    monkeypatch.setattr(mod, "_DB_PATH", str(db_dir / "orchestration.db"))
    store = mod.EnterpriseOrchestrationStore()

    def grant(
        spec,
        *,
        subject: str = "subject-1",
        project_ref: str = "proj-1",
        repository: str = "owner/name",
        session_ref: str = "sess-1",
        operations=None,
        origin: str = "human",
        expires_at: float | None = None,
        scope_override: dict | None = None,
        checkout_ref: str | None = None,
        stamp_identity: bool = True,
    ):
        proposal = store.proposal(
            subject=subject,
            enterprise_id="eng",
            objective=spec.objective,
            rationale="authorize governed execution",
            recommended_actions=[],
            required_authority="human",
            tool_selections=[],
        )
        event = store.authority_event(
            subject=subject,
            actor=subject,
            authority_context="workspace-1",
            action="AUTHORIZE",
            previous_state="PROPOSED",
            new_state="AUTHORIZED",
            origin=origin,
            authentication_context="firebase",
            correlation_id=proposal.correlation_id,
        )
        scope = scope_override if scope_override is not None else build_engineering_scope(
            spec,
            project_ref=project_ref,
            repository=repository,
            session_ref=session_ref,
            operations=operations,
            checkout_ref=checkout_ref,
        )
        authorization = store.authorize(
            subject=subject,
            proposal_id=proposal.id,
            authority_event_id=event.id,
            scope=scope,
            constraints={},
            expires_at=expires_at,
        )
        spec.authorization_ref = authorization.id
        spec.subject_ref = subject
        if stamp_identity:
            # D2: the spec must name what it will execute. Stamping here keeps the
            # positive controls about execution rather than about plumbing;
            # pass ``stamp_identity=False`` to build a deliberate discontinuity.
            spec.project_ref = project_ref
            spec.repository = repository
            spec.session_ref = session_ref
        return authorization

    return store, grant


@pytest.fixture(scope="session", autouse=True)
def _sandbox_session_checkpoints():
    """D10: session checkpoints belong to Arkadia's control plane, not a checkout.

    The suite must not write them into the repository's own `data/` either, so
    the canonical root is redirected for the whole session.
    """
    os.environ.setdefault(
        "ARKADIA_CHECKPOINT_ROOT", os.path.join(_SESSION_STATE, "weaver-checkpoints")
    )
    yield
