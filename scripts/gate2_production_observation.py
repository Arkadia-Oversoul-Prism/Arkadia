#!/usr/bin/env python3
"""Gate 2 production observation harness (gate-hygiene).

Observes the live production surface and classifies each link of the chain:

    main SHA -> deployment SHA -> deployment observation -> alias binding -> UI

Read-only. Holds no Vercel credential, performs no mutation, and never prints a
token. Uses only the standard library so it runs in any sandbox.

Two oracles are used, and their limits are stated rather than glossed:

  * marker-set lineage -- discriminating source literals that survive minification.
    Asset hashes are NOT used: the build output is environment-dependent, so a hash
    match proves nothing and a mismatch proves nothing.
  * source-lineage closure -- if every candidate deployment SHA is a descendant of
    the last commit that touched the *same* frontend build input, then every
    candidate compiles byte-identical frontend source, and the artifact cannot
    discriminate between them. The alias->SHA question becomes immaterial to
    *source* lineage even though it remains unobservable.

Neither oracle may be applied to a deployment of a different application. The
root ``vercel.json`` was repointed to ``web/console`` (commit 404452e0), so the
repository now produces two frontends with disjoint build inputs and disjoint
marker sets. Comparing the marker set of one against the artifact of the other
is meaningless, and a "no markers found" result must never be reported as
agreement. The harness therefore reads which app the deployment's build input
names before it reads any marker, and refuses to claim marker agreement it did
not observe.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

# The script is executable directly (`python scripts/gate2_production_observation.py`),
# so the repository root must be importable before `scripts.*` is resolved.
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Revision semantics are shared, not restated. `compare` already fails closed on
# absent/placeholder/invalid values, so the runtime-revision boundary below cannot
# disagree with `scripts/version_reconciliation.py` about what a match means.
from scripts.version_reconciliation import (  # noqa: E402
    BLOCKED as REVISION_BLOCKED,
    MATCH as REVISION_MATCH,
    MISMATCH as REVISION_MISMATCH,
    compare as compare_revisions,
    fetch_reported_evidence,
    invalid_reported_sources,
)

REPO = "Arkadia-Oversoul-Prism/Arkadia"
ALIAS = "https://arkadia-qzu4.onrender.com/"

# The harness observes the Prism surface by default. Its closure argument is
# valid only over deployments built from the observed app's build input: a
# Console deployment shares no build input with Prism, so its ancestry says
# nothing about the Prism artifact. The historical Prism UI is archived under
# archive/frontend/arkadia-prism; its build input is read there so the Prism
# lineage stays observable after the move.
BUILD_INPUTS = ["web/public_prism/", ":!web/public_prism/dist"]

# How many newest-first pages of `/deployments` to scan for Production records.
# The endpoint is ordered by creation time across *every* environment, so on a
# busy day the record cohort (Preview + per-branch deploys) can exceed the first
# page and push Production off it: measured 2026-10-09, the newest Production
# deploy sat at index 71 of the unfiltered list, so a one-page window reported
# "no production deployment" while main *was* deployed -- the absent state, not
# the real one. Five pages (500 records) covers the observed drift; the scan
# stays bounded so the harness never walks the full history.
DEPLOYMENT_SCAN_PAGES = 5

# Every frontend the root ``vercel.json`` can be repointed at. A Production
# deployment whose environment names a project with no build input here cannot
# be placed on a build<->source lineage and must be classified, not assumed.
# The historical Prism build input lives under the archive location so its
# lineage stays observable; the console is the current canonical frontend.
KNOWN_FRONTENDS: dict[str, list[str]] = {
    "arkadia-prism": ["archive/frontend/arkadia-prism/web/public_prism/", ":!archive/frontend/arkadia-prism/web/public_prism/dist"],
    "arkadia-console": ["web/arkadia_console/", ":!web/arkadia_console/dist"],
    "console": ["web/console/", ":!web/console/dist"],
}

# Marker literals are a property of ONE application. Each app's list carries its
# own source root, its own local build directory, and its own expected polarity
# per literal (positive literals must be present, control literals absent).
# Binding each observation to the app it measures is what prevents a marker
# mismatch caused by observing a different application from reading as a defect
# in the observed one.
MARKER_APPS: dict[str, dict] = {
    "arkadia-prism": {
        "source_root": "archive/frontend/arkadia-prism/web/public_prism/src",
        "dist_root": "archive/frontend/arkadia-prism/web/public_prism/dist/assets",
        # Build-invariant HTML identity: the app's declared <title>, served
        # verbatim by the SPA shell. Used only when no deployment label names the
        # observed app (see ``detect_served_app``).
        "html_root": "archive/frontend/arkadia-prism/web/public_prism/index.html",
        "markers": {
            "separate explicit downstream stages": ("CapabilityChamber.tsx (SG-03 boundary)", True, "SG-03 chamber rewrite"),
            "separate downstream stages": ("control: pre-SG-03 wording", False, "control -- must be absent"),
            "activity-draft.v1:": ("CapabilityChamber.tsx (SG-03 draft key)", True, "SG-03"),
            "learning-activity-work-surface": ("CapabilityChamber.tsx (SG-03 testid)", True, "SG-03"),
            "sg03-contract-boundary": ("CapabilityChamber.tsx (SG-03 testid)", True, "SG-03"),
            "solspire-object-summary": ("OpportunityRadarPage", True, "Solariun radar"),
            "opportunity-radar": ("SolSpire lens registry", True, "Solariun radar route"),
            "activity-runtime-draft.v1:": ("ActivityRuntime.tsx (SG-04 draft key)", True, "SG-04"),
        },
    },
    # The console carries its own literals -- runtime strings from its source that
    # survive minification -- plus a control literal that must be absent. These
    # are the markers the harness scores when it observes the console artifact.
    "arkadia-console": {
        "source_root": "web/arkadia_console/src",
        "dist_root": "web/arkadia_console/dist/assets",
        "html_root": "web/arkadia_console/index.html",
        "markers": {
            "Protected surface": ("App.tsx auth threshold heading", True, "auth threshold"),
            "Sign in to continue": ("App.tsx auth threshold copy", True, "auth threshold"),
            "Go to sign in": ("App.tsx auth threshold link", True, "auth threshold"),
            "Reading canonical contract": ("ui.tsx loading copy", True, "console states"),
            "Human authority remains the decision boundary": ("Shell.tsx footer", True, "shell identity"),
            "Arkadia is temporarily unreachable": ("AuthContext readable() copy", True, "console identity"),
            "Enter the enterprise layer.": ("control: retired Prism SolSpire gate copy", False, "control -- must be absent"),
        },
    },
}

# The application whose marker set the default observation scores. A property of
# the default, not of any deployment: the harness resolves the observed app from
# the deployment label and scores that app's list (see ``classify_marker_oracle``).
MARKER_APP = "arkadia-prism"

# A Production record is labelled `Production`, `Production – arkadia-prism`, or
# `Production – console`. An exact-equality test admitted only the bare form, so
# once Vercel began suffixing the project name the harness matched *no*
# production deployments and reported the link as stale while a current
# deployment existed. Match the production prefix exactly -- anchored, so a
# `Preview – ...` record cannot be admitted -- and never by equality.
PRODUCTION_ENVIRONMENT_RE = re.compile(r"^Production\b")

# Backwards-compatible alias: the default app's marker list. Callers that score a
# specific app should read ``MARKER_APPS[app]["markers"]`` so the observation is
# bound to the app it measures.
MARKERS: dict[str, tuple[str, bool, str]] = MARKER_APPS[MARKER_APP]["markers"]


def app_markers(app: str | None) -> dict[str, tuple[str, bool, str]]:
    """The marker list for ``app``, or the default's when ``app`` is unknown."""
    entry = MARKER_APPS.get(app or "")
    return entry["markers"] if entry else MARKER_APPS[MARKER_APP]["markers"]


