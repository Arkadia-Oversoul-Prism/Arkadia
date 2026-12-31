"""CONTRACT-02 section 5.6 — can a product verify the trail it did not write?

Section 5.6 rule 2 says every audit write appends "``sha256`` over the event
fields plus its predecessor's digest", and section 12 asks an integrated product
to evidence "actor, action, resource, decision, timestamp and request
correlation". The platform shipped the chain and a server-side verdict, but the
digest rule itself was never specified, so the only available check was
``GET .../audit/verification`` - a claim about a store the product cannot
inspect. A product could report the platform's opinion of its own audit trail;
it could not verify one entry of it.

This suite judges the published rule in
:mod:`solspire.platform_audit_chain` against the real router, over HTTP, using
only the response body:

* the **agreement** property - the rule a client applies reproduces the digests
  the store wrote, for every entry, on a live workspace;
* the **independence** property - the client detects an edit to a returned page
  that the *server still reports as `INTACT`*, which is the case that proves the
  client verifier is not a restatement of the server's verdict;
* the **honesty** property - a page the client cannot anchor is `PARTIAL`, never
  `INTACT`, and a consistently rewritten chain is only caught by a head digest
  the client pinned earlier. The limit is asserted rather than papered over.

What this file does not claim: it does not make the chain tamper *proof*. A
reader with no pinned head cannot distinguish a uniformly rewritten chain from
the original, and that is stated in the module and measured here.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import sqlite3
import uuid

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from api.auth import require_auth
from solspire import platform_audit_chain as chain
from solspire import organisation_workspace_manager as store
from solspire.organisation_workspace_manager import OrganisationWorkspaceManager
from solspire.platform_workspace_router import router

PLATFORM = "/api/platform/v1"
WORKSPACES = f"{PLATFORM}/organisation-workspaces"

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "solspire" / "platform_audit_chain.py"
VECTORS = ROOT / "tests" / "fixtures" / "audit_chain_vectors.json"


@pytest.fixture
def bench(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(store, "_DB_PATH", str(tmp_path / "platform.db"))

    workspaces = OrganisationWorkspaceManager()
    workspaces.ensure_schema()

    holder: dict[str, dict] = {"current": None}
    app = FastAPI()
    app.include_router(router)

    def _identity() -> dict:
        identity = holder["current"]
        if identity is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return identity

    app.dependency_overrides[require_auth] = _identity
    client = TestClient(app)
    bench = Bench(workspaces, tmp_path / "platform.db", client, holder)
    try:
        yield bench
    finally:
        client.close()
        app.dependency_overrides.pop(require_auth, None)


class Bench:
    def __init__(self, workspaces, db_path, client, holder) -> None:
        self.workspaces = workspaces
        self.db_path = db_path
        self.client = client
        self._holder = holder
        self.owner = f"owner-{uuid.uuid4().hex[:8]}"

    def act_as(self, subject: str) -> None:
        self._holder["current"] = {"uid": subject, "email": f"{subject}@proof.invalid",
                                   "email_verified": True}

    def open_workspace(self, display_name: str = "Audit Provenance") -> str:
        self.act_as(self.owner)
        created = self.client.post(WORKSPACES, json={"display_name": display_name})
        assert created.status_code == 201, created.text
        self.workspace_id = created.json()["workspace"]["id"]
        return self.workspace_id

    def invite(self, email: str = "reviewer@proof.invalid") -> None:
        self.act_as(self.owner)
        invited = self.client.post(
            f"{WORKSPACES}/{self.workspace_id}/invitations",
            json={"email": email, "role": "MEMBER"})
        assert invited.status_code == 201, invited.text

    def trail(self, **params) -> dict:
        self.act_as(self.owner)
        response = self.client.get(f"{WORKSPACES}/{self.workspace_id}/audit", params=params)
        assert response.status_code == 200, response.text
        # Round-trip through the wire form: a client holds JSON, not Python objects.
        return json.loads(response.text)

    def server_verdict(self) -> dict:
        self.act_as(self.owner)
        response = self.client.get(f"{WORKSPACES}/{self.workspace_id}/audit/verification")
        assert response.status_code == 200, response.text
        return json.loads(response.text)

    def stored_entries(self) -> list[dict]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            return [dict(row) for row in connection.execute(
                """SELECT c.seq, c.event_id, c.prev_hash, c.entry_hash,
                          e.actor_subject_ref, e.event_type, e.target_ref,
                          e.details_json, e.request_id, e.created_at
                   FROM workspace_audit_chain c
                   JOIN workspace_audit_events e ON e.id=c.event_id
                   WHERE c.workspace_id=? ORDER BY c.seq""",
                (self.workspace_id,))]
        finally:
            connection.close()

    def execute(self, sql: str, params: tuple = ()) -> None:
        connection = sqlite3.connect(self.db_path)
        try:
            connection.execute(sql, params)
            connection.commit()
        finally:
            connection.close()


@pytest.fixture
def populated(bench):
    bench.open_workspace()
    bench.invite()
    bench.act_as(bench.owner)
    installed = bench.client.post(
        f"{WORKSPACES}/{bench.workspace_id}/product-installations",
        json={"product_id": "church-media-os"})
    assert installed.status_code == 201, installed.text
    return bench


def _rewrite(page: dict, mutate) -> dict:
    """Return a copy of a trail page with ``mutate(events)`` applied and every
    digest after the change recomputed, i.e. an internally consistent forgery."""
    events = [dict(entry) for entry in page["events"]]
    mutate(events)
    events.sort(key=lambda row: int(row["seq"]))
    previous = None
    for entry in events:
        entry["entry_hash"] = chain.entry_digest(
            entry.get("prev_hash"), page["workspace_id"], int(entry["seq"]),
            entry["event_id"], entry["actor_subject_ref"], entry["event_type"],
            entry.get("target_ref"), entry["details"], entry.get("request_id"),
            entry["created_at"])
        previous = entry["entry_hash"]
    return {**page, "events": events}


# ---------------------------------------------------------------------------
# The rule is published, not implied
# ---------------------------------------------------------------------------


def test_the_published_rule_names_its_algorithm_and_hashed_material():
    assert chain.CHAIN_ALGORITHM == "sha256"
    assert chain.CHAIN_MATERIAL_VERSION == 1
    assert set(chain.CHAIN_MATERIAL_KEYS) == {
        "prev_hash", "workspace_id", "seq", "event_id", "actor", "event", "target",
        "details", "request_id", "created_at",
    }


def test_the_rule_module_reads_nothing_a_client_does_not_have():
    """A product can only hold JSON, so the rule must not need the store."""
    source = MODULE_PATH.read_text(encoding="utf-8")
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= {"hashlib", "json", "typing", "__future__"}, imported
    spec = importlib.util.spec_from_file_location("standalone_chain", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.entry_digest(None, "ws", 1, "e", "a", "E", None, "{}", None,
                               1.5) == chain.entry_digest(None, "ws", 1, "e", "a", "E",
                                                         None, "{}", None, 1.5)


# ---------------------------------------------------------------------------
# Agreement: the rule a client applies reproduces what the store wrote
# ---------------------------------------------------------------------------


def test_a_client_reproduces_every_digest_the_store_wrote(populated):
    entries = populated.stored_entries()
    assert len(entries) >= 3, entries
    for entry in entries:
        assert chain.entry_digest(
            entry["prev_hash"], populated.workspace_id, entry["seq"], entry["event_id"],
            entry["actor_subject_ref"], entry["event_type"], entry["target_ref"],
            entry["details_json"], entry["request_id"], entry["created_at"],
        ) == entry["entry_hash"], entry["seq"]


# ---------------------------------------------------------------------------
# Independence: the client sees things the server's verdict cannot
# ---------------------------------------------------------------------------


def test_a_client_verifies_a_live_trail_from_the_response_alone(populated):
    page = populated.trail()
    verdict = chain.verify_trail_response(page)
    server = populated.server_verdict()

    assert verdict["status"] == chain.INTACT, verdict
    assert verdict["verified_entries"] == server["verified_entries"] == len(page["events"])
    assert verdict["first_break"] is None
    assert verdict["anchored"] is True
    assert verdict["head"]["seq"] == len(page["events"])


def test_an_edit_to_the_returned_page_is_caught_although_the_server_says_intact(populated):
    """The load-bearing case: the platform is healthy, the page the product holds is not."""
    page = populated.trail()
    tampered = {**page, "events": [dict(entry) for entry in page["events"]]}
    tampered["events"][-1]["details"] = {**tampered["events"][-1]["details"],
                                         "reviewer_note": "added in transit"}

    verdict = chain.verify_trail_response(tampered)
    assert verdict["status"] == chain.BROKEN, verdict
    assert verdict["first_break"]["reason"] == chain.ENTRY_MISMATCH
    assert verdict["first_break"]["seq"] == 1

    # The platform's own verdict is unchanged: this is the difference between
    # trusting a store and checking a payload.
    assert populated.server_verdict()["status"] == chain.INTACT


def test_an_actor_rewritten_in_the_response_is_caught(populated):
    page = populated.trail()
    tampered = {**page, "events": [dict(entry) for entry in page["events"]]}
    tampered["events"][0]["actor_subject_ref"] = "someone-else"

    verdict = chain.verify_trail_response(tampered)
    assert verdict["status"] == chain.BROKEN, verdict
    assert verdict["first_break"]["reason"] == chain.ENTRY_MISMATCH


def test_a_removed_link_in_the_response_is_caught(populated):
    page = populated.trail()
    tampered = {**page, "events": [dict(entry) for entry in page["events"]]}
    tampered["events"][0]["prev_hash"] = "0" * 64

    verdict = chain.verify_trail_response(tampered)
    assert verdict["status"] == chain.BROKEN, verdict
    assert verdict["first_break"]["reason"] == chain.LINK_MISMATCH


def test_a_deleted_entry_is_a_sequence_gap_not_a_silent_shorter_trail(populated):
    page = populated.trail()
    assert len(page["events"]) >= 3
    kept = [entry for entry in page["events"] if int(entry["seq"]) != 2]

    verdict = chain.verify_page(populated.workspace_id, kept)
    assert verdict["status"] == chain.BROKEN, verdict
    assert verdict["first_break"]["reason"] == chain.SEQUENCE_GAP
    assert verdict["first_break"]["seq"] == 3


def test_a_trail_verified_against_the_wrong_workspace_is_refused(populated):
    page = populated.trail()
    verdict = chain.verify_page("a-different-workspace", page["events"])
    assert verdict["status"] == chain.BROKEN, verdict
    assert verdict["first_break"]["reason"] == chain.ENTRY_MISMATCH


# ---------------------------------------------------------------------------
# Honesty: an unanchored page is partial, and a uniform rewrite needs a pinned head
# ---------------------------------------------------------------------------


def test_a_page_served_newest_first_cannot_be_anchored_until_the_page_below_it(populated):
    """The chain links backwards, so the served order is the unverifiable order."""
    newest = populated.trail(limit=1)
    assert len(newest["events"]) == 1
    assert int(newest["events"][0]["seq"]) >= 3

    partial = chain.verify_trail_response(newest)
    assert partial["status"] == chain.PARTIAL, partial
    assert partial["anchored"] is False
    assert partial["verified_entries"] == 1

    # Walk down to the genesis page, then verify upwards with each page's head.
    pages = [newest]
    cursor = newest["next_before_seq"]
    while cursor is not None:
        page = populated.trail(limit=1, before_seq=cursor)
        pages.append(page)
        cursor = page["next_before_seq"]
    assert int(pages[-1]["events"][0]["seq"]) == 1

    verdict = chain.verify_trail_response(pages[-1])
    assert verdict["status"] == chain.INTACT, verdict
    verified = verdict["verified_entries"]
    for page in reversed(pages[:-1]):
        verdict = chain.verify_trail_response(
            page, anchor_prev_hash=verdict["head"]["entry_hash"])
        assert verdict["status"] == chain.INTACT, verdict
        verified += verdict["verified_entries"]
    assert verified == len(populated.stored_entries())


def test_a_consistent_rewrite_is_invisible_to_the_page_and_caught_by_a_pinned_head(populated):
    """The documented limit, asserted: the page is self-consistent after a rewrite."""
    page = populated.trail()
    pinned_head = chain.verify_trail_response(page)["head"]

    def rewrite(events):
        events[0]["details"] = {**events[0]["details"], "display_name": "renamed"}

    forged = _rewrite(page, rewrite)

    # A page rewritten from the genesis with every digest recomputed reads clean.
    after = chain.verify_trail_response(forged)
    assert after["status"] == chain.INTACT, after
    # The head digest the client recorded earlier is what exposes it.
    assert after["head"]["entry_hash"] != pinned_head["entry_hash"]


def test_a_new_entry_is_bound_to_the_prefix_the_client_already_verified(populated):
    prefix = populated.trail()
    head = chain.verify_trail_response(prefix)["head"]

    populated.invite("second-reviewer@proof.invalid")  # appends a new chained entry
    fresh = populated.trail(limit=1)
    assert int(fresh["events"][0]["seq"]) == head["seq"] + 1

    verdict = chain.verify_trail_response(fresh, anchor_prev_hash=head["entry_hash"])
    assert verdict["status"] == chain.INTACT, verdict

    tampered = {**fresh, "events": [dict(entry) for entry in fresh["events"]]}
    tampered["events"][0]["event_type"] = "WORKSPACE_DELETED"
    refused = chain.verify_trail_response(tampered, anchor_prev_hash=head["entry_hash"])
    assert refused["status"] == chain.BROKEN, refused


def test_an_emptied_page_is_empty_and_unchained_rows_are_counted_not_a_break():
    verdict = chain.verify_page("ws", [], unchained_events=3)
    assert verdict["status"] == chain.EMPTY
    assert verdict["verified_entries"] == 0
    assert verdict["unchained_events"] == 3


def test_details_that_cannot_be_decoded_are_unverifiable_not_a_break(populated):
    page = populated.trail()
    entries = [dict(entry) for entry in page["events"]]
    entries[0]["details"] = {chain.UNPARSED_DETAILS_MARKER: True}

    verdict = chain.verify_page(populated.workspace_id, entries)
    assert verdict["status"] == chain.PARTIAL, verdict
    assert verdict["first_break"]["reason"] == chain.DETAILS_UNPARSABLE


def test_the_committed_vectors_reproduce_under_the_published_rule():
    """Cross-language conformance: a TypeScript adapter checks itself against these."""
    document = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert document["algorithm"] == chain.CHAIN_ALGORITHM
    assert document["material_version"] == chain.CHAIN_MATERIAL_VERSION
    assert set(document["material_keys"]) == set(chain.CHAIN_MATERIAL_KEYS)

    previous = None
    for vector in document["vectors"]:
        given = vector["given"]
        assert given["prev_hash"] == previous, "the vectors are one chain, not rows"
        assert chain.entry_digest(
            given["prev_hash"], given["workspace_id"], given["seq"], given["event_id"],
            given["actor"], given["event"], given["target"], given["details"],
            given["request_id"], given["created_at"],
        ) == vector["expect_entry_hash"], given["seq"]
        previous = vector["expect_entry_hash"]


def test_a_vector_with_one_altered_field_does_not_reproduce():
    document = json.loads(VECTORS.read_text(encoding="utf-8"))
    given = dict(document["vectors"][1]["given"])
    given["created_at"] = given["created_at"] + 1e-3
    assert chain.entry_digest(
        given["prev_hash"], given["workspace_id"], given["seq"], given["event_id"],
        given["actor"], given["event"], given["target"], given["details"],
        given["request_id"], given["created_at"],
    ) != document["vectors"][1]["expect_entry_hash"]


def test_an_already_encoded_details_string_is_hashed_as_text():
    """A client must not re-serialise details: the rule hashes the writer's text."""
    raw = '{"already":"encoded"}'
    assert chain.canonical_details(raw) == raw
    assert chain.canonical_details(json.loads(raw)) != raw
    document = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert document["vectors"][3]["given"]["details"] == raw
