"""Repository hygiene — the canonical store's SQLite family must never be stageable.

`data/solspire_projects.db` is an untracked runtime database. It runs in WAL mode
(`PRAGMA journal_mode=WAL` in `solspire/workspace_manager.py` and
`solspire/eden_ops_02.py`), so SQLite materialises `-wal` and `-shm` siblings
alongside it. `.gitignore`'s `*.db` rule covers only the database file itself.

That asymmetry is a real hazard, not cosmetics: the sidecars appear the moment a
test session touches the canonical store, so `git add -A` in a hygiene pass would
stage them. These assertions pin the invariant rather than the literal pattern, so
the rule may be expressed in any equivalent form.

The last assertion is the load-bearing one. Ignoring the file hides the symptom;
the defect is that a module-level `_DB_PATH` snapshot points into the repository.
`conftest.py::_sandbox_solspire_store` rebinds those copies, and this test fails
if that fixture is ever removed.
"""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

CANONICAL_DB = "data/solspire_projects.db"

#: Every file SQLite may materialise for a WAL-mode database.
SQLITE_FAMILY = (CANONICAL_DB, f"{CANONICAL_DB}-wal", f"{CANONICAL_DB}-shm")

#: The economic seam engine's store, which resolves under the same
#: `SOLSPIRE_DATA_DIR` convention (`economic_seams/engine.py`) and therefore
#: materialises the same family.
ECONOMIC_SEAMS_DB = "data/economic_seams.db"

ECONOMIC_SEAMS_FAMILY = (
    ECONOMIC_SEAMS_DB,
    f"{ECONOMIC_SEAMS_DB}-journal",
    f"{ECONOMIC_SEAMS_DB}-wal",
    f"{ECONOMIC_SEAMS_DB}-shm",
)


def _is_ignored(path: str) -> bool:
    """Ask git itself, so the assertion tracks any equivalent ignore rule."""
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "-q", path],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    pytest.skip(f"git check-ignore unavailable: {result.stderr.strip()}")


@pytest.mark.parametrize("path", SQLITE_FAMILY)
def test_canonical_store_is_never_stageable(path: str) -> None:
    assert _is_ignored(path), (
        f"{path} is not ignored; a test session that touches the canonical store "
        f"would leave it stageable by `git add -A`"
    )


def test_canonical_store_is_not_tracked() -> None:
    """Ignoring is the guardrail; not being tracked is the actual invariant."""
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", CANONICAL_DB],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert tracked.returncode != 0, f"{CANONICAL_DB} is tracked and must not be"


def test_scratch_db_sidecars_remain_ignored() -> None:
    """Regression guard for the pre-existing `tests/_spine_test.db*` rule."""
    for path in ("tests/_spine_test.db", "tests/_spine_test.db-wal",
                 "tests/_spine_test.db-shm"):
        assert _is_ignored(path), f"{path} lost its ignore rule"


@pytest.mark.parametrize("path", ECONOMIC_SEAMS_FAMILY)
def test_economic_seams_store_is_never_stageable(path: str) -> None:
    """The engine's store family must be as unstageable as the canonical store's.

    `economic_seams/engine.py` resolves `DB_PATH` under `SOLSPIRE_DATA_DIR`, so a
    session that reaches it materialises the same SQLite family. A `git add -A`
    swept a 357 KB rollback journal into lane commit `0bb4a18`; this pins the
    family rather than the single literal that happened to be caught.
    """
    assert _is_ignored(path), (
        f"{path} is not ignored; a test session that reaches the economic seam "
        f"engine would leave it stageable by `git add -A`"
    )


def test_economic_seams_store_is_not_tracked() -> None:
    """Ignoring is the guardrail; not being tracked is the actual invariant."""
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", ECONOMIC_SEAMS_DB],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert tracked.returncode != 0, f"{ECONOMIC_SEAMS_DB} is tracked and must not be"


def test_economic_seams_ignore_is_scoped_to_the_store_family() -> None:
    """Negative control: the rule names the store, not the whole `data/` tree.

    Without this, the assertions above would still pass if a future edit ignored
    all of `data/`, which would also hide tracked review state a later session
    must be able to read.
    """
    assert not _is_ignored("data/__hygiene_control__.txt"), (
        "a non-store file under data/ is ignored; the rule is broader than the "
        "runtime database it is meant to cover"
    )


def test_attention_outbox_is_never_stageable() -> None:
    """The worker's attention outbox is runtime output, not review state.

    `weaver/engineering_worker.py::_record_attention` appends to
    `docs/control-plane/evidence/attention-events.jsonl` on every run, so the file
    materialises the moment a scheduler session or a local test session runs the
    worker — untracked and, without an ignore rule, stageable by `git add -A` in a
    hygiene pass. Its sibling per-run reports are already ignored; this pins the
    same invariant for the outbox.
    """
    assert _is_ignored("docs/control-plane/evidence/attention-events.jsonl"), (
        "docs/control-plane/evidence/attention-events.jsonl is not ignored; a worker "
        "run would leave it stageable by `git add -A`"
    )


def test_attention_outbox_control_is_not_ignored() -> None:
    """Negative control: the ignore is a rule for the outbox, not a blanket tree ignore.

    Without this, `test_attention_outbox_is_never_stageable` would still pass if a
    future edit ignored all of `docs/control-plane/evidence/`, which would also hide
    durable acceptance records the next scheduler wake must reconstruct from.
    """
    assert not _is_ignored("docs/control-plane/evidence/__hygiene_control__.txt"), (
        "a non-outbox file under the evidence tree is ignored; the ignore rule is "
        "broader than the runtime output it is meant to cover"
    )