# The console is deployed under two project labels ("arkadia-console",
# "console"); both name the same application, so they share one marker list.
MARKER_APPS["console"] = MARKER_APPS["arkadia-console"]


def sh(args: list[str]) -> str:
    return subprocess.run(
        args, capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ).stdout.strip()


def repo_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def served_identity(app: str) -> str | None:
    """The app's build-invariant HTML identity -- its declared ``<title>``.

    Read from the app's own ``index.html`` so the identity cannot drift from the
    shell that is actually built. Returns ``None`` when the shell is absent or
    declares no title, which leaves that app undetectable rather than guessed.
    """
    entry = MARKER_APPS.get(app) or {}
    html_root = entry.get("html_root")
    if not html_root:
        return None
    path = os.path.join(repo_root(), html_root)
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return None
    match = re.search(r"<title>(.*?)</title>", text, re.S)
    return match.group(1).strip() if match else None


def detect_served_app(html: str) -> str | None:
    """Which application does the served HTML shell belong to?

    The deployment API used to be the only source of app identity, and it no
    longer is: the canonical runtime is Render, which publishes no deployment
    record, so ``frontend_of`` returns ``None`` and the marker oracle could never
    score the artifact it had actually fetched.

    Identity is decided by the app's declared ``<title>``, which survives
    minification and is served verbatim by the SPA shell. Exactly one app must
    match: zero matches (an error page, a cold-start holding page) or several
    (two apps sharing a title) is *undetermined*, never a guess. Aliases that
    share one marker list are deduplicated so a single app cannot look
    ambiguous.
    """
    if not html:
        return None
    matches: list[str] = []
    seen: set[int] = set()
    for app, entry in MARKER_APPS.items():
        if id(entry) in seen:
            continue
        seen.add(id(entry))
        title = served_identity(app)
        if title and f"<title>{title}</title>" in html:
            matches.append(app)
    return matches[0] if len(matches) == 1 else None


def resolve_main() -> str:
    return sh(["git", "rev-parse", "origin/main"])


def frontend_of(environment: str) -> str | None:
    """Which frontend does a ``Production – <project>`` record name?

    The project suffix is the only app identity the deployment API exposes, so it
    is read from the label rather than inferred from the marker set. A record with
    no known project suffix returns ``None``: its app is undetermined, and an
    undetermined app cannot be scored against any marker set.
    """
    # Split on the label separator (en/em dash, or a spaced hyphen) -- never on a
    # bare hyphen, which is part of project names like ``arkadia-prism``.
    parts = re.split(r"\s+[\u2013\u2014]\s+|\s+-\s+", environment.strip())
    if len(parts) < 2:
        return None
    project = parts[-1].strip().lower()
    return project if project in KNOWN_FRONTENDS else None


