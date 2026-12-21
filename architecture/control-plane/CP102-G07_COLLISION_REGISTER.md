# CP102-G07 — COLLISION REGISTER

**Primary collision:** PassSpec treated as human authorization.

## Grounded state
The repository contains explicit semantics equivalent to **“Human authorization is the PassSpec”** and an execution path in which PassSpec/PatchApproval state can produce approval for the governed plan. This is a semantic collision because it collapses a structural execution envelope into human-origin authority.

## Secondary gaps
| ID | Finding | State |
|---|---|---|
| G07 | PassSpec → human authorization | 🔴 collision |
| G08 | Event-level human-origin provenance absent | 🔴 gap |
| G09 | Deliberate-origin evidence absent | 🔴 gap |
| G10 | First-class provenance state absent | 🔴 gap |
| G11 | Provenance-specific fail-closed boundary absent | 🔴 gap |
| G12 | Authority-event temporal semantics incomplete | 🟡 gap |
| G13 | Delegation lineage incomplete | 🟡 gap |
| G14 | Provenance contradiction semantics incomplete | 🟡 gap |
| G15 | Witness role without event-attestation path | 🟡 gap |
| G01 | Firebase identity boundary exists | 🟢 |
| G02 | Governance role vocabulary exists | 🟢 |
| G03 | Capability registry denies authority status | 🟢 |
| G04 | K15→K3 remains sole mutation route | 🟢 |
| G05 | Structural scope/hash/HEAD controls are strong | 🟢 |
| G16 | No alternate mutation path observed | 🟢 |
| G17 | No competing identity authority observed | 🟢 |

## Falsification state
- **F01 fires:** removing origin evidence would not remove the existing PassSpec authority dependency.
- **F02 would fire:** an additive provenance layer would not resolve the collision while PassSpec remains independently authoritative.
- **F03 remains a guard:** renaming approval semantics as provenance is not resolution.
- **F04 fires:** K3 semantics still contain PassSpec-as-human-authorization language.
- **F05 remains a guard:** successful execution cannot retrospectively create provenance.

## Resolution state
`UNRESOLVED`

No repair, mechanism selection, authorization redesign, or K15/K3 mutation has been performed by this arc.

---

## Disposition — D1 (2026-12-20)

The human sovereign approved **D1: PassSpec carries a reference to a separate,
explicit human-origin authorization record; PassSpec itself is never authorization.**

The section above is retained unmodified as the historical record of the arc that
found the collision. This section states what changed afterwards.

**What was repaired.** The governed execution path no longer treats a PassSpec as
permission. `weaver/execution_authorization.py` resolves the referenced
`ew_authorizations` row, requires its `HumanAuthorityEvent` to be human-originated,
applies expiry/revocation/delegation via `assert_dispatchable`, and compares the
authorization's scope (project, repository, session, operations, bound spec hash)
against the execution. Both boundaries call it: K15 `execute_patch` and K3
`run_transaction`. A PassSpec without a valid reference is refused with
`AUTHORIZATION_REQUIRED`.

**Falsification state, re-measured.**
- **F02 does not apply to this change.** This is not an additive provenance layer
  attached to an authoritative PassSpec. The PassSpec lost its authority role:
  permission is resolved from an independent record, and the spec is bound to that
  record by content hash.
- **F03 remains a guard and was honoured.** Nothing was renamed into resolution.
  `auto_approve_if_spec_is_authorization` was renamed to `auto_approve_derived_plan`
  *after* the enforcement existed, not instead of it.
- **F04 no longer fires** in `weaver/transaction.py` or `weaver/execution.py`: the
  "PassSpec itself is the human authorization" statements are gone.
- **F05 remains a guard.** No historical authorization record was fabricated and no
  `ew_*` row was rewritten.

**Secondary gaps, unchanged by this work.** G08 (event-level human-origin provenance),
G09 (deliberate-origin evidence), G10 (first-class provenance state) and G11
(provenance-specific fail-closed boundary) remain open. `origin="human"` is asserted by
the writer, not attested; the chain constrains who may mint an authorization and what it
covers, but it does not cryptographically prove a human decided.

**State.** `PARTIALLY RESOLVED` — the PassSpec-as-human-authorization collapse is closed
for the governed execution path (K15/K3). Attestation (G08–G11) and the
conversation→authorization transport remain open and are not claimed.

Evidence: `docs/control-plane/evidence/arkadia-one-phase6-d1-human-authorization/EVIDENCE.md`.

---

## Disposition — D2 (2026-12-20)

The human sovereign directed **D2: identity continuity — the thing authorized must
be the thing that executes** — before any authorization interface is built, so that a
human approval experience is not built on an ambiguous project-to-checkout
relationship.

