"""D9 — the offline finish-line demonstration is reproducible in the suite.

Runs the real production path against a disposable checkout and asserts every
property the demonstration claims. No network, no push, no deployment.
"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "d9_demo", REPO / "scripts" / "d9_offline_demonstration.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def report():
    """Run once; restore every environment variable the demonstration touches."""
    import os

    demo = _load_script()
    watched = ("REPO_ROOT", "SOLSPIRE_PROJECTS_DB", "GITHUB_TOKEN", "GH_TOKEN",
               "ARKADIA_GITHUB_PUBLICATION_ENABLED")
    saved = {k: os.environ.get(k) for k in watched}
    try:
        yield demo.run()
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_the_demonstration_passes_every_assertion(report):
    failed = [name for name, ok in report["assertions"].items() if not ok]
    assert failed == [], failed
    assert len(report["assertions"]) >= 11


def test_no_repository_is_implicitly_attached(report):
    assert report["assertions"]["undeclared_repository_refused"] is True


def test_nothing_is_written_before_authorization(report):
    assert report["assertions"]["no_mutation_before_authorization"] is True


def test_the_approved_bytes_are_what_landed(report):
    assert report["assertions"]["exact_approved_bytes_applied"] is True
    assert report["assertions"]["verify_applied_clean"] is True
    assert report["assertions"]["only_the_approved_path_changed"] is True
    assert report["assertions"]["approved_change_was_committed"] is True


def test_publication_refuses_without_network_activity(report):
    assert report["assertions"]["capability_off"] is True
    assert report["assertions"]["publication_refused_capability"] is True
    assert report["assertions"]["publisher_never_called"] is True
    assert report["assertions"]["refusal_before_any_work"] is True
    assert report["assertions"]["publication_module_refuses_without_credential"] is True


def test_the_demonstration_is_honest_about_its_proposal_source(report):
    """If no model credential was present, it must say so rather than imply a model ran."""
    source = next(s for s in report["steps"] if s["step"] == "proposal source")
    if source["model_exercised"]:
        assert "limitation" not in report
    else:
        assert report["proposal_source"] if "proposal_source" in report else True
        assert "NOT exercised" in report["limitation"]


def test_the_demonstration_left_this_repository_untouched(report):
    """Compared before/after inside the demonstration, so it is not order-dependent."""
    assert report["assertions"]["arkadia_tree_untouched"] is True


def test_the_demonstration_did_not_touch_this_repository(report):
    """The disposable checkout lives outside the Arkadia tree."""
    work = Path(report["repository"]["work"])
    assert str(work).startswith("/tmp") or "d9-" in str(work)
    assert REPO not in work.parents