def last_build_input_commit(app: str = MARKER_APP) -> tuple[str, str, str]:
    """Last commit that touched the build input of ``app``.

    Scoped to one app: the two frontends have disjoint inputs, so a commit that
    rebuilt Console is not evidence about Prism source and vice versa.
    """
    out = sh(["git", "log", "-1", "--format=%H|%ci|%s", "--", *KNOWN_FRONTENDS[app]])
    sha, date, subject = out.split("|", 2)
    return sha, date, subject


def is_ancestor(ancestor: str, descendant: str) -> bool:
    return (
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", ancestor, descendant],
            capture_output=True,
            cwd=repo_root(),
        ).returncode
        == 0
    )


def production_deployments(payload, limit: int) -> list[dict]:
    """Filter a ``/deployments`` response to Production records.

    ``environment`` in a record is capitalized and may carry a project suffix
    (``Production – arkadia-prism``), so it is matched on the production prefix
    rather than by equality: an equality test admits only the bare form and
    silently drops the rest. A record is accepted only when it names a full
    40-char source SHA, so a truncated or absent ``sha`` cannot be compared as
    if it were identity.
    """
    return production_deployments_within(payload, limit, limit)


def production_deployments_within(payload, limit: int, scan_ceiling: int) -> list[dict]:
    """As ``production_deployments``, but also proves the ``limit`` was drawn from
    a deep-enough window.

    Returns ``[]`` when fewer than ``scan_ceiling`` records were supplied *and*
    no Production record was found: the window is exhausted, so the caller
    cannot distinguish "no production deployment" from "one sits past the
    window it fetched". Reporting ``[]`` there would let the harness print the
    absent boundary while a current deployment exists -- the exact defect this
    predicate guards, now one layer up from the label match.
    """
    if not isinstance(payload, list):
        return []
    if len(payload) < scan_ceiling and not any(
        PRODUCTION_ENVIRONMENT_RE.match(d.get("environment", ""))
        for d in payload
        if isinstance(d, dict)
    ):
        return []
    out = [
        d
        for d in payload
        if isinstance(d, dict)
        and isinstance(d.get("environment"), str)
        and PRODUCTION_ENVIRONMENT_RE.match(d["environment"])
        and re.fullmatch(r"[0-9a-f]{40}", d.get("sha") or "")
    ]
    return out[:limit]


def classify_deployment_identity(main_sha: str, prod: list[dict]) -> str:
    """Is the newest Production deployment's source SHA the current main?

    The question is *whether the deploy names main*, not *whether a deploy
    exists*. Deployments on record are older than main whenever main has moved
    since the last successful production build, so a false answer is the normal
    state and must read as a stale deploy -- not as a missing link.
    """
    if not prod:
        return "UNKNOWN"
    return "VERIFIED" if prod[0].get("sha") == main_sha else "STALE"


# The canonical runtime publishes no provider deployment record (ADR-016: the
# reconciled deployment is the Render service, not the retired Vercel project),
# so the record-based boundary above can only ever answer UNKNOWN for it. The
# runtime does publish its own exact source revision at ``GET /api/version``.
# That is a *separate* link about a *separate* system, so it is classified as its
# own boundary rather than folded into the record one -- two systems sharing one
# verdict is how a stale record and a current runtime came to look identical.
RUNTIME_REVISION_BOUNDARY = "main -> canonical runtime revision"
RUNTIME_REVISION_TIMEOUT = 15.0


def read_runtime_revision(base_url: str = ALIAS) -> dict:
    """Read the canonical runtime's revision evidence from ``GET /api/version``.

    Returns the shared reader's evidence plus the two facts this boundary needs:
    the URL actually read, and the names of any revision source carrying an
    unusable value. Read-only and credential-free.
    """
    evidence = dict(fetch_reported_evidence(base_url, RUNTIME_REVISION_TIMEOUT))
    evidence["url"] = base_url.rstrip("/") + "/api/version"
    evidence["invalid_sources"] = invalid_reported_sources(evidence.get("sources") or {})
    return evidence


def classify_runtime_revision(main_sha: str, evidence: dict | None) -> str:
    """Classify ``main -> canonical runtime revision`` from ``GET /api/version``.

    Precedence mirrors ``scripts/version_reconciliation.py`` exactly, because a
    second copy of these rules would be free to drift from the one the repository
    already tests:

    * unreadable endpoint -> ``BLOCKED``;
    * two valid sources that disagree -> ``UNKNOWN`` (fail closed, never a pass);
    * an unusable value in a reported source -> ``UNKNOWN``;
    * equal valid revisions -> ``VERIFIED``; differing valid revisions -> ``DRIFT``,
      naming both SHAs.

    A matching revision is necessary evidence of source<->runtime consistency. It
    is not proof the application works, and it is not deployment acceptance.
    """
    if evidence is None:
        return "UNKNOWN (runtime revision not read)"
    if evidence.get("verdict_hint") == REVISION_BLOCKED:
        return "BLOCKED (GET /api/version unreadable)"
    if evidence.get("conflict"):
        return "UNKNOWN (revision_conflict: the runtime reports contradictory sources)"
    invalid = evidence.get("invalid_sources") or []
    if invalid:
        return f"UNKNOWN (invalid revision source: {', '.join(invalid)})"

    reported = evidence.get("revision")
    verdict = compare_revisions(main_sha, reported)
    if verdict == REVISION_MATCH:
        return "VERIFIED (source_revision == main)"
    if verdict == REVISION_MISMATCH:
        return f"DRIFT (main {main_sha[:12]} != reported {str(reported)[:12]})"
    return "UNKNOWN (no usable source_revision reported)"


