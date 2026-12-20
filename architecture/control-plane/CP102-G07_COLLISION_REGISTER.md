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
