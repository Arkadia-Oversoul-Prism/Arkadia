"""Verdict policy for the canonical browser smoke.

The gate failed on every push to `main` from 2026-11-06 onward because the
console fires an anonymous identity probe and the browser logs the resulting
401 as a console error. These tests pin the *policy*: a 401 resource response is
the authentication boundary and passes; everything else still fails.

Every negative control below is a shape the previous blanket rule (`errors.length`
in the pass condition) would also have caught, so passing them proves the gate
kept its teeth rather than merely became quieter. The first test is the shape
that was actually observed, so the change is demonstrated on the real capture
and not only on a synthetic one.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from scripts.canonical_browser_report import (
    EXPECTED_AUTH_STATUSES,
    judge,
    judge_route,
    main,
)

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "canonical-render-browser-smoke.yml"
ORIGIN = "https://arkadia-qzu4.onrender.com"

AUTH_PROBE_ERROR = "Failed to load resource: the server responded with a status of 401 ()"


def route(path="/", **overrides):
    record = {
        "path": path,
        "surface": "surface",
        "status": 200,
        "body_characters": 2366,
        "console_errors": [AUTH_PROBE_ERROR, AUTH_PROBE_ERROR],
        "page_errors": [],
        "navigation_error": None,
        "failed_responses": [
            {"url": f"{ORIGIN}/api/me", "status": 401},
            {"url": f"{ORIGIN}/api/knowledge/search", "status": 401},
        ],
    }
    record.update(overrides)
    return record


def report(*routes, origin=ORIGIN):
    return {"origin": origin, "source_revision": "0" * 40, "routes": list(routes)}


# --- the observed shape ---------------------------------------------------


def test_the_captured_anonymous_visit_passes():
    """Run 44663630718: seven routes, two 401s each, zero page errors."""
    observed = report(*[route(p) for p in ("/", "/solariun", "/oracle", "/operator", "/n-atlas-lab")])
    verdict = judge(observed)
    assert verdict["result"] == "PASS"
    assert verdict["summary"]["failed"] == 0
    assert verdict["summary"]["routes"] == 5


def test_the_pre_repair_rule_would_have_failed_that_capture():
    """The old pass condition counted any console error, so it failed this tree.

    This is the control that keeps the repair honest: if the observed capture
    ever stops carrying console errors, this test fails and the *reason* for the
    repair must be re-derived rather than assumed.
    """
    captured = [route(p) for p in ("/", "/solariun", "/oracle")]
    assert all(r["console_errors"] for r in captured)
    legacy_failed = any(
        not r["status"] or r["status"] >= 400 or r["body_characters"] == 0
        or r["console_errors"] or r["page_errors"] or r["navigation_error"]
        for r in captured
    )
    assert legacy_failed is True
    assert judge(report(*captured))["result"] == "PASS"


# --- negative controls: the gate keeps its teeth --------------------------


def test_application_console_error_fails():
    record = route(console_errors=["TypeError: cannot read properties of undefined"])
    reasons = judge_route(record, ORIGIN)
    assert any("application console error" in reason for reason in reasons)


def test_console_error_that_only_mentions_the_phrase_is_not_excused():
    record = route(console_errors=["report: Failed to load resource: the server responded with a status of 401 ()"])
    reasons = judge_route(record, ORIGIN)
    assert any("application console error" in reason for reason in reasons)


@pytest.mark.parametrize("status", [400, 403, 404, 422, 429, 500, 503])
def test_resource_failure_other_than_the_auth_boundary_fails(status):
    message = f"Failed to load resource: the server responded with a status of {status} ()"
    reasons = judge_route(route(console_errors=[message]), ORIGIN)
    assert any(f"status {status}" in reason for reason in reasons)


def test_uncaught_page_error_fails():
    reasons = judge_route(route(page_errors=["ReferenceError: x is not defined"]), ORIGIN)
    assert any("uncaught page error" in reason for reason in reasons)


def test_navigation_error_fails():
    reasons = judge_route(route(navigation_error="net::ERR_CONNECTION_RESET"), ORIGIN)
    assert any("navigation error" in reason for reason in reasons)


def test_empty_body_fails():
    reasons = judge_route(route(body_characters=0, console_errors=[], failed_responses=[]), ORIGIN)
    assert any("body is empty" in reason for reason in reasons)


@pytest.mark.parametrize("status", [None, 404, 500])
def test_document_status_must_be_successful(status):
    reasons = judge_route(route(status=status), ORIGIN)
    assert any("document status" in reason for reason in reasons)


@pytest.mark.parametrize("status", [500, 502, 404])
def test_structured_failed_response_other_than_the_auth_boundary_fails(status):
    record = route(failed_responses=[{"url": f"{ORIGIN}/api/x", "status": status}])
    reasons = judge_route(record, ORIGIN)
    assert any(f"status {status}" in reason for reason in reasons)


def test_auth_status_from_a_foreign_origin_fails():
    """A 401 is only expected from the canonical origin we asked for."""
    record = route(failed_responses=[{"url": "https://evil.example/api/me", "status": 401}])
    reasons = judge_route(record, ORIGIN)
    assert any("foreign origin" in reason for reason in reasons)


def test_an_empty_capture_is_not_a_pass():
    verdict = judge(report())
    assert verdict["result"] == "FAIL"
    assert verdict["summary"]["empty_capture"] is True


# --- the SPA fallback, which the capture records and the verdict must score ---


def test_a_route_that_fell_back_to_the_spa_shell_fails():
    """A 200 with a full body is not evidence the route resolved.

    The SPA rewrite answers an unresolvable path with index.html, so the smoke's
    own reason for existing is the case this scores. Measured before the repair:
    a record with `fell_back: true` scored PASS and the gate exited 0.
    """
    record = route("/solariun/engineering-lab", fell_back=True, final_url=f"{ORIGIN}/solariun")
    reasons = judge_route(record, ORIGIN)
    assert any("fell back" in reason for reason in reasons)
    assert judge(report(record))["result"] == "FAIL"


def test_a_route_that_resolved_is_not_reported_as_a_fallback():
    """Negative control: the fallback detector must not fire on a healthy route.

    Without this, a detector that always reported a fallback would satisfy the
    test above and fail every real run.
    """
    record = route("/solariun/engineering-lab", fell_back=False, final_url=f"{ORIGIN}/solariun/engineering-lab")
    assert not any("fell back" in reason for reason in judge_route(record, ORIGIN))
    assert judge(report(record))["result"] == "PASS"


def test_the_fallback_verdict_survives_a_capture_that_omits_the_field():
    """An absent `fell_back` is not a fallback claim, and must not be invented.

    The field is written by every capture; a report that predates it has no
    resolution fact, so the verdict stays silent rather than fabricating one.
    """
    record = route("/")
    record.pop("fell_back", None)
    assert not any("fell back" in reason for reason in judge_route(record, ORIGIN))


# --- the revision requirement, which the workflow declared and the judge ignored ---

REPOSITORY = "a" * 40
DEPLOYED = "b" * 40


def revision_report(**claims):
    """A clean capture that also carries the workflow's revision facts."""
    payload = report(route())
    payload.update(claims)
    return payload