def lineage_closed(closure: list[dict]) -> bool:
    """True only when every candidate was checked *and* is a descendant."""
    return bool(closure) and all(c.get("descendant_of_last_build_input") for c in closure)


def classify_source_lineage(closure: list[dict], stale: list[str], prod: list[dict]) -> str:
    """Do all candidate deployments compile identical frontend source?

    "Closed" means every candidate is a descendant of the last commit that
    touched a frontend build input -- so the artifact cannot discriminate
    between them, and the alias->SHA question is immaterial to *source*
    lineage. A candidate that does not exist locally cannot be checked and
    therefore cannot close the argument.

    Source closure is *not* a marker observation. It says every candidate would
    compile the same literals; it does not say any of those literals was read
    from a served artifact. Claiming "marker set matches" from closure alone is
    the defect this repairs: the verdict must name only what was observed.
    """
    if not prod or not closure or any(c.get("descendant_of_last_build_input") is None for c in closure):
        return "UNKNOWN"
    if lineage_closed(closure) and not stale:
        return "VERIFIED (source closed; marker set NOT observed)"
    return "UNKNOWN"


def classify_marker_oracle(app: str | None, observed: dict[str, int] | None, stale: list[str], markers: dict | None = None) -> str:
    """Did the harness actually read a marker set off a served artifact?

    ``app`` is the application the served artifact belongs to (from the
    deployment label), or ``None`` when it could not be determined. ``observed``
    is the per-marker occurrence count taken from the fetched document, or
    ``None`` when nothing was fetched. ``markers`` is the marker list to score
    against; it defaults to the observed app's own list.

    Each app has its OWN marker list (``MARKER_APPS``): the literals are a
    property of that application, and scoring one app's artifact against another
    app's literals is a category error. An artifact belonging to an app with no
    declared marker list cannot be scored at all.

    Agreement additionally requires a positive reading -- an entirely absent
    marker set is evidence that the artifact is not this app, never evidence that
    it agrees. Without these distinctions an absent app and a correct app
    produced the same verdict, which is exactly how a false ``VERIFIED`` was
    reachable.

    Each literal carries an expected polarity (``markers[literal][1]``): positive
    literals must be present, control literals must be absent. A marker violates
    when its reading disagrees with that polarity. Scoring controls as if they
    were positive -- the earlier ``count > 0`` test -- marked a *correct* control
    (reading 0) as absent and returned a false ``CONTRADICTED`` on a sound
    artifact.
    """
    if app is None:
        return f"NOT OBSERVED (served app undetermined; markers describe '{MARKER_APP}')"
    if app not in MARKER_APPS:
        return f"NOT OBSERVED (artifact is '{app}'; no marker list is declared for that app)"
    markers = markers if markers is not None else MARKER_APPS[app]["markers"]
    if observed is None:
        return "UNKNOWN (no artifact fetched)"
    if stale:
        return "UNKNOWN (marker list stale: literals absent from source)"
    if not observed:
        return "UNKNOWN (no markers read)"
    # A reading whose literals are not this app's marker set cannot be scored
    # against it: that is the category error (one app's artifact, another app's
    # literals), not a divergence in the observed app.
    if set(observed) - set(markers):
        return f"NOT OBSERVED (reading is not '{app}'s marker set)"
    violation = sorted(
        k for k, v in observed.items() if (v == 0) != (not markers[k][1])
    )
    if not violation:
        return "VERIFIED (marker set observed in served artifact)"
    return f"CONTRADICTED (markers absent from served artifact: {', '.join(violation)})"


def classify_sg04(app: str | None, app_for_surface: str, in_source: bool, in_artifact: int | None) -> dict:
    """Whether the SG-04 surface can be scored against the observed artifact.

    The SG-04 literals are ``app_for_surface``'s; a deployment of another app,
    or an undetermined app, has no such surface. Scoring it anyway yields
    ``regression: true`` on an artifact that was never evaluable -- a phantom
    regression.

    ``in_artifact is None`` means no artifact was fetched at all, which is
    distinct from a fetched artifact in which the literal reads 0 times. The
    latter is a real absence and still scores; the former is an absence of
    observation and must not. The caller therefore passes ``None`` -- never a
    defaulted 0 -- when the artifact was not read.
    """
    evaluable = app == app_for_surface and in_artifact is not None
    return {
        "in_source": in_source,
        "in_deployed_artifact": in_artifact,
        "evaluable": evaluable,
        "regression": bool(in_source and in_artifact == 0) if evaluable else None,
    }


def api(path: str, token: str | None):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "arkadia-gate2-observation",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"__error__": f"HTTP {e.code}"}
    except Exception as e:  # network boundary
        return {"__error__": type(e).__name__}


