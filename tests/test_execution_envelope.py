"""D5 — the authorization-backed write envelope.

Two independent gates must both pass before the adapter mutates anything:

* **capability** — is this deployment configured to permit writes at all?
* **authorization** — has this exact operation been authorized by a human?

Neither substitutes for the other, and each refusal names the gate that failed.
The allowlist is derived from the authorization's scope, never supplied by the
caller.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from weaver.execution_adapter import (
    ExecutionRequest,
    LocalRepositoryExecutionAdapter,
    NullExecutionAdapter,
    default_adapter,
    derive_envelope,
)


def _authorization(paths=("src",), ref="auth-1", subject="sub-1"):
    return SimpleNamespace(id=ref, subject=subject, scope={"allowed_paths": list(paths)})


def _request(root, changes=None, allowed=("src",), **kw):
    return ExecutionRequest(
        move_id="m1",
        plan={},
        dry_run=False,
        repo_root=str(root),
        changes={"src/thing.py": "x = 1\n"} if changes is None else changes,
        allowed_paths=list(allowed),
        **kw,
    )


def test_a_write_without_authorization_is_refused(tmp_path):
    """Capability alone cannot write: a deployment setting is not a permission."""
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    result = adapter.execute(_request(tmp_path))
    assert result.ok is False
    assert result.refused is True
    assert "AUTHORIZATION_REQUIRED" in result.message
    assert not (tmp_path / "src" / "thing.py").exists()


def test_a_write_without_capability_is_refused(tmp_path):
    """Authorization alone cannot write: a permission needs a capable deployment."""
    request = derive_envelope(_request(tmp_path), _authorization())
    adapter = LocalRepositoryExecutionAdapter(write_capability=False)
    result = adapter.execute(request)
    assert result.ok is False
    assert "CAPABILITY_REQUIRED" in result.message
    assert not (tmp_path / "src" / "thing.py").exists()


def test_each_refusal_names_the_gate_that_failed(tmp_path):
    """An operator must not have to guess which gate stopped the write."""
    no_capability = LocalRepositoryExecutionAdapter(write_capability=False).execute(
        _request(tmp_path)
    )
    no_authorization = LocalRepositoryExecutionAdapter(write_capability=True).execute(
        _request(tmp_path)
    )
    assert "CAPABILITY_REQUIRED" not in no_authorization.message
    assert "AUTHORIZATION_REQUIRED" not in no_capability.message


def test_both_gates_present_permits_the_bounded_write(tmp_path):
    """The control that keeps the gates from being trivially always-refusing."""
    (tmp_path / "src").mkdir()
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    result = adapter.execute(derive_envelope(_request(tmp_path), _authorization()))
    assert result.ok is True, result.message
    assert (tmp_path / "src" / "thing.py").read_text() == "x = 1\n"


def test_the_scope_decides_the_allowlist_not_the_caller(tmp_path):
    """A caller-supplied allowlist is discarded, never merged."""
    request = _request(tmp_path, allowed=("src", "elsewhere", "/"))
    bound = derive_envelope(request, _authorization(paths=("src",)))
    assert bound.allowed_paths == ["src"]
    assert "elsewhere" not in bound.allowed_paths


def test_a_caller_wider_than_the_authorization_cannot_write_outside_it(tmp_path):
    (tmp_path / "outside").mkdir()
    request = _request(
        tmp_path,
        changes={"outside/escape.py": "x = 1\n"},
        allowed=("src", "outside"),
    )
    adapter = LocalRepositoryExecutionAdapter(write_capability=True)
    result = adapter.execute(derive_envelope(request, _authorization(paths=("src",))))
    assert result.ok is False
    assert result.refused is True
    assert not (tmp_path / "outside" / "escape.py").exists()


def test_dry_run_needs_no_envelope(tmp_path):
    """A dry run writes nothing, so it is not gated — and it still refuses to fake."""
    result = LocalRepositoryExecutionAdapter(write_capability=True).execute(
        ExecutionRequest(move_id="m", plan={}, dry_run=True, repo_root=str(tmp_path))
    )
    assert result.ok is True
    assert "dry-run" in result.message


def test_requests_without_an_envelope_still_construct(tmp_path):
    """The envelope is additive: existing constructors keep working."""
    request = _request(tmp_path)
    assert request.authorization_ref is None
    assert request.subject_ref is None


def test_derive_envelope_stamps_the_record_it_was_given(tmp_path):
    bound = derive_envelope(_request(tmp_path), _authorization(ref="auth-9", subject="sub-9"))
    assert bound.authorization_ref == "auth-9"
    assert bound.subject_ref == "sub-9"


def test_the_null_adapter_writes_nothing(tmp_path):
    adapter = default_adapter(live=False)
    result = adapter.execute(derive_envelope(_request(tmp_path), _authorization()))
    assert isinstance(adapter, NullExecutionAdapter)
    assert result.ok is False
    assert "refuses live execution" in result.message
    assert not (tmp_path / "src" / "thing.py").exists()


def test_live_selection_grants_capability_but_not_permission(tmp_path):
    """``live`` supplies gate 1 only; the authorization is still required."""
    adapter = default_adapter(live=True)
    assert isinstance(adapter, LocalRepositoryExecutionAdapter)
    assert adapter.write_capability is True
    result = adapter.execute(_request(tmp_path))
    assert result.ok is False
    assert "AUTHORIZATION_REQUIRED" in result.message


@pytest.mark.parametrize("missing", ["authorization_ref", "subject_ref"])
def test_a_half_envelope_is_refused(tmp_path, missing):
    request = _request(tmp_path, **{missing: None})
    other = "subject_ref" if missing == "authorization_ref" else "authorization_ref"
    setattr(request, other, "present")
    result = LocalRepositoryExecutionAdapter(write_capability=True).execute(request)
    assert result.ok is False
    assert "AUTHORIZATION_REQUIRED" in result.message