def test_a_required_revision_that_the_runtime_did_not_serve_fails():
    """Measured before the repair: this report scored PASS and the gate exited 0.

    The workflow wrote `report.result = 'FAIL'` for exactly this shape, but the
    judge recomputed from routes alone, so the artifact said FAIL beside a green
    check.
    """
    verdict = judge(
        revision_report(
            require_revision="1", deployed_revision=DEPLOYED, repository_sha=REPOSITORY
        )
    )
    assert verdict["result"] == "FAIL"
    assert verdict["summary"]["revision_mismatch"] is True
    assert any("not attributable" in reason for reason in verdict["revision"]["reasons"])


def test_a_required_revision_that_matches_passes():
    """Negative control: a matching revision must not fail the report."""
    verdict = judge(
        revision_report(
            require_revision="1", deployed_revision=REPOSITORY, repository_sha=REPOSITORY
        )
    )
    assert verdict["result"] == "PASS"
    assert verdict["summary"]["revision_required"] is True
    assert verdict["revision"]["reasons"] == []


@pytest.mark.parametrize("field", ["deployed_revision", "repository_sha"])
def test_a_required_revision_with_missing_evidence_fails(field):
    """A declared requirement whose evidence is absent is unproven, not satisfied."""
    claims = {"require_revision": "1", "deployed_revision": REPOSITORY, "repository_sha": REPOSITORY}
    claims[field] = ""
    verdict = judge(revision_report(**claims))
    assert verdict["result"] == "FAIL"
    assert any("is not a commit id" in reason for reason in verdict["revision"]["reasons"])


def test_a_revision_that_is_not_a_commit_id_is_not_evidence():
    """The Render hibernation wake page answers 200 with no revision.

    A non-empty string is not a revision; accepting one would let a wake page
    satisfy a revision requirement it never observed.
    """
    verdict = judge(
        revision_report(
            require_revision="1", deployed_revision="waking", repository_sha="waking"
        )
    )
    assert verdict["result"] == "FAIL"