def fetch_deployments(token: str | None) -> tuple[list, str | None]:
    """Fetch the newest-first deployment window, paging until enough records.

    ``/deployments`` is ordered by creation time across every environment and is
    paginated. A fixed single-page window therefore reports "no production
    deployment" whenever the Preview/branch cohort pushes the newest Production
    record past it -- measured 2026-10-09 at index 71. Page until a Production
    record appears, ``DEPLOYMENT_SCAN_PAGES`` is reached, or the server runs out
    of pages. The window stays bounded; the full history is never walked.
    """
    collected: list = []
    for page in range(1, DEPLOYMENT_SCAN_PAGES + 1):
        chunk = api(f"/deployments?per_page=100&page={page}", token)
        if not isinstance(chunk, list):
            return collected, "deployment list unavailable"
        collected.extend(chunk)
        if any(
            isinstance(d, dict) and PRODUCTION_ENVIRONMENT_RE.match(d.get("environment", ""))
            for d in collected
        ):
            break
        if len(chunk) < 100:
            break
    return collected, None


# The canonical runtime serves the SPA at ``/`` only for browser navigations:
# ``api/main.py::root`` returns the SPA when the request carries an HTML Accept
# header and the historical liveness JSON otherwise. The alias observation must
# therefore claim to be a browser, or it reads the JSON, finds no ``assets/``
# reference, and reports ``manifest: none`` -- an artifact it never observed.
# (Vercel rewrote every path to ``index.html``, which is why the missing header
# went unnoticed until the runtime moved to Render.)
BROWSER_ACCEPT = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"

# A provider boot page is only identifiable by its *body*, and an error response's
# body used to be discarded, so every non-200 was an opaque status. Keep a bounded
# slice instead: enough to read a holding page, never enough to buffer an arbitrary
# error document.
ERROR_BODY_LIMIT = 64 * 1024

# Render answers with a holding page -- HTTP 503, titled "Application loading" --
# while a sleeping instance boots. That is a transient provider state, not evidence
# about the application: measured 2026-11-22, the canonical alias answered 503 with
# that page and then 200 with ``source_revision`` equal to main within a minute. A
# single-shot status check therefore reported ``alias reachable := FAILED`` for a
# healthy deployment -- the wrong direction for a boundary whose job is to detect a
# *missing* deployment, because an alarm that rings on every cold start stops
# discriminating. Wait out a bounded warm-up, then classify what is left.
COLD_START_MARKER = "Application loading"
ALIAS_WARMUP_ATTEMPTS = 6
ALIAS_WARMUP_DELAY = 10.0


def head(url: str, accept: str | None = None) -> dict:
    """Observe a URL without following redirects."""
    headers = {"User-Agent": "arkadia-gate2-observation"}
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, method="GET", headers=headers)

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=30) as r:
            return {"status": r.status, "headers": {k.lower(): v for k, v in r.headers.items()}, "body": r.read()}
    except urllib.error.HTTPError as e:
        try:
            body = e.read(ERROR_BODY_LIMIT)
        except Exception:
            body = b""
        return {
            "status": e.code,
            "headers": {k.lower(): v for k, v in (e.headers or {}).items()},
            "body": body,
            "location": (e.headers or {}).get("Location"),
        }
    except Exception as e:
        return {"status": None, "error": type(e).__name__, "body": b""}


def is_cold_start(obs: dict) -> bool:
    """Whether an observation is a provider boot page rather than the application.

    Restricted to 503, the status actually measured for Render's boot page. A 5xx
    without the boot marker is not warming -- it is a failure, and widening this
    predicate would let a real outage be classified as transient.
    """
    if obs.get("status") != 503:
        return False
    body = obs.get("body") or b""
    text = body.decode("utf-8", "ignore") if isinstance(body, (bytes, bytearray)) else str(body)
    return COLD_START_MARKER in text


def classify_alias(obs: dict) -> str:
    """Classify the alias observation.

    ``BLOCKED`` for a boot page is deliberate: the alias *is* answering, but the
    application is not observable yet, so neither "reachable" nor "failed" is
    supported by the evidence. A non-200 that is not a boot page is a real failure.
    """
    status = obs.get("status")
    if status == 200:
        return "VERIFIED"
    if is_cold_start(obs):
        return "BLOCKED (provider boot page: deployment warming)"
    return "FAILED"


def observe_alias(
    url: str = ALIAS,
    attempts: int = ALIAS_WARMUP_ATTEMPTS,
    delay: float = ALIAS_WARMUP_DELAY,
    fetch=None,
    sleep=time.sleep,
) -> tuple[dict, list]:
    """Observe the alias, waiting out a bounded provider cold start.

    Returns the last observation and every status observed, so the record states
    how many attempts a verdict rests on. Stops at the first answer that is not a
    boot page: a 200 is the steady state, and any other response is a real answer
    that further waiting would only delay.
    """
    fetch = fetch or (lambda target: head(target, BROWSER_ACCEPT))
    obs = fetch(url)
    statuses = [obs.get("status")]
    for _ in range(max(0, attempts - 1)):
        if obs.get("status") == 200 or not is_cold_start(obs):
            break
        sleep(delay)
        obs = fetch(url)
        statuses.append(obs.get("status"))
    return obs, statuses


def markers_in(text: str, app: str = MARKER_APP) -> dict[str, int]:
    return {m: text.count(m) for m in MARKER_APPS[app]["markers"]}


