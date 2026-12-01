"""Guards for the hourly portfolio ledger and its fairness rule.

`docs/control-plane/openhands/hourly-weaver/2026-11-21-weekly-closure-directive.md`
makes the Hourly Weaver a three-repository portfolio worker and requires a
durable ledger plus a deterministic "oldest verified ``last_progress_at``"
selection. Before this file nothing held either: every pulse re-derived state
from scratch and no record survived the sandbox, so a stalled repository could
be starved indefinitely and no one could show it.

The assertions fall in three groups:

1. the committed artefacts are structurally complete and the recorded
   selection is the arithmetic result (not a typed value);
2. the fairness rule behaves as specified -- a blocked repository does not
   consume the slot, a no-op pulse does not reset the clock, and a tie breaks
   in the directive's fixed order;
3. the refresh measures what it claims -- it reads each repository's declared
   ``default_branch`` instead of assuming ``main``, and a failed observation is
   recorded rather than omitted.

Each rule is proven with a negative control that feeds the detector the shape
it is meant to catch, so a rewrite of the module cannot silently disarm the
guard.
"""

from __future__ import annotations

import copy
import datetime
import json
import sys
import urllib.parse
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import portfolio_state  # noqa: E402
import portfolio_state_refresh  # noqa: E402

STATE = ROOT / "docs/control-plane/openhands/hourly-weaver/portfolio-state.json"
CURSOR = ROOT / "docs/control-plane/openhands/hourly-weaver/portfolio-cursor.json"
WORKFLOW = ROOT / ".github/workflows/portfolio-state.yml"

SONATA = "Arkadia-Oversoul-Prism/sonata"
FSN = "Arkadia-Oversoul-Prism/family-safety-network"
ARKADIA = "Arkadia-Oversoul-Prism/Arkadia"


@pytest.fixture()
def state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8"))


@pytest.fixture()
def cursor() -> dict:
    return json.loads(CURSOR.read_text(encoding="utf-8"))


@pytest.fixture()
def now(cursor: dict) -> datetime.datetime:
    """A clock just after the newest block, so the committed pair is fresh by construction.

    A frozen date would rot: the cursor's block dates advance with every pulse, so a
    hardcoded ``NOW`` eventually sits hours away from them and the staleness the
    fixtures depend on would be produced by the calendar instead of by the edit.
    """
    stamps = [
        row["blocked_at"] for row in cursor["repositories"] if row.get("blocked_at")
    ]
    latest = max(portfolio_state.parse_iso(stamp) for stamp in stamps)
    return latest + datetime.timedelta(minutes=10)


def _row(state: dict, name: str) -> dict:
    return next(r for r in state["repositories"] if r["repository"] == name)


def _cursor_row(cursor: dict, name: str) -> dict:
    return next(r for r in cursor["repositories"] if r["repository"] == name)


def _unblocked(cursor: dict) -> dict:
    """A copy with every pulse judgement cleared, for testing the rotation rule.

    ``blocked`` is a per-pulse judgement about whether an agent could act, and it
    is refreshed by every pulse. A node that asserts *which* repository rotates in
    must not read it from live data: the same node passed and failed across two
    pulses purely because a pulse declared a repository blocked. The rule under
    test is the rotation, so the inputs are pinned here and the live consistency
    of the committed judgement stays with ``test_committed_artefacts_support_their_own_selection``.
    """
    cleared = copy.deepcopy(cursor)
    for entry in cleared["repositories"]:
        entry["blocked"] = False
        entry["blocked_at"] = None
        entry["blocked_ref"] = None
    return cleared


# --- 1. the committed artefacts -------------------------------------------------


def test_committed_artefacts_support_their_own_selection(state, cursor):
    assert portfolio_state.findings(state, cursor) == []


def test_every_canonical_repository_is_present_exactly_once(state, cursor):
    names = [row["repository"] for row in state["repositories"]]
    assert names == list(portfolio_state.CANONICAL_REPOS)
    authored = [row["repository"] for row in cursor["repositories"]]
    assert sorted(authored) == sorted(portfolio_state.CANONICAL_REPOS)


def test_a_missing_repository_is_reported_not_silently_dropped(state, cursor):
    """Negative control: the pre-repair failure was a repository disappearing."""
    broken = copy.deepcopy(state)
    broken["repositories"] = [
        row for row in broken["repositories"] if row["repository"] != SONATA
    ]
    broken["selection"] = portfolio_state.select_next(broken, cursor)
    problems = portfolio_state.findings(broken, cursor)
    assert any(SONATA in problem and "missing" in problem for problem in problems)


def test_an_abbreviated_sha_is_rejected(state, cursor):
    """Negative control: an abbreviated SHA is not an identity."""
    broken = copy.deepcopy(state)
    _row(broken, ARKADIA)["head_sha"] = _row(broken, ARKADIA)["head_sha"][:12]
    problems = portfolio_state.findings(broken, cursor)
    assert any("full 40-character sha" in problem for problem in problems)


def test_last_progress_at_must_be_the_measured_maximum(state, cursor):
    """Negative control: the fairness input cannot be typed by hand."""
    broken = copy.deepcopy(state)
    _row(broken, FSN)["last_progress_at"] = "2030-01-01T00:00:00Z"
    problems = portfolio_state.findings(broken, cursor)
    assert any("maximum observed activity" in problem for problem in problems)