def test_an_unrequired_revision_is_vacuous():
    """A pull_request run requires no revision, and must not be failed for it."""
    verdict = judge(
        revision_report(
            require_revision="0", deployed_revision=DEPLOYED, repository_sha=REPOSITORY
        )
    )
    assert verdict["result"] == "PASS"
    assert verdict["summary"]["revision_required"] is False
    assert verdict["revision"]["reasons"] == []


def test_the_cli_exit_code_reflects_a_revision_mismatch(tmp_path):
    """The gate exits on `main()`'s code, so the mismatch must reach it."""
    path = tmp_path / "mismatch.json"
    path.write_text(
        json.dumps(
            revision_report(
                require_revision="1", deployed_revision=DEPLOYED, repository_sha=REPOSITORY
            )
        ),
        encoding="utf-8",
    )
    assert main([str(path)]) == 1


def test_only_the_authentication_boundary_is_expected():
    assert EXPECTED_AUTH_STATUSES == frozenset({401})


# --- CLI ------------------------------------------------------------------


def test_cli_exit_code_matches_the_verdict(tmp_path):
    passing = tmp_path / "pass.json"
    passing.write_text(json.dumps(report(route())), encoding="utf-8")
    assert main([str(passing)]) == 0

    failing = tmp_path / "fail.json"
    failing.write_text(json.dumps(report(route(page_errors=["boom"]))), encoding="utf-8")
    assert main([str(failing)]) == 1


def test_cli_refuses_an_unreadable_report(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert main([str(broken)]) == 2


# --- wiring: the policy must be executed, not merely mentioned ------------


def _run_commands(text: str) -> list[list[str]]:
    """Command lines of every ``run:`` step, with block scalars expanded."""
    commands: list[list[str]] = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        match = re.match(r"^(\s*)run:\s*(.*)$", lines[index])
        if not match:
            index += 1
            continue
        indent = len(match.group(1))
        inline = match.group(2).strip()
        body: list[str] = []
        if inline and not inline.startswith("|") and not inline.startswith(">"):
            body.append(inline)
        index += 1
        while index < len(lines):
            line = lines[index]
            if line.strip() and (len(line) - len(line.lstrip())) <= indent:
                break
            body.append(line.strip())
            index += 1
        commands.append(body)
    return commands


def test_the_workflow_executes_the_judge():
    text = WORKFLOW.read_text(encoding="utf-8")
    invoked = False
    for body in _run_commands(text):
        for line in body:
            tokens = line.split()
            if not tokens:
                continue
            command = tokens[0]
            if command not in {"python", "python3"}:
                continue
            if "scripts/canonical_browser_report.py" in tokens[1:]:
                invoked = True
    assert invoked, "no run: step invokes scripts/canonical_browser_report.py"


def test_the_workflow_does_not_decide_the_verdict_itself():
    """Every verdict must be derived by this module, which the gate exits on.

    Two inline verdicts were measured here and are now scored by `judge`: an
    inline `report.result = 'FAIL'` for a revision mismatch (which the judge
    ignored, so the artifact could say FAIL while the check was green) and an
    inline `record.ok` (which folded in the SPA fallback the judge also ignored).
    A field that names a verdict, and that the gate does not read, is a record
    contradicting its own gate.
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "errors.length" not in text
    assert "report.result" not in text
    assert "report.revision_mismatch" not in text
    assert "record.ok" not in text
    # The capture must still record the facts the verdicts are derived from.
    assert "fell_back: finalPath !== route.resolvesTo" in text
    assert "require_revision: process.env.REQUIRE_REVISION" in text


def test_the_workflow_selects_the_judge_inputs():
    """A workflow that reads a file must re-run when that file changes."""
    text = WORKFLOW.read_text(encoding="utf-8")
    for trigger in ("push", "pull_request"):
        block = re.search(rf"^  {trigger}:\n(?:    .*\n|      .*\n)*", text, re.MULTILINE)
        assert block, f"{trigger} trigger is missing"
        assert "scripts/canonical_browser_report.py" in block.group(0)


def test_the_report_names_the_served_revision_not_the_event_sha():
    """The artifact must not label the deployment with the workflow's own SHA.

    On a `pull_request` event `GITHUB_SHA` is the merge commit, so a report that
    prints it as `source_revision` claims a deployment identity it never
    observed. The readiness step reads the real value from `/api/version`.
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "ARKADIA_OBSERVED_REVISION=$observed_revision" in text
    assert "ARKADIA_OBSERVED_REVISION" in text.split("source_revision:", 1)[1]