def source_markers_present(app: str = MARKER_APP) -> dict[str, bool]:
    """Confirm each literal still exists in the working tree, so a stale list is
    detected rather than silently trusted.

    Scoped to ``app``'s source root: the Prism source lives under the archive
    location, the console under ``web/arkadia_console``. A literal gone from its
    own app's source makes *that* app's marker list stale.
    """
    root = repo_root()
    source_root = os.path.join(root, MARKER_APPS[app]["source_root"])
    present = {}
    for literal, (_prov, _expected, _note) in MARKER_APPS[app]["markers"].items():
        hit = False
        for dirpath, _dirnames, filenames in os.walk(source_root):
            for fn in filenames:
                if not fn.endswith((".ts", ".tsx")):
                    continue
                try:
                    with open(os.path.join(dirpath, fn), encoding="utf-8", errors="ignore") as fh:
                        if literal in fh.read():
                            hit = True
                            break
                except OSError:
                    continue
            if hit:
                break
        present[literal] = hit
    return present


def local_bundle_markers(app: str = MARKER_APP) -> dict[str, int] | None:
    """Marker set from a local build of ``app``, if one exists. Optional
    corroboration only."""
    dist = os.path.join(repo_root(), MARKER_APPS[app]["dist_root"])
    if not os.path.isdir(dist):
        return None
    chunks = []
    for fn in os.listdir(dist):
        if fn.endswith(".js"):
            with open(os.path.join(dist, fn), encoding="utf-8", errors="ignore") as fh:
                chunks.append(fh.read())
    if not chunks:
        return None
    return markers_in("".join(chunks), app)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit machine-readable output")
    ap.add_argument("--limit", type=int, default=12, help="production deployments to inspect")
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or os.environ.get("github_token")
    report: dict = {"boundaries": {}, "markers": {}}

    # ---- link 1: current main ------------------------------------------------
    main_sha = resolve_main()
    report["main_sha"] = main_sha
    report["boundaries"]["current main resolved"] = "VERIFIED" if re.fullmatch(r"[0-9a-f]{40}", main_sha) else "UNKNOWN"

    # ---- link 2: deployment identity ----------------------------------------
    # Fetch UNFILTERED. The server-side `?environment=Production` predicate
    # matches the bare label only and returns a different (older) cohort than the
    # project-suffixed `Production – arkadia-prism` records, so a filtered query
    # can never see the newest Production deployment. Filter client-side, over a
    # paged window wide enough that the Preview/branch cohort cannot push the
    # newest Production record past it (see DEPLOYMENT_SCAN_PAGES).
    deps, deps_err = fetch_deployments(token)
    if deps_err is not None:
        report["boundaries"]["main -> deployment identity"] = "BLOCKED"
        report["deployments_error"] = deps_err
        prod = []
    else:
        prod = production_deployments_within(
            deps, args.limit, max(args.limit * 5, 50)
        )
        report["boundaries"]["main -> deployment identity"] = classify_deployment_identity(main_sha, prod)
    report["production_deployments"] = [
        {"id": d["id"], "sha": d["sha"], "created_at": d["created_at"], "ref": d.get("ref")} for d in prod
    ]
    report["newest_production_sha"] = prod[0]["sha"] if prod else None
    report["newest_production_created_at"] = prod[0]["created_at"] if prod else None

    # ---- link 2b: canonical runtime revision (ADR-016) ----------------------
    # The record-based link above describes the retired Vercel project, which the
    # canonical Render runtime does not publish. Ask the runtime itself for the
    # revision it is running. This is kept as its own boundary: a GitHub record and
    # a running process are different systems, and only one of them is canonical.
    runtime_revision = read_runtime_revision(ALIAS)
    report["runtime_revision"] = {
        "url": runtime_revision.get("url"),
        "verdict_hint": runtime_revision.get("verdict_hint"),
        "reported": runtime_revision.get("revision"),
        "conflict": bool(runtime_revision.get("conflict")),
        "invalid_sources": runtime_revision.get("invalid_sources") or [],
        "sources": runtime_revision.get("sources") or {},
    }
    report["boundaries"][RUNTIME_REVISION_BOUNDARY] = classify_runtime_revision(
        main_sha, runtime_revision
    )

    # ---- link 3: deployment-specific observation ----------------------------
    # The deployment-specific host is published on the deployment *status*, not on
    # the deployment record itself, and its hostname is a provider hash -- it is
    # not derivable from the deployment id. Read it; never guess it.
    dep_url = None
    if prod:
        statuses = api(f"/deployments/{prod[0]['id']}/statuses", token)
        if isinstance(statuses, list):
            for st in statuses:
                if st.get("environment_url"):
                    dep_url = st["environment_url"]
                    break
    report["deployment_url"] = dep_url
    if dep_url:
        obs = head(dep_url)
        report["deployment_url_status"] = obs.get("status")
        loc = obs.get("location") or ""
        report["deployment_url_location"] = loc[:120]
        report["boundaries"]["deployment build output observed"] = (
            "VERIFIED" if obs.get("status") == 200 else "BLOCKED"
        )
        if obs.get("status") in (301, 302, 303, 307, 308):
            report["deployment_url_ssologin"] = "vercel.com/sso" in loc or "/sso-api" in loc
    else:
        report["boundaries"]["deployment build output observed"] = "UNKNOWN"

    # ---- link 4: alias observation ------------------------------------------
    # Fetch as a browser (HTML Accept): the canonical runtime serves the SPA only
    # to browser navigations, so an unspecified Accept reads the liveness JSON.
    # Bounded warm-up: a sleeping instance answers a provider boot page, which is
    # not evidence about the application (see ``observe_alias``).
    alias, alias_attempts = observe_alias()
    report["alias_status"] = alias.get("status")
    report["alias_attempts"] = alias_attempts
    report["boundaries"]["alias reachable"] = classify_alias(alias)
    html = alias.get("body", b"").decode("utf-8", "ignore")
    assets = sorted(set(re.findall(r"assets/index-[A-Za-z0-9_-]+\.(?:js|css)", html)))
    report["alias_assets"] = assets
    report["alias_headers"] = {
        k: alias.get("headers", {}).get(k)
        for k in ("age", "last-modified", "x-vercel-cache", "x-vercel-id", "etag")
        if alias.get("headers", {}).get(k)
    }

    # The observed Production deployment names its app in the environment label.
    # Resolve it BEFORE any classifier reads it: the marker set, the SG-04 verdict
    # and the source-lineage closure are all scoped to the observed app, and a read
    # that precedes this write sees ``None`` for every deployment -- collapsing the
    # evaluable branches so a genuine regression can never be reported.
    # The observed app is named by the deployment label when a record exists. The
    # canonical runtime (Render) publishes no deployment record, so fall back to
    # the *served artifact's* build-invariant identity rather than leaving the app
    # undetermined -- an undetermined app cannot be scored, which read as "no
    # marker set observed" even though the artifact was fetched successfully.
    deployed_app = (frontend_of(prod[0]["environment"]) if prod else None) or detect_served_app(html)
    report["deployed_app"] = deployed_app

    # ---- link 5: marker-set lineage -----------------------------------------
    # Score the artifact against the marker list of the app it actually belongs
    # to. If the app is undetermined or has no declared list, no artifact is
    # fetched for scoring and the oracle reports NOT OBSERVED rather than a
    # category-error zero reading.
    scorers = app_markers(deployed_app)
    observed_app = deployed_app if deployed_app in MARKER_APPS else None
    js = next((a for a in assets if a.endswith(".js")), None)
    if js and observed_app:
        bundle = head(ALIAS + js)
        text = bundle.get("body", b"").decode("utf-8", "ignore")
        report["alias_bundle"] = js
        report["alias_bundle_bytes"] = len(bundle.get("body", b""))
        report["markers"]["deployed"] = markers_in(text, observed_app)
        report["markers"]["deployed_total"] = sum(report["markers"]["deployed"].values())

    present = source_markers_present(observed_app) if observed_app else {m: False for m in scorers}
    report["markers"]["source_literal_present"] = present
    stale = [m for m, (_, expected, _) in scorers.items() if expected and not present[m]]
    report["markers"]["stale_list"] = stale

    lb = local_bundle_markers(observed_app) if observed_app else None
    if lb is not None:
        report["markers"]["local_build"] = lb

    # SG-04 regression: expected in source, absent from artifact. Read the
    # artifact-derived count with no default so an unobserved artifact stays
    # ``None`` (nothing was read) rather than collapsing to 0 (an absent literal).
    dep_m = report["markers"].get("deployed")
    report["sg04"] = classify_sg04(
        observed_app,
        MARKER_APP,
        present.get("activity-runtime-draft.v1:", False),
        None if dep_m is None else dep_m.get("activity-runtime-draft.v1:", 0),
    )
    sg04_src = report["sg04"]["in_source"]
    sg04_dep = report["sg04"]["in_deployed_artifact"]

    # ---- link 6: source-lineage closure -------------------------------------
    # The closure argument is only meaningful over the observed app's build input.
    app_for_closure = deployed_app or MARKER_APP
    if deployed_app is None and prod:
        report["deployed_app_error"] = (
            f"environment '{prod[0]['environment']}' names no known frontend and "
            "the served shell carries no declared identity; "
            "build<->source lineage cannot be scoped"
        )
    last_sha, last_date, last_subject = last_build_input_commit(app_for_closure)
    report["last_build_input_commit"] = {
        "app": app_for_closure, "sha": last_sha, "date": last_date, "subject": last_subject
    }
    closure = []
    for d in prod:
        sha = d["sha"]
        # A candidate that is not in the local object store cannot be tested;
        # record that as unproven (None) rather than False, so a missing object
        # is not silently read as "diverged" or as "closed".
        checked = subprocess.run(
            ["git", "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True, cwd=repo_root()
        ).returncode == 0
        closure.append({
            "sha": sha,
            "descendant_of_last_build_input": is_ancestor(last_sha, sha) if checked else None,
        })
    report["source_lineage_closure"] = closure
    all_closure = lineage_closed(closure)
    report["source_lineage_closed"] = all_closure

    # If every candidate compiles identical frontend source, the artifact cannot
    # discriminate between them -- so alias->SHA is immaterial to source lineage.
    report["boundaries"]["alias -> deployment SHA binding"] = (
        "UNKNOWN (immaterial: all candidates share frontend source)" if all_closure else "UNKNOWN"
    )
    report["boundaries"]["build <-> source lineage"] = classify_source_lineage(closure, stale, prod)
    # Pass the app identity through unchanged. ``None`` means no Production
    # deployment was observable, so there is no artifact to score and the
    # classifier must report NOT OBSERVED. Coercing it to MARKER_APP here made
    # the classifier's undetermined branch unreachable and let an unobserved
    # artifact be reported as CONTRADICTED -- the same category error this
    # harness was repaired to remove.
    report["boundaries"]["marker-set oracle"] = classify_marker_oracle(
        report.get("deployed_app"),
        report["markers"].get("deployed"),
        stale,
    )
    report["boundaries"]["browser-rendered UI correctness"] = "UNKNOWN"
    report["boundaries"]["production acceptance"] = "NOT CLAIMED (human authority)"

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
        return 0

    # ---- human-readable glance ----------------------------------------------
    print("ARKADIA ENGINEERING -- GATE-02 PRODUCTION OBSERVATION")
    print("=" * 62)
    print(f"main SHA                : {main_sha}")
    if prod:
        print(f"newest Production deploy: {prod[0]['sha'][:12]}  id={prod[0]['id']}  {prod[0]['created_at']}")
        print(f"  deploy SHA == main    : {prod[0].get('sha') == main_sha}"
              + ("" if prod[0].get("sha") == main_sha else "  (deploy predates main -> STALE)"))
    else:
        print(f"newest Production deploy: UNAVAILABLE {report.get('deployments_error', '')}")
    print()
    print("CANONICAL RUNTIME REVISION (ADR-016: Render is the reconciled deployment)")
    rr = report["runtime_revision"]
    print(f"  {rr['url']} -> {rr['verdict_hint'] or 'unreadable'}")
    print(
        f"  reported source_revision: "
        f"{rr['reported'] if rr['reported'] is not None else 'absent'}"
        + (f"   (revision_conflict: {rr['conflict']})" if rr["conflict"] else "")
    )
    print(f"  {RUNTIME_REVISION_BOUNDARY}: {report['boundaries'][RUNTIME_REVISION_BOUNDARY]}")
    print("  note: a matching revision is necessary evidence of source<->runtime")
    print("        consistency -- not proof the application works, not acceptance.")
    print()
    print("ALIAS OBSERVATION")
    print(f"  {ALIAS} -> HTTP {report['alias_status']}")
    if len(report.get("alias_attempts") or []) > 1:
        print(f"    attempts: {report['alias_attempts']} (bounded warm-up: a provider"
              " boot page is not an application answer)")
    if report["boundaries"].get("alias reachable", "").startswith("BLOCKED"):
        print("    deployment is warming, not proven unreachable -- the application"
              " is not observable yet")
    for k, v in report["alias_headers"].items():
        print(f"    {k}: {v}")
    print(f"  manifest: {', '.join(assets) or 'none'}")
    if "alias_bundle" in report:
        print(f"  bundle  : {report['alias_bundle']} ({report['alias_bundle_bytes']} bytes)")
    if dep_url:
        print(f"  deployment-specific URL -> HTTP {report.get('deployment_url_status')}"
              + (" (SSO redirect)" if report.get("deployment_url_status") != 200 else ""))
    print()
    print("MARKER-SET LINEAGE (literal : deployed / expected)")
    print(f"  artifact app: {report.get('deployed_app') or 'UNDETERMINED'}"
          f"   scoring against: {observed_app or 'no declared marker list'}")
    if dep_m is None:
        print("  no artifact fetched -> no marker set read (NOT OBSERVED);")
        print("     absence of a fetch is not a zero reading, so no literal is scored.")
    else:
        for literal, (prov, expected, note) in scorers.items():
            d = dep_m.get(literal, 0)
            flag = ""
            if expected and d == 0:
                flag = "  <-- ABSENT"
            if not expected and d:
                flag = "  <-- UNEXPECTED"
            print(f"  {literal:<46} {d}  ({'expect>0' if expected else 'expect 0'}){flag}")
    if lb is not None and dep_m is not None:
        match = all(lb.get(k, 0) == dep_m.get(k, 0) for k in scorers)
        print(f"  local build marker set matches deployed: {match}")
    if stale:
        print(f"  !! STALE marker list -- literals gone from source: {stale}")
    print()
    print("SOURCE-LINEAGE CLOSURE")
    print(f"  last commit touching a frontend build input: {last_sha[:12]}  {last_date}")
    print(f"    {last_subject}")
    print(f"  all {len(closure)} candidate Production SHAs are its descendants: {all_closure}")
    unchecked = [c["sha"][:12] for c in closure if c.get("descendant_of_last_build_input") is None]
    if unchecked:
        print(f"  !! {len(unchecked)} candidate SHA(s) not in local object store, unproven: {unchecked}")
    if all_closure:
        print("  => every candidate compiles byte-identical frontend source;")
        print("     the artifact cannot discriminate between them, so alias->SHA")
        print("     is immaterial to source lineage even though it is unobservable.")
    print()
    print("SG-04 REGRESSION")
    if not report["sg04"]["evaluable"]:
        if report.get("deployed_app") != MARKER_APP:
            app_label = (
                f"the '{report.get('deployed_app')}' app, which has no SG-04 surface"
                if report.get("deployed_app") else
                "the served app is undetermined"
            )
            print(f"  in source: {sg04_src}   NOT EVALUABLE: score against {app_label}.")
        else:
            print(f"  in source: {sg04_src}   NOT EVALUABLE: no artifact was observed"
                  " (marker read is 0 because nothing was fetched, not because the"
                  " surface is absent).")
    else:
        print(f"  in source: {sg04_src}   in deployed artifact: {sg04_dep}"
              f"   => REGRESSION: {report['sg04']['regression']}")
    print()
    print("BOUNDARY CLASSIFICATION")
    for k, v in report["boundaries"].items():
        print(f"  {k:<42} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