def test_a_verified_row_without_a_head_is_reported(state, cursor):
    """A "verified" row with no head is the shape a hardcoded `main` produces."""
    broken = copy.deepcopy(state)
    row = _row(broken, SONATA)
    row["head_sha"] = None
    row["last_progress_at"] = portfolio_state.last_progress_at(row)
    broken["selection"] = portfolio_state.select_next(broken, cursor)
    problems = portfolio_state.findings(broken, cursor)
    assert any("VERIFIED but head_sha is empty" in problem for problem in problems)


def test_a_recorded_selection_that_disagrees_with_arithmetic_is_reported(state, cursor):
    # The control must disagree with the *recomputation*, not with a remembered
    # winner: pinning SONATA here passed only while the live clock happened to
    # select Arkadia, so a correct ledger refresh reddened it.
    broken = copy.deepcopy(state)
    recomputed = portfolio_state.select_next(broken, cursor)["repository"]
    disagreeing = next(
        name for name in portfolio_state.CANONICAL_REPOS if name != recomputed
    )
    broken["selection"] = {"repository": disagreeing, "reason": "typed"}
    problems = portfolio_state.findings(broken, cursor)
    assert any("not the recomputed selection" in problem for problem in problems)


def _reattest(cursor: dict, name: str, at: datetime.datetime) -> dict:
    _cursor_row(cursor, name)["blocked_at"] = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    return cursor


def _derived_pair(state: dict, cursor: dict, now: datetime.datetime) -> dict:
    """A state *built from this cursor*, so the derived and authored halves agree."""
    return portfolio_state_refresh.build(
        copy.deepcopy(state["repositories"]), copy.deepcopy(cursor), now=now
    )


def test_a_selection_whose_exclusions_disagree_with_its_cursor_is_reported(state, cursor, now):
    """Measured on this branch's own head: the committed state reported both blocks
    as ``STALE: declared 2h57m before the measurement`` while the cursor in the *same
    commit* carried the fresh dates, and ``--check`` exited 0 because the guard
    compared only the winner. Judging the winner alone cannot see a state file that
    was derived before its cursor was edited.
    """
    derived = _derived_pair(state, cursor, now)
    assert derived["selection"]["stale_blocks"] == []
    aged = copy.deepcopy(cursor)
    for name in (SONATA, FSN):
        _reattest(aged, name, now - datetime.timedelta(hours=5))
    similarly_derived = _derived_pair(state, aged, now)
    # The state still names the fresh blocks; the cursor it is read against is aged.
    assert len(similarly_derived["selection"]["stale_blocks"]) == len(
        [n for n in (SONATA, FSN) if _cursor_row(aged, n)["blocked"]]
    )
    problems = portfolio_state.findings(derived, aged)
    assert any("selection stale_blocks" in problem for problem in problems), problems
    assert any("selection skipped" in problem for problem in problems), problems


def test_a_state_derived_before_its_cursor_was_reattested_is_reported(state, cursor, now):
    """The head commit's exact direction: state written first, cursor re-attested second."""
    old = copy.deepcopy(cursor)
    for name in (SONATA, FSN):
        _reattest(old, name, now - datetime.timedelta(hours=5))
    derived = _derived_pair(state, old, now)
    assert derived["selection"]["stale_blocks"], "the fixture must carry stale blocks"
    reattested = copy.deepcopy(old)
    for name in (SONATA, FSN):
        _reattest(reattested, name, now)
    problems = portfolio_state.findings(derived, reattested)
    assert any("selection stale_blocks" in problem for problem in problems), problems


def test_a_rewritten_block_reference_is_reported_by_the_selection_judge(state, cursor, now):
    """``skipped`` is judged on its own, not only as a side effect of staleness."""
    derived = _derived_pair(state, cursor, now)
    rewritten = copy.deepcopy(cursor)
    blocked = [row for row in rewritten["repositories"] if row["blocked"]]
    assert blocked, "the live cursor is expected to carry a block"
    blocked[0]["blocked_ref"] = "a different, hand-typed reason"
    problems = portfolio_state.findings(derived, rewritten)
    assert any("selection skipped" in problem for problem in problems), problems
    assert not any("selection stale_blocks" in problem for problem in problems), problems


def test_a_correctly_refreshed_pair_is_not_reported(state, cursor, now):
    """The positive control: the new assertions must be silent on a consistent pair."""
    derived = _derived_pair(state, cursor, now)
    assert portfolio_state.findings(derived, copy.deepcopy(cursor)) == []


# --- 2. the fairness rule -------------------------------------------------------


def test_blocked_repository_does_not_consume_the_slot(state, cursor):
    """The directive: a blocked repository rotates out, it does not idle forever.

    The clock is pinned here on purpose. This rule is about *rotation*, and the
    committed snapshot is re-derived from live activity on every refresh, so an
    expectation read off the recorded timestamps drifts the moment two
    repositories swap order. It did: the first cut asserted the next-oldest was
    Sonata, which held until a refresh left Arkadia 8 seconds older. Live-data
    consistency is `test_committed_artefacts_support_their_own_selection`'s job;
    this one decides the rule.
    """
    pinned = copy.deepcopy(state)
    _row(pinned, SONATA)["last_progress_at"] = "2026-11-26T13:00:00Z"
    _row(pinned, FSN)["last_progress_at"] = "2026-11-26T11:00:00Z"
    _row(pinned, ARKADIA)["last_progress_at"] = "2026-11-26T12:00:00Z"

    # FSN is the oldest, so it is selected while unblocked.
    assert portfolio_state.select_next(pinned, _unblocked(cursor))["repository"] == FSN

    blocked = _unblocked(cursor)
    _cursor_row(blocked, FSN)["blocked"] = True
    selection = portfolio_state.select_next(pinned, blocked)
    # The slot rotates to the next-oldest unblocked repository, not to the
    # tie-break order's first entry: Arkadia (12:00) precedes Sonata (13:00).
    assert selection["repository"] == ARKADIA
    assert any(FSN in line and "blocked" in line for line in selection["skipped"])


