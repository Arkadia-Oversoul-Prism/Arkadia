"""D11 — model generation through the governed path.

`propose_patch` had never been executed: it called `read_repo` with arguments it
does not accept, `build_prompt` with an extra argument, and it fed the whole
repository to the model. These controls pin the repairs without any network.

The end-to-end demonstration (`scripts/d11_model_generation.py`) runs only when a
provider credential is present; it is skipped otherwise rather than faked.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from weaver import agent
from weaver.applier import bind_patch
from weaver.pass_spec import PassSpec
from weaver.provider import ProviderOutcome, ProviderResult


def _repo(tmp_path, files):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    for name, content in files.items():
        (repo / name).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "seed"], cwd=repo, check=True)
    return repo


def _spec(allowed):
    head = "0" * 40
    return PassSpec(
        pass_id="T", objective="change it", base_sha=head,
        allowed_paths=allowed, commit_required=False,
        push_allowed=False, publication_required=False, provider="gemini",
    )


def _stub(monkeypatch, response, captured=None):
    def fake(req):
        if captured is not None:
            captured.append(req.prompt)
        return ProviderResult(outcome=ProviderOutcome.SUCCESS, text=response)

    monkeypatch.setattr(agent, "invoke_provider", fake)


def test_the_model_sees_only_the_authorized_files(tmp_path, monkeypatch):
    """The prompt must not carry the whole checkout."""
    repo = _repo(tmp_path, {"session.py": "TOKEN = 'stale'\n", "secret.py": "SECRET = 'do-not-send'\n"})
    prompts = []
    _stub(monkeypatch, "--- FILE: session.py ---\nTOKEN = 'new'\n", prompts)

    agent.propose_patch("change the token", _spec(["session.py"]), repo_root=str(repo))

    assert len(prompts) == 1
    assert "session.py" in prompts[0]
    assert "do-not-send" not in prompts[0]


def test_a_proposal_is_bindable_and_carries_before_and_after(tmp_path, monkeypatch):
    repo = _repo(tmp_path, {"session.py": "TOKEN = 'stale'\n"})
    _stub(monkeypatch, "--- FILE: session.py ---\nTOKEN = 'refreshed'\n")

    proposal = agent.propose_patch("change", _spec(["session.py"]), repo_root=str(repo))

    assert [f["path"] for f in proposal["files"]] == ["session.py"]
    assert proposal["files"][0]["before"] == "TOKEN = 'stale'\n"
    assert proposal["files"][0]["after"] == "TOKEN = 'refreshed'"
    bound = bind_patch(proposal)
    assert bound.digest and bound.files[0].content_hash


def test_generation_writes_nothing(tmp_path, monkeypatch):
    repo = _repo(tmp_path, {"session.py": "TOKEN = 'stale'\n"})
    _stub(monkeypatch, "--- FILE: session.py ---\nTOKEN = 'refreshed'\n")

    before = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True)
    agent.propose_patch("change", _spec(["session.py"]), repo_root=str(repo))
    after = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True)

    assert after == before
    assert (repo / "session.py").read_text() == "TOKEN = 'stale'\n"


def test_a_proposal_outside_the_authorized_scope_is_dropped(tmp_path, monkeypatch):
    repo = _repo(tmp_path, {"session.py": "TOKEN = 'stale'\n", "other.py": "X = 1\n"})
    _stub(
        monkeypatch,
        "--- FILE: session.py ---\nTOKEN = 'refreshed'\n--- FILE: other.py ---\nX = 2\n",
    )

    proposal = agent.propose_patch("change", _spec(["session.py"]), repo_root=str(repo))

    assert [f["path"] for f in proposal["files"]] == ["session.py"]


def test_a_failed_provider_raises_rather_than_inventing_a_patch(tmp_path, monkeypatch):
    repo = _repo(tmp_path, {"session.py": "TOKEN = 'stale'\n"})

    monkeypatch.setattr(
        agent,
        "invoke_provider",
        lambda req: ProviderResult(outcome=ProviderOutcome.CONFIGURATION_ERROR, error="no key"),
    )
    from weaver.applier import ApplyError

    with pytest.raises(ApplyError):
        agent.propose_patch("change", _spec(["session.py"]), repo_root=str(repo))


def test_the_default_model_is_not_the_retired_one():
    """`gemini-1.5-flash` 404s for current keys; the default must not be it."""
    source = Path(agent.__file__).with_name("provider.py").read_text(encoding="utf-8")
    assert 'os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")' not in source
    assert 'os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")' in source


def test_the_scope_check_accepts_a_bound_artifact(tmp_path, monkeypatch):
    """D11 hands over a bound artifact; the scope boundary must still judge it."""
    from solspire.conversation_execution import _assert_patch_within_authorized_scope

    repo = _repo(tmp_path, {"session.py": "TOKEN = 'stale'\n"})
    _stub(monkeypatch, "--- FILE: session.py ---\nTOKEN = 'refreshed'\n")
    bound = bind_patch(agent.propose_patch("change", _spec(["session.py"]), repo_root=str(repo)))

    _assert_patch_within_authorized_scope(bound, {"allowed_paths": ["session.py"]})
    with pytest.raises(Exception):
        _assert_patch_within_authorized_scope(bound, {"allowed_paths": ["elsewhere.py"]})


@pytest.mark.skipif(
    not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
    reason="D11 end-to-end needs a real provider credential; it is never simulated",
)
def test_the_full_demonstration_passes_with_a_real_provider():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "d11", Path(agent.__file__).resolve().parents[1] / "scripts" / "d11_model_generation.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.run()
    assert report["result"] == "PASS", report
    assert report["assertions"]["applied_bytes_are_the_model_bytes"] is True