def test_scheduler_session_result_is_never_stageable() -> None:
    """The scheduler's root-level run result is runtime output, not review state.

    `.github/workflows/arkadia-engineering-scheduler.yml` writes
    `engineering-session-result.json` to the repository root on every session — the
    same run that appends the attention outbox — and then uploads it as a build
    artifact. Untracked and, without an ignore rule, stageable by `git add -A` in a
    hygiene pass, which would commit a transient run result to main.
    """
    assert _is_ignored("engineering-session-result.json"), (
        "engineering-session-result.json is not ignored; a scheduler session or a "
        "local reproduction would leave it stageable by `git add -A`"
    )


def test_session_result_ignore_is_scoped_to_the_run_result() -> None:
    """Negative control: the rule names one runtime artifact, not every root file.

    The tracked root manifests (`railway.json`, `vercel.json`) are durable review
    state that a later session must be able to read. A blanket root-JSON ignore
    would satisfy the assertion above while hiding them.
    """
    for path in ("railway.json", "vercel.json"):
        assert not _is_ignored(path), (
            f"{path} is tracked repository state but is ignored; the rule is broader "
            f"than the runtime artifact it is meant to cover"
        )



def test_no_module_resolves_the_repository_canonical_store() -> None:
    """Every module-level `_DB_PATH` copy must point outside the repository.

    This is what `conftest.py::_sandbox_solspire_store` guarantees. Deleting the
    fixture leaves every test green while silently re-pointing thirteen modules at
    `data/solspire_projects.db`, so the defect would be invisible without this.
    """
    import solspire.enterprise_router  # noqa: F401  (import for its side effect)
    import solspire.eden_ops_02  # noqa: F401
    import solspire.workspace_manager  # noqa: F401
    import weaver.enterprise_orchestration  # noqa: F401
    import lab.engineering_lab.store  # noqa: F401

    leaked = []
    for name, module in list(sys.modules.items()):
        if module is None:
            continue
        current = getattr(module, "_DB_PATH", None)
        if not isinstance(current, str):
            continue
        if os.path.basename(current) != "solspire_projects.db":
            continue
        if Path(current).resolve() == (REPO_ROOT / CANONICAL_DB).resolve():
            leaked.append(name)

    assert not leaked, (
        "these modules still resolve the repository's canonical store: "
        f"{sorted(leaked)} — the session sandbox fixture is missing or ineffective"
    )


#: Credential-bearing runtime stores under `data/`. `.gitignore` named two of the
#: three API key stores and omitted these, so a `git add -A` would have staged a
#: file holding live provider tokens.
CREDENTIAL_STORES = (
    "data/tts_keys.json",
    "data/source_connections.json",
    "data/google_workspace_connections.json",
)

#: The module and module attribute each store is written through, so the pin
#: cannot drift from the code that produces the file.
CREDENTIAL_STORE_PRODUCERS = {
    "data/tts_keys.json": ("api.tts_key_manager", "_KEYS_PATH"),
    "data/source_connections.json": ("api.source_connections", "_PATH"),
    "data/google_workspace_connections.json": ("api.google_workspace_store", "_PATH"),
}


@pytest.mark.parametrize("path", CREDENTIAL_STORES)
def test_credential_store_is_never_stageable(path: str) -> None:
    """Every member of the credential family must be unstageable, not two of three.

    Each store is written by its module under `SOLSPIRE_DATA_DIR`, which is the
    repository's own `data/` tree by default. `.gitignore` named `api_keys.json`
    and `provider_keys.json` and omitted these three, so the inventory was
    incomplete and `git add -A` would have committed live provider tokens.
    """
    assert _is_ignored(path), (
        f"{path} is not ignored; it holds provider credentials and a `git add -A` "
        f"would commit them"
    )


@pytest.mark.parametrize("path", CREDENTIAL_STORES)
def test_credential_store_is_not_tracked(path: str) -> None:
    """Ignoring is the guardrail; never having been committed is the invariant."""
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", path],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert tracked.returncode != 0, f"{path} is tracked and must not be"


@pytest.mark.parametrize("path", CREDENTIAL_STORES)
def test_credential_store_pin_matches_its_producer(path: str) -> None:
    """Bind the pinned path to the module that writes it.

    Only the basename is compared: `SOLSPIRE_DATA_DIR` is process-wide, and a
    sibling test module redirecting it is a separate defect, not a rename of the
    store.
    """
    module_name, attribute = CREDENTIAL_STORE_PRODUCERS[path]
    module = importlib.import_module(module_name)
    produced = getattr(module, attribute)
    assert Path(produced).name == Path(path).name, (
        f"{module_name}.{attribute} writes {Path(produced).name!r}, but the ignore "
        f"rule pins {Path(path).name!r}"
    )


def test_credential_store_rules_do_not_blanket_canonical_data() -> None:
    """Negative control: the rules name credential stores, not the `data/` tree.

    `data/transmissions.json` is tracked canonical content a later session must
    still be able to read and commit. A blanket `data/` ignore would satisfy the
    assertions above while hiding it.
    """
    assert not _is_ignored("data/transmissions.json"), (
        "tracked canonical data is ignored; the rule is broader than the credential "
        "stores it is meant to cover"
    )