def test_a_noop_pulse_does_not_reset_fairness(state, cursor):
    """A pulse that produced nothing did not progress, so it cannot reset the clock."""
    baseline = portfolio_state.select_next(state, cursor)["repository"]

    pulsed = copy.deepcopy(cursor)
    _cursor_row(pulsed, FSN)["last_pulse_at"] = "2031-01-01T00:00:00Z"
    assert portfolio_state.select_next(state, pulsed)["repository"] == baseline


def test_a_comment_does_not_reset_the_fairness_clock():
    """Negative control: ``updated_at`` is a comment clock, so it is not progress.

    The shape is the measured one -- PR #741 carried ``updated_at``
    ``2026-11-26T08:37:43Z`` while its head commit was ``2026-11-25T22:13:53Z``,
    and the timeline's ``commented`` event at ``08:37:43Z`` was the only cause.
    Reading ``updated_at`` as progress lets a conversation starve a repository.
    """
    row = {
        "head_committed_at": "2026-11-25T22:13:53Z",
        "pushed_at": "2026-11-25T22:14:12Z",
        "latest_open_pull": {"number": 741, "updated_at": "2026-11-26T08:37:43Z"},
    }
    assert portfolio_state.last_progress_at(row) == "2026-11-25T22:14:12Z"


def test_a_push_moves_the_fairness_clock():
    """Positive control for the same node: a push *is* progress."""
    row = {
        "head_committed_at": "2026-11-26T08:22:33Z",
        "pushed_at": "2026-11-27T03:14:30Z",
        "latest_open_pull": {"number": 16, "updated_at": "2026-11-26T09:00:00Z"},
    }
    assert portfolio_state.last_progress_at(row) == "2026-11-27T03:14:30Z"


def test_a_comment_time_recorded_as_progress_is_a_finding(state, cursor):
    """The guard rejects a row whose clock is a pull's ``updated_at``."""
    broken = copy.deepcopy(state)
    row = _row(broken, FSN)
    row["last_progress_at"] = row["latest_open_pull"]["updated_at"]
    if row["last_progress_at"] == portfolio_state.last_progress_at(row):
        row["last_progress_at"] = "2030-01-01T00:00:00Z"
    problems = portfolio_state.findings(broken, cursor)
    assert any("maximum observed activity" in problem for problem in problems)


def test_a_verified_row_without_a_push_time_is_reported(state, cursor):
    """``pushed_at`` is the clock, so a VERIFIED row without it fails closed."""
    broken = copy.deepcopy(state)
    row = _row(broken, SONATA)
    row["pushed_at"] = None
    row["last_progress_at"] = portfolio_state.last_progress_at(row)
    broken["selection"] = portfolio_state.select_next(broken, cursor)
    problems = portfolio_state.findings(broken, cursor)
    assert any("VERIFIED but pushed_at is empty" in problem for problem in problems)


def test_an_unverified_observation_is_not_selected(state, cursor):
    """Fail closed: a repository that could not be observed is not a candidate."""
    unobserved = copy.deepcopy(state)
    _row(unobserved, FSN)["observation"] = "UNKNOWN"
    unobserved["selection"] = portfolio_state.select_next(unobserved, cursor)
    assert unobserved["selection"]["repository"] != FSN
    assert any(FSN in line for line in unobserved["selection"]["skipped"])


def test_a_tie_breaks_in_the_directives_fixed_order(state, cursor):
    """Sonata -> FSN -> Arkadia, taken from the order of CANONICAL_REPOS."""
    tied = copy.deepcopy(state)
    for row in tied["repositories"]:
        row["last_progress_at"] = "2026-11-20T00:00:00Z"
    tied["selection"] = portfolio_state.select_next(tied, _unblocked(cursor))
    assert tied["selection"]["repository"] == SONATA


def test_no_eligible_repository_refuses_instead_of_guessing(state, cursor):
    nothing = copy.deepcopy(state)
    for row in nothing["repositories"]:
        row["observation"] = "BLOCKED"
    selection = portfolio_state.select_next(nothing, cursor)
    assert selection["repository"] is None
    assert "no eligible repository" in selection["reason"]


# --- 3. the refresh measures what it claims -------------------------------------


def _routes(repository: str, *, branch="main", sha="a" * 40,
            committed="2026-11-20T00:00:00Z", pushed="2026-11-20T00:00:00Z",
            pulls=(), issues=()) -> list[tuple[str, object]]:
    quoted = urllib.parse.quote(branch)
    return [
        (f"/repos/{repository}", {"default_branch": branch, "pushed_at": pushed}),
        (f"/repos/{repository}/commits/{quoted}",
         {"sha": sha, "commit": {"committer": {"date": committed}}}),
        (f"/repos/{repository}/pulls?state=open&per_page=100", list(pulls)),
        (f"/repos/{repository}/issues?state=open&per_page=100", list(issues)),
    ]