Everything above is retained unmodified as the historical record. This section states
what changed afterwards.

**What was repaired.** D1 bound the *authority* of an execution but not its
*identity*: an authorization naming a project, repository and session could be executed
against a spec naming none of them, and a checkout with no resolvable origin was
skipped rather than refused. Now `PassSpec` carries `project_ref`, `repository` and
`session_ref`; the boundary requires all three and compares them against the
authorization's scope, the call-site context and the resolved checkout. A checkout with
no origin is bound by the canonical path the authorization declares and refused when it
declares none (`AUTHORIZATION_CHECKOUT_UNBOUND`). Continuity is also enforced at the
project adapter (spec vs project), at K5 (proposal vs spec) and at the session
(session vs context).

**The identity was already in the repository.** `projects`, `project_conversations`
(FK) and `project_repositories` (FK, `verified_state`) exist, and
`solspire/repository_access.py` already separated a *declaration* from a *verified
reading*. The defect was at the seam: `build_pass_spec_for_patch` wrote `project_id`
after `to_dict()`, where `PassSpec.from_dict` discarded it. D2 is continuity work, not
a new identity system — the same architectural direction as D1.

**Falsification state, re-measured.**
- **F02 does not apply.** No provenance layer was added. The spec gained identity
  fields and lost nothing; permission still comes from the authorization record.
- **F03 remains a guard and was honoured.** No existing mechanism was renamed into
  resolution. The new refusal codes name what they refuse.
- **F05 remains a guard.** No `ew_*` row was fabricated or rewritten, and no test was
  weakened to manufacture a pass: the two positive controls that broke did so because
  they granted authority for one project and executed against another.

**Secondary gaps, unchanged by this work.** G08–G11 remain open. `origin="human"` is
still asserted by the writer, not attested; nothing here is cryptographic proof of a
human action. The console still cannot create an authorization (D3).

**State.** `PARTIALLY RESOLVED` — unchanged in kind from D1, and for the same reason:
the authority collapse is closed for the governed execution path, attestation (G08–G11)
and the conversation→authorization transport remain open and are not claimed. D2 adds
that the identity an authorization names is now the identity that executes, including
for local-path checkouts, where the binding is continuity and not tamper-proofing.

---

## Disposition — D3 (2026-12-20)

The human sovereign approved **D3: the authorization capability**, with two decisions
recorded as approved: **D3-1 Govern only** (deciding requires `access_level >= 3` /
Flamekeeper; ordinary project owners gain no engineering-write authority) and
**D3-2 an additive `ew_approval_requests` table** in the canonical authority store.

Everything above is retained unmodified as the historical record.

**What was repaired.** D1 bound authority and D2 bound identity, but no human could
produce either: nothing minted an engineering authorization for a user, and nothing
recorded what a human was shown. The capability now previews a specification, persists
the exact spec and scope, and mints the authority event and authorization **from the
stored record** on an explicit decision. `subject`, `origin`, `actor`, `scope`,
`spec_hash`, `base_sha` and the checkout are all server-derived; a request cannot set
them. `origin="human"` is recorded because the server observed an authenticated
principal decide — not because a request claimed it.

**Falsification state, re-measured.**
- **F02 does not apply.** No provenance layer was added; the authorization still comes
  from an independent record, and the spec still only references it.
- **F03 remains a guard and was honoured.** No existing mechanism was renamed into
  resolution. The surface writes to the chain K15/K3 already enforce, and reuses the
  existing `Govern` policy (`has_govern_authority`) rather than declaring a second one.
- **F05 remains a guard.** No `ew_*` row was rewritten and no test was weakened. Two
  implementation defects were found by the tests and repaired (`expires_at = 0.0`
  read as "no expiry"; `sqlite3.Row` has no `.get()`).

**Secondary gaps, unchanged by this work.** G08 (event-level human-origin provenance),
G09 (deliberate-origin evidence), G10 (first-class provenance state) and G11
(provenance-specific fail-closed boundary) **remain open**. A server-recorded
`origin="human"` is not attestation: it proves this server observed an authenticated
principal perform the decision, not that a human was present, and in dev-mode the
authentication layer accepts unverified tokens. Nothing here should be read as
independently verified human identity.

**State.** `PARTIALLY RESOLVED` — unchanged in kind from D1 and D2, and for the same
reason: the authority collapse is closed for the governed execution path and the
decision is now attributable to an authenticated principal, while attestation
(G08–G11) remains open and is not claimed. The conversation→authorization transport and
execution wiring are not built (D5).
