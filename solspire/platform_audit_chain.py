"""The audit chain's digest rule, published so a product can verify it itself.

CONTRACT-02 section 5.6 rule 2 says every audit write appends "``sha256`` over
the event fields plus its predecessor's digest", and the platform exposes
``GET .../audit`` and ``GET .../audit/verification``. That is enough for the
server to check its own store. It is not enough for a *product adapter*: the
digest material was never specified, so an adapter could only report the
server's ``INTACT`` verdict, which is a claim about a store it cannot inspect.
Section 12 of the same contract asks an integrated product to evidence
"actor, action, resource, decision, timestamp and request correlation" - an
audit trail a product cannot check is evidence about the platform's word, not
about the trail.

This module states the rule once, in a form that depends on nothing but
``hashlib`` and ``json``: no database, no FastAPI, no platform import, so any
caller holding a JSON trail page - a Python service, a TypeScript adapter
reproducing the rule, this repository's proof harness - can recompute the digests
the store wrote. Cross-language equivalence is pinned by the vectors in
``tests/fixtures/audit_chain_vectors.json``.

The store keeps its own ``_audit_entry_hash``. Promoting that private copy onto
this module would be one implementation instead of two, and it is a bounded
follow-on: the file is touched by four heads of the open queue, so editing it
here would add a fifth conflict surface to the exact file every entity slice
modifies. Until then the agreement is *executed*, not assumed - the guard
reproduces every digest of a live trail and compares the two functions across a
matrix of inputs, so a drift on either side reddens the gate.

The canonical material is::

    json.dumps(material, sort_keys=True, separators=(",", ":"))

over exactly the ten keys below, with ``details`` carrying the event's details
as the *string* the store hashed. Two consequences are deliberate:

* ``details`` is hashed as text, not as a re-serialised object, so a reader must
  reproduce the writer's encoding. The writer's encoding is itself canonical -
  ``json.dumps(details or {}, sort_keys=True)`` - and is exposed here as
  :func:`canonical_details` so both sides call one function.
* ``created_at`` is hashed at full float precision. A reader that rounds it
  cannot reproduce the digest, and a digest mismatch is reported as a break
  rather than silently tolerated.

What this rule does **not** provide: the chain is tamper *evident* against an
edit, a deletion, a reordering or a removed link inside the range a caller
verifies. It is not tamper *proof* against an attacker who can rewrite the whole
chain and whom the caller has no independent reason to trust: catching that
needs an anchor the attacker cannot move (a signed head, an external witness).
:func:`verify_page` therefore reports whether the page it judged was anchored to
the chain's genesis or to a caller-supplied digest, and returns ``PARTIAL`` -
never ``INTACT`` - for a page it could not anchor. An unprovable claim is not a
clean one.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, Mapping

#: Digest algorithm. Named in the contract so a client can refuse to verify a
#: chain whose rule it does not implement.
CHAIN_ALGORITHM = "sha256"

#: Version of the *material layout* below. Any change to the key set, the key
#: names or the separators is a new version, because a client pinning version 1
#: must not silently accept a digest computed a different way.
CHAIN_MATERIAL_VERSION = 1

#: The keys of the hashed material, in no particular order (the material is
#: serialised with ``sort_keys=True``). Published so a client can assert it
#: implements the same set rather than the same spirit.
CHAIN_MATERIAL_KEYS: tuple[str, ...] = (
    "prev_hash",
    "workspace_id",
    "seq",
    "event_id",
    "actor",
    "event",
    "target",
    "details",
    "request_id",
    "created_at",
)

INTACT = "INTACT"
BROKEN = "BROKEN"
EMPTY = "EMPTY"
PARTIAL = "PARTIAL"

# Break reasons, identical to the ones the store's own walk reports
# (CONTRACT-02 section 5.6) plus the two a reader can only find for itself.
SEQUENCE_GAP = "SEQUENCE_GAP"
ENTRY_MISMATCH = "ENTRY_MISMATCH"
LINK_MISMATCH = "LINK_MISMATCH"
DETAILS_UNPARSABLE = "DETAILS_UNPARSABLE"

#: The marker ``platform_workspace_router`` emits when a stored ``details_json``
#: could not be decoded. Such an entry cannot be recomputed from the published
#: payload, so it is reported as unverifiable rather than as a break.
UNPARSED_DETAILS_MARKER = "unparsed"


def canonical_details(details: Any) -> str:
    """The exact ``details`` string that is hashed for one audit event.

    A string is taken as already-encoded (that is what the store hashed); a
    mapping is encoded with the writer's own rule.
    """
    if isinstance(details, str):
        return details
    return json.dumps(details if details is not None else {}, sort_keys=True)


def entry_digest(
    prev_hash: str | None,
    workspace_id: str,
    seq: int,
    event_id: str,
    actor: str,
    event: str,
    target: str | None,
    details: Any,
    request_id: str | None,
    created_at: float,
) -> str:
    """The chain digest of one audit entry, given its predecessor's digest."""
    material = json.dumps(
        {
            "prev_hash": prev_hash,
            "workspace_id": workspace_id,
            "seq": int(seq),
            "event_id": event_id,
            "actor": actor,
            "event": event,
            "target": target,
            "details": canonical_details(details),
            "request_id": request_id,
            "created_at": created_at,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _details_unparsable(entry: Mapping[str, Any]) -> bool:
    details = entry.get("details")
    return (
        isinstance(details, Mapping)
        and len(details) == 1
        and details.get(UNPARSED_DETAILS_MARKER) is True
    )


def _verdict(workspace_id: str, status: str, verified: int,
             first_break: dict[str, Any] | None, *, anchored: bool,
             head: dict[str, Any] | None,
             unchained_events: int | None) -> dict[str, Any]:
    return {
        "workspace_id": workspace_id,
        "algorithm": CHAIN_ALGORITHM,
        "material_version": CHAIN_MATERIAL_VERSION,
        "status": status,
        "verified_entries": verified,
        "first_break": first_break,
        "anchored": anchored,
        # Digest of the NEWEST entry verified here. It is the ``anchor_prev_hash``
        # for the next page *above* this one, and - kept by a client - the value
        # that exposes a later uniform rewrite of the whole chain.
        "head": head,
        "unchained_events": unchained_events,
    }


def verify_page(
    workspace_id: str,
    events: Iterable[Mapping[str, Any]],
    *,
    anchor_prev_hash: str | None = None,
    unchained_events: int | None = None,
) -> dict[str, Any]:
    """Verify one trail page from the published JSON alone.

    ``events`` is the ``events`` array of a ``GET .../audit`` response, in any
    order (it is sorted by ``seq`` here).

    A long trail is served **newest first**, but the chain links each entry to
    its *predecessor*, so a page can only be verified once the page below it has
    been: ``anchor_prev_hash`` is the digest of the entry immediately *older*
    than this page's oldest entry, i.e. the ``head.entry_hash`` the previous
    (older) page returned. Verified in the served order a page can never be
    anchored, and this function then reports ``PARTIAL`` rather than pretending
    otherwise. The returned ``head`` is the digest of the newest entry verified:
    pass it as the anchor for the next page up, and keep it, because it is the
    only thing that exposes a later uniform rewrite of the whole chain.

    Returns ``status`` in ``INTACT`` / ``BROKEN`` / ``EMPTY`` / ``PARTIAL``.
    ``PARTIAL`` means the page was internally consistent but could not be tied
    to the chain's beginning, which is not the same claim as ``INTACT``.
    """
    ordered = sorted(
        (dict(entry) for entry in events),
        key=lambda row: int(row["seq"]),
    )
    if not ordered:
        return _verdict(workspace_id, EMPTY, 0, None, anchored=False, head=None,
                        unchained_events=unchained_events)

    if anchor_prev_hash is not None:
        previous: str | None = anchor_prev_hash
        anchored = True
    elif int(ordered[0]["seq"]) == 1:
        previous = None
        anchored = True
    else:
        # The entry above this page is absent, so its first link is unprovable.
        previous = None
        anchored = False

    expected_seq = int(ordered[0]["seq"])
    verified = 0
    for index, entry in enumerate(ordered):
        seq = int(entry["seq"])
        if seq != expected_seq:
            return _verdict(workspace_id, BROKEN, verified, {
                "seq": seq, "reason": SEQUENCE_GAP, "expected_seq": expected_seq,
            }, anchored=anchored, head=None, unchained_events=unchained_events)
        if index > 0 or anchored:
            if (entry.get("prev_hash") or None) != previous:
                return _verdict(workspace_id, BROKEN, verified, {
                    "seq": seq, "reason": LINK_MISMATCH, "event_id": entry.get("event_id"),
                }, anchored=anchored, head=None, unchained_events=unchained_events)
        if _details_unparsable(entry):
            return _verdict(workspace_id, PARTIAL, verified, {
                "seq": seq, "reason": DETAILS_UNPARSABLE, "event_id": entry.get("event_id"),
            }, anchored=anchored, head=None, unchained_events=unchained_events)
        recomputed = entry_digest(
            entry.get("prev_hash"), workspace_id, seq, entry["event_id"],
            entry["actor_subject_ref"], entry["event_type"], entry.get("target_ref"),
            entry["details"], entry.get("request_id"), entry["created_at"],
        )
        if recomputed != entry.get("entry_hash"):
            return _verdict(workspace_id, BROKEN, verified, {
                "seq": seq, "reason": ENTRY_MISMATCH, "event_id": entry.get("event_id"),
            }, anchored=anchored, head=None, unchained_events=unchained_events)
        previous = entry["entry_hash"]
        verified += 1
        expected_seq += 1

    return _verdict(
        workspace_id, INTACT if anchored else PARTIAL, verified, None,
        anchored=anchored,
        head={"seq": int(ordered[-1]["seq"]), "entry_hash": ordered[-1]["entry_hash"]},
        unchained_events=unchained_events,
    )


def verify_trail_response(page: Mapping[str, Any], *,
                          anchor_prev_hash: str | None = None) -> dict[str, Any]:
    """Verify a ``GET .../audit`` response body as received over the wire."""
    return verify_page(
        str(page.get("workspace_id")),
        page.get("events") or (),
        anchor_prev_hash=anchor_prev_hash,
        unchained_events=page.get("unchained_events"),
    )