class _Transport:
    """A recorded stand-in for the HTTP layer, so the real ``observe`` runs."""

    def __init__(self, routes, failures: dict[str, Exception] | None = None):
        self.routes = list(routes)
        self.failures = failures or {}
        self.requested: list[str] = []

    def __call__(self, url: str, token: str | None, timeout: float = 30.0):
        self.requested.append(url)
        for fragment, error in self.failures.items():
            if fragment in url:
                raise error
        for suffix, payload in self.routes:
            if url.endswith(suffix):
                return payload
        raise AssertionError(f"unexpected request: {url}")


def test_refresh_reads_the_declared_default_branch_not_main():
    """Regression: sonata's default branch is ``feature/sonata-tts-app``.

    ``GET /repos/.../commits/main`` answers ``422 No commit found for SHA:
    main`` for that repository, so a tool that assumes ``main`` records no head
    for it while reporting success.
    """
    transport = _Transport(
        _routes(
            SONATA,
            branch="feature/sonata-tts-app",
            committed="2026-11-25T21:50:06Z",
            pulls=[{"number": 7, "updated_at": "2026-11-26T00:48:38Z"}],
            issues=[{"number": 1}],
        )
    )
    row = portfolio_state_refresh.observe(SONATA, get=transport, token="x")

    assert row["default_branch"] == "feature/sonata-tts-app"
    assert row["head_sha"] == "a" * 40
    assert row["observation"] == "VERIFIED"
    branch_ref = f"/commits/{urllib.parse.quote('feature/sonata-tts-app')}"
    assert any(url.endswith(branch_ref) for url in transport.requested)
    assert not any(url.endswith("/commits/main") for url in transport.requested)


def test_refresh_derives_the_clock_from_the_push_not_the_comment():
    """``observe`` must not let a pull's ``updated_at`` become the clock.

    ``updated_at`` (``03:14:49``) is *later* than ``pushed_at`` (``03:14:30``)
    here on purpose: the pre-repair derivation recorded the pull's timestamp as
    progress, so this node discriminates the two implementations rather than
    passing on both.
    """
    transport = _Transport(
        _routes(
            FSN,
            committed="2026-11-26T08:22:33Z",
            pushed="2026-11-27T03:14:30Z",
            pulls=[{"number": 16, "updated_at": "2026-11-27T03:14:49Z"}],
        )
    )
    row = portfolio_state_refresh.observe(FSN, get=transport, token="x")

    assert row["pushed_at"] == "2026-11-27T03:14:30Z"
    assert row["last_progress_at"] == "2026-11-27T03:14:30Z"
    assert row["latest_open_pull"]["updated_at"] == "2026-11-27T03:14:49Z"


def test_a_failed_observation_is_recorded_not_omitted():
    """The directive: never silently omit a repository."""
    transport = _Transport([], failures={"/repos/": OSError("network down")})
    row = portfolio_state_refresh.observe(FSN, get=transport, token="x")

    assert row["repository"] == FSN
    assert row["observation"] == "UNKNOWN"
    assert row["detail"], "a failed observation must say why"
    assert row["head_sha"] is None


def test_a_failed_observation_survives_into_the_built_ledger(cursor):
    transport = _Transport([], failures={"/repos/": OSError("network down")})
    rows = [portfolio_state_refresh.observe(name, get=transport, token="x") for name in
            portfolio_state.CANONICAL_REPOS]
    built = portfolio_state_refresh.build(rows, cursor)

    assert [row["repository"] for row in built["repositories"]] == list(
        portfolio_state.CANONICAL_REPOS
    )
    assert built["selection"]["repository"] is None


def test_the_refresh_never_writes_the_token_into_the_ledger(cursor):
    secret = "ghp_THISMUSTNOTAPPEAR"
    transport = _Transport(
        [route for name in portfolio_state.CANONICAL_REPOS for route in _routes(name)]
    )
    rows = [portfolio_state_refresh.observe(name, get=transport, token=secret)
            for name in portfolio_state.CANONICAL_REPOS]
    rendered = json.dumps(portfolio_state_refresh.build(rows, cursor))
    assert secret not in rendered


# --- 4. the gate ----------------------------------------------------------------


def test_the_workflow_executes_this_guard_and_selects_itself():
    """A guard no workflow executes is decoration."""
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    trigger = workflow.get(True, workflow.get("on"))

    scripts = [
        step["run"]
        for job in (workflow.get("jobs") or {}).values()
        for step in (job.get("steps") or [])
        if isinstance(step.get("run"), str)
    ]
    assert any("tests/test_portfolio_state_ledger.py" in script for script in scripts)
    assert any("portfolio_state.py --check" in script for script in scripts)

    pull = set(trigger["pull_request"]["paths"])
    push = set(trigger["push"]["paths"])
    assert pull == push, "an asymmetric filter lets a surface reach main unjudged"
    for path in (
        "tests/test_portfolio_state_ledger.py",
        "scripts/portfolio_state.py",
        "scripts/portfolio_state_refresh.py",
        ".github/workflows/portfolio-state.yml",
        "docs/control-plane/openhands/hourly-weaver/**",
    ):
        assert path in pull, f"{path} must select the gate that judges it"
    assert "workflow_dispatch" in trigger


# --- 4. a block and the ledger are dated claims, not permanent flags -------------
#
# Measured 2026-11-29T00:06Z, before this group existed: the committed cursor
# carried `blocked: true` for sonata and family-safety-network with no date, and
# `--check` was green on an artefact derived 5h46m earlier. So `--check` could not
# tell a block re-derived this pulse from one inherited across six missed pulses,
# and the fairness rule it exists to enforce was deciding on a judgement nothing
# could re-attest. The sonata row's own prose said "Marked blocked for this pulse
# only" -- a fact the schema had no way to express.


def test_a_block_without_a_date_is_reported(state, cursor):
    """Negative control: the pre-repair cursor carried the boolean and nothing else."""
    broken = copy.deepcopy(cursor)
    row = _cursor_row(broken, SONATA)
    row["blocked"] = True
    row["blocked_at"] = None
    row["blocked_ref"] = "PR #9"
    problems = portfolio_state.findings(state, broken)
    assert any("blocked_at is not UTC ISO-8601" in problem for problem in problems)


def test_a_block_without_a_reference_is_reported(state, cursor):
    """A block that does not name what is outstanding is not auditable."""
    broken = copy.deepcopy(cursor)
    row = _cursor_row(broken, FSN)
    row["blocked"] = True
    row["blocked_at"] = state["derived_at"]
    row["blocked_ref"] = "   "
    problems = portfolio_state.findings(state, broken)
    assert any("blocked_ref is empty" in problem for problem in problems)


def test_a_block_older_than_the_measurement_is_reported(state, cursor):
    """The defect this schema exists for: an inherited block looks like a fresh one."""
    broken = copy.deepcopy(cursor)
    row = _cursor_row(broken, FSN)
    row["blocked"] = True
    row["blocked_ref"] = "issue #30"
    row["blocked_at"] = "2026-11-01T00:00:00Z"
    problems = portfolio_state.findings(state, broken)
    assert any("re-derive it instead of inheriting it" in problem for problem in problems)


def test_a_fresh_block_is_not_called_stale(state, cursor):
    """Positive control for the node above: the same shape inside the window is clean."""
    fresh = copy.deepcopy(cursor)
    row = _cursor_row(fresh, FSN)
    row["blocked"] = True
    row["blocked_at"] = state["derived_at"]
    row["blocked_ref"] = "issue #30"
    problems = portfolio_state.findings(state, fresh)
    assert not any("inheriting it" in problem for problem in problems)


def test_a_block_dated_after_the_measurement_is_reported(state, cursor):
    """The direction the age test could not see.

    ``derived_at - blocked_at`` is negative for a block dated in the future, so a
    single clock skew or hand edit made a repository permanently and silently
    ineligible: the block never aged past ``PULSE_BLOCK_MAX_AGE`` and ``--check``
    stayed green. Measured on the pre-repair module -- a block dated
    ``2099-01-01`` produced ``findings() == []``.
    """
    broken = copy.deepcopy(cursor)
    row = _cursor_row(broken, SONATA)
    row["blocked"] = True
    row["blocked_ref"] = "PR #9"
    row["blocked_at"] = "2099-01-01T00:00:00Z"
    problems = portfolio_state.findings(state, broken)
    assert any("re-derive it instead of inheriting it" in problem for problem in problems)


def test_a_block_a_minute_after_the_measurement_is_not_stale(state, cursor):
    """Positive control: the cursor may legitimately be authored after the ledger.

    A strict ``blocked_at <= derived_at`` rule would redden every pulse that
    re-derives the ledger first and writes its judgement second, so the tolerance
    is symmetric rather than one-sided.
    """
    later = copy.deepcopy(cursor)
    stamp = portfolio_state.parse_iso(state["derived_at"]) + datetime.timedelta(seconds=60)
    for entry in later["repositories"]:
        if entry["blocked"]:
            entry["blocked_at"] = stamp.strftime("%Y-%m-%dT%H:%M:%SZ")
    problems = portfolio_state.findings(state, later)
    assert not any("inheriting it" in problem for problem in problems)


def test_a_future_dated_block_is_named_in_the_selection(state, cursor):
    """``select_next`` carries its own copy of the comparison; it must agree."""
    broken = copy.deepcopy(cursor)
    row = _cursor_row(broken, SONATA)
    row["blocked"] = True
    row["blocked_ref"] = "PR #9"
    row["blocked_at"] = "2099-01-01T00:00:00Z"
    selection = portfolio_state.select_next(state, broken)
    assert selection["repository"] != SONATA
    assert any(SONATA in line for line in selection["stale_blocks"])
    assert not portfolio_state.findings(state, broken) == []


def test_a_leftover_block_on_an_unblocked_row_is_reported(state, cursor):
    """Unblocking a repository must clear its date, not leave a flag behind."""
    broken = copy.deepcopy(cursor)
    row = _cursor_row(broken, ARKADIA)
    row["blocked"] = False
    row["blocked_at"] = "2026-11-28T00:00:00Z"
    row["blocked_ref"] = "stale"
    problems = portfolio_state.findings(state, broken)
    assert any("not blocked but blocked_at/blocked_ref are set" in problem for problem in problems)


def test_a_stale_block_is_named_in_the_selection_and_still_not_chosen(state, cursor):
    """The report must name the exclusion; expiry must not silently make it eligible."""
    stale = copy.deepcopy(cursor)
    row = _cursor_row(stale, SONATA)
    row["blocked"] = True
    row["blocked_ref"] = "PR #9"
    row["blocked_at"] = "2026-11-01T00:00:00Z"
    selection = portfolio_state.select_next(state, stale)
    assert selection["repository"] != SONATA
    assert any(SONATA in line for line in selection["stale_blocks"])
    assert any(
        SONATA in line and "blocked at 2026-11-01" in line for line in selection["skipped"]
    )


def test_the_committed_artefacts_date_every_block(state, cursor):
    """The live cursor must carry a date and a reference for each block it carries."""
    blocked = [row for row in cursor["repositories"] if row["blocked"]]
    assert blocked, "the cursor is expected to carry at least one block"
    for row in blocked:
        assert isinstance(row.get("blocked_at"), str), row["repository"]
        assert (row.get("blocked_ref") or "").strip(), row["repository"]


def test_the_selection_reason_agrees_with_its_own_lists(state, cursor):
    """The reason said "among unblocked repositories" without saying how many.

    A selection made of one unblocked repository and two dated blocks read exactly
    like a selection where all three were compared, so the claim was unfalsifiable
    from the artefact itself.
    """
    selection = portfolio_state.select_next(state, cursor)
    eligible = len(portfolio_state.CANONICAL_REPOS) - len(selection["skipped"])
    assert f"among {eligible} unblocked" in selection["reason"]
    assert f"{len(selection['skipped'])} excluded" in selection["reason"]


def test_drift_is_reported_when_activity_postdates_the_measurement(state):
    """The measured defect: a ledger 5h46m stale passed ``--check`` unchanged."""
    live = copy.deepcopy(state["repositories"])
    row = next(row for row in live if row["repository"] == ARKADIA)
    row["pushed_at"] = "2026-11-28T23:00:00Z"
    row["last_progress_at"] = "2026-11-28T23:00:00Z"
    problems = portfolio_state.drift_findings(state, live)
    assert any(ARKADIA in problem and "stale" in problem for problem in problems)


def test_an_unchanged_repository_is_not_drift(state):
    """Positive control: re-reading the same state must be silent."""
    live = copy.deepcopy(state["repositories"])
    assert portfolio_state.drift_findings(state, live) == []


def test_an_unobservable_live_read_is_unprovable_not_clean(state):
    """Fail closed: a 403 is not evidence the ledger agrees with live state."""
    live = copy.deepcopy(state["repositories"])
    row = next(row for row in live if row["repository"] == FSN)
    row["observation"] = "UNKNOWN"
    row["detail"] = "HTTPError (HTTP 403)"
    problems = portfolio_state.drift_findings(state, live)
    assert any(FSN in problem and "unprovable" in problem for problem in problems)


# --- 4. a full page is a page, not a count ---------------------------------------


def _pull(number: int) -> dict:
    return {"number": number, "updated_at": "2026-11-20T00:00:00Z"}


def test_a_second_hundred_pulls_is_measured_not_clipped():
    """The measured defect: a >100-pull repository was recorded as exactly 100.

    ``observe`` asked for one page and used ``len(page)`` as the count, so a
    repository with 105 open pulls read ``open_pulls: 100`` and
    ``observation: VERIFIED`` -- a floor presented as a measurement. The same
    file already recorded truncation for the issues list, so the omission was an
    asymmetry rather than a policy.

    This node discriminates the two implementations: pre-repair exactly one
    pulls request was made and the count was 100.
    """
    transports = _routes(
        ARKADIA,
        pulls=[_pull(n) for n in range(1, 101)],
    ) + [
        (f"/repos/{ARKADIA}/pulls?state=open&per_page=100&page=2",
         [_pull(n) for n in range(101, 106)]),
    ]
    transport = _Transport(transports)
    row = portfolio_state_refresh.observe(ARKADIA, get=transport, token="x")

    assert row["open_pulls"] == 105
    assert row["observation"] == "VERIFIED"
    assert row["detail"] == ""
    assert any(url.endswith("&page=2") for url in transport.requested), (
        "a full first page must not terminate the scan"
    )


def test_a_short_first_page_stops_after_one_request():
    """Positive control: the scan must not page for ever on an ordinary repo."""
    transport = _Transport(_routes(ARKADIA, pulls=[_pull(1), _pull(2)]))
    row = portfolio_state_refresh.observe(ARKADIA, get=transport, token="x")

    assert row["open_pulls"] == 2
    assert row["observation"] == "VERIFIED"
    assert sum("state=open" in url and "/pulls" in url for url in transport.requested) == 1


def test_the_scan_ceiling_refuses_a_verified_count():
    """Fail closed at the ceiling: a floor is not a fairness input.

    Five full pages exhaust ``PULL_SCAN_PAGES``, so the true count is unknown.
    Recording that as VERIFIED would let the selection arithmetic run on a number
    nobody measured, which is the false-absence direction the guard exists to
    prevent.
    """
    transports = _routes(ARKADIA, pulls=[_pull(n) for n in range(1, 101)])
    for page in range(2, portfolio_state_refresh.PULL_SCAN_PAGES + 1):
        transports.append(
            (f"/repos/{ARKADIA}/pulls?state=open&per_page=100&page={page}",
             [_pull(page * 1000 + n) for n in range(100)])
        )
    row = portfolio_state_refresh.observe(ARKADIA, get=_Transport(transports), token="x")

    assert row["open_pulls"] == portfolio_state_refresh.PULL_SCAN_PAGES * 100
    assert row["observation"] == "PARTIAL"
    assert "floor, not a count" in row["detail"]


def test_a_truncated_pull_count_is_not_selected(state, cursor):
    """The consequence, not just the label: ``select_next`` must skip it."""
    truncated = copy.deepcopy(state)
    row = next(row for row in truncated["repositories"] if row["repository"] == ARKADIA)
    row["observation"] = "PARTIAL"
    row["detail"] = "open pulls truncated at 500; 500 is a floor, not a count"

    selection = portfolio_state.select_next(truncated, cursor)
    assert ARKADIA not in (selection["repository"],)
    assert any(ARKADIA in skipped and "PARTIAL" in skipped for skipped in selection["skipped"])


# --- 5. PARTIAL is not UNKNOWN ------------------------------------------------


def test_a_truncated_read_is_not_recorded_as_an_access_failure():
    """The measured defect: truncation and a 403 both wrote ``UNKNOWN``.

    The two states need opposite remedies -- a truncated scan means the bound is
    too low for the repository's current activity, an ``UNKNOWN`` row means the
    credential or the network failed. A single label made the ledger unable to
    say which, and ``select_next``/``drift_findings`` repeated the collapse.

    This node discriminates the two implementations: pre-repair the row read
    ``UNKNOWN`` for a read that succeeded on every field but the count.
    """
    transports = _routes(ARKADIA, pulls=[_pull(n) for n in range(1, 101)])
    for page in range(2, portfolio_state_refresh.PULL_SCAN_PAGES + 1):
        transports.append(
            (f"/repos/{ARKADIA}/pulls?state=open&per_page=100&page={page}",
             [_pull(page * 1000 + n) for n in range(100)])
        )
    row = portfolio_state_refresh.observe(ARKADIA, get=_Transport(transports), token="x")

    assert row["observation"] == "PARTIAL"
    assert row["observation"] != "UNKNOWN"
    # Everything except the count was measured, and the ledger must show it.
    assert row["head_sha"] == "a" * 40
    assert row["pushed_at"] == "2026-11-20T00:00:00Z"


def test_a_partial_row_must_name_what_was_truncated(state, cursor):
    """A PARTIAL with no detail is an unmeasured row wearing a truncation label."""
    partial = copy.deepcopy(state)
    row = next(row for row in partial["repositories"] if row["repository"] == ARKADIA)
    row["observation"] = "PARTIAL"
    row["detail"] = ""

    problems = portfolio_state.findings(partial, cursor)
    assert any("PARTIAL but detail is empty" in problem for problem in problems)


def test_a_partial_row_must_still_carry_its_measured_fields(state, cursor):
    """Truncation happens after the head is read, so the head must be present."""
    partial = copy.deepcopy(state)
    row = next(row for row in partial["repositories"] if row["repository"] == FSN)
    row["observation"] = "PARTIAL"
    row["detail"] = "open pulls truncated at 500; 500 is a floor, not a count"
    row["head_sha"] = None

    problems = portfolio_state.findings(partial, cursor)
    assert any("observation is PARTIAL but head_sha is empty" in problem
               for problem in problems)


def test_drift_names_a_truncated_live_read_differently_from_a_failed_one(state):
    """Two failure modes, two messages -- otherwise the operator cannot act."""
    truncated = copy.deepcopy(state["repositories"])
    row = next(row for row in truncated if row["repository"] == ARKADIA)
    row["observation"] = "PARTIAL"
    row["detail"] = "open pulls truncated at 500; 500 is a floor, not a count"
    truncated_problems = portfolio_state.drift_findings(state, truncated)

    failed = copy.deepcopy(state["repositories"])
    row = next(row for row in failed if row["repository"] == ARKADIA)
    row["observation"] = "UNKNOWN"
    row["detail"] = "HTTPError (HTTP 403)"
    failed_problems = portfolio_state.drift_findings(state, failed)

    assert any(ARKADIA in problem and "raise the scan bound" in problem
               for problem in truncated_problems)
    assert not any("raise the scan bound" in problem for problem in failed_problems)
    assert any(ARKADIA in problem and "unprovable" in problem
               for problem in failed_problems)


# ---------------------------------------------------------------------------
# Queue triage: a non-SUCCESS check is not automatically a branch defect.
#
# Measured 2026-11-29 on the 65 open Arkadia drafts: 23 carried a non-SUCCESS
# check, but 21 were the same external-provider workflow, 1 was a main-only gate
# whose job is *skipped* on a pull, and exactly 1 was a repository gate. A
# classifier that counts SKIPPED as a failure manufactures an alarm out of
# correct behaviour, so each polarity has its own control below.
# ---------------------------------------------------------------------------

def _check(conclusion, path=None, name="job"):
    return {"name": name, "conclusion": conclusion, "workflow_path": path}


PROVIDER = ".github/workflows/n-atlas-external-beta.yml"
GATE = ".github/workflows/mie-android-build.yml"


def test_a_skipped_check_is_not_a_failure():
    """The pre-repair shape (`conclusion != success -> red`) flags this. The
    classifier must not: a main-only gate is correctly skipped on a pull."""
    assert portfolio_state.classify_check("skipped", GATE) == "NOT_A_FAILURE"
    assert portfolio_state.classify_check("skipped", None) == "NOT_A_FAILURE"
    # Negative control: the naive predicate the repair replaces would call it red.
    assert ("skipped" != "success") is True


def test_an_external_provider_failure_is_not_attributable():
    verdict = portfolio_state.classify_pull([_check("failure", PROVIDER)])
    assert verdict["verdict"] == "EXTERNAL_PROVIDER"
    assert verdict["attributable"] is False
    assert verdict["blocking"] == []


def test_a_repository_gate_failure_is_attributable():
    verdict = portfolio_state.classify_pull([_check("failure", GATE)])
    assert verdict["verdict"] == "REPOSITORY_GATE"
    assert verdict["attributable"] is True
    assert verdict["blocking"] == [{"name": "job", "conclusion": "failure", "workflow_path": GATE}]


def test_a_failure_with_no_resolvable_workflow_is_unknown_not_attributable():
    """A failure whose run could not be resolved is not evidence either way."""
    verdict = portfolio_state.classify_pull([_check("failure", None)])
    assert verdict["verdict"] == "UNKNOWN"
    assert verdict["attributable"] is False
    # ... but it is still recorded as blocking, so it is never read as green.
    assert len(verdict["blocking"]) == 1


def test_precedence_prefers_an_attributable_defect_over_a_provider_failure():
    verdict = portfolio_state.classify_pull([
        _check("failure", PROVIDER), _check("failure", GATE), _check("success", None),
    ])
    assert verdict["verdict"] == "REPOSITORY_GATE"
    assert verdict["counts"] == {"EXTERNAL_PROVIDER": 1, "REPOSITORY_GATE": 1, "PASSED": 1}


def test_a_pull_with_no_checks_is_not_called_green():
    assert portfolio_state.classify_pull([])["verdict"] == "NO_CHECKS"


def test_a_legacy_status_failure_is_not_read_as_green():
    """A commit status carries `state`, not `conclusion`; `failure` must classify
    as a failure rather than falling through to PASSED."""
    assert portfolio_state.classify_check("failure", None) == "UNKNOWN"
    assert portfolio_state.classify_check("error", None) == "UNKNOWN"


def test_the_provider_set_is_measured_and_pinned_to_a_real_workflow():
    """Adding a workflow to the provider set is a claim; it must name a tracked
    file, and an arbitrary workflow must not be silently excused."""
    for path in portfolio_state.EXTERNAL_PROVIDER_WORKFLOWS:
        assert (ROOT / path).is_file(), f"declared provider workflow {path} is not tracked"
    # An unlisted workflow failure stays attributable.
    assert portfolio_state.classify_check("failure", ".github/workflows/anything-else.yml") == "REPOSITORY_GATE"


def test_the_refresh_classifies_a_pull_from_its_check_runs(monkeypatch):
    """`pull_checks` maps a check-run to its workflow path via the run id, and a
    legacy status is carried through so it is never read as green."""
    calls = []

    def fake_get(url, token, timeout=30.0):
        calls.append(url)
        if "/check-runs" in url:
            return {"check_runs": [
                {"name": "native-golden", "conclusion": "failure",
                 "details_url": "https://github.com/o/r/actions/runs/42/job/7"},
                {"name": "tests", "conclusion": "success",
                 "details_url": "https://github.com/o/r/actions/runs/43/job/8"},
            ]}
        if "/actions/runs/42" in url:
            return {"path": PROVIDER}
        if "/actions/runs/43" in url:
            return {"path": GATE}
        if url.endswith("/status"):
            return {"statuses": [{"context": "legacy", "state": "failure"}]}
        raise AssertionError(url)

    checks = portfolio_state_refresh.pull_checks(ARKADIA, "a" * 40, get=fake_get, token=None)
    verdict = portfolio_state.classify_pull(checks)
    assert verdict["verdict"] == "UNKNOWN"  # the legacy status has no resolvable workflow
    assert verdict["counts"]["EXTERNAL_PROVIDER"] == 1
    assert verdict["counts"]["PASSED"] == 1
    assert any("check-runs" in url for url in calls)
    assert any(url.endswith("/status") for url in calls)


def test_the_run_id_is_read_from_the_actions_url():
    assert portfolio_state_refresh._run_id(
        "https://github.com/o/r/actions/runs/123/job/456") == "123"
    assert portfolio_state_refresh._run_id("https://example.com/checks/1") is None
    assert portfolio_state_refresh._run_id(None) is None


def test_a_truncated_queue_is_marked_not_printed_as_complete(monkeypatch):
    """A floor is not a queue: a truncated scan appends an explicit marker."""
    def fake_scan(stem, get, token):
        return ([{"number": 1, "title": "t", "head": {"sha": "a" * 40}, "draft": True}], True)

    monkeypatch.setattr(portfolio_state_refresh, "_scan_open_list", fake_scan)
    monkeypatch.setattr(portfolio_state_refresh, "pull_checks",
                        lambda *a, **k: [_check("success", None)])
    rows = portfolio_state_refresh.queue(ARKADIA, token=None)
    assert rows[-1].get("truncated") is True
    assert rows[-1]["verdict"] == "UNKNOWN"
