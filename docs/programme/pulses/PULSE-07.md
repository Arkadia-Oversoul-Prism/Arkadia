<!-- Extracted verbatim from p818 (docs/programme/ARK-ECOSYSTEM-001-REGISTER.md), the branch that owns this pulse.
     Append-only: later pulses must not edit this file. -->

## Pulse 07 — platform error contract (CONTRACT-02 section 6) — 2026-12-27

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 07
**SANDBOX:** fresh automation session (no pre-cloned state; the three repositories and all six open
PRs were re-read from GitHub before any work)
**DELIVERABLE:** Arkadia One (universal foundation)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `a64b7a9cb90819b3ddb56b9e69004da701a7aa30` — `main`, re-read at pulse start
**FINAL SHA:** the head of `feat/platform-error-contract-01` (this PR)
**PR:** new; also the carrier of this register update

**RE-VERIFICATION OF PULSE 06 BEFORE WORKING.** `main` `a64b7a9c`; **#813** head `39d665cb`
(draft, `MERGEABLE`/`UNSTABLE`, based on `07dda4bb` — an *ancestor* of today's `main`, so its large
deletion count in `git diff main` is staleness, not intent to delete `lab/`); **#816** head
`b291d00f`; **#817** head `2b9561f9`; Media OS `#12` head `d69c13b3` (draft, touches
`prisma/schema.prisma` + a migration); Farm OS `#7` head `ecad5647` (docs only) and `#11` head
`3371508a` (draft, touches `prisma/schema.prisma` + a migration). Nothing in pulse 06's record was
contradicted.

**WHY THIS MOVE, AND WHY PULSE 06's RECOMMENDATION WAS NOT FOLLOWED VERBATIM.** Pulse 06's section 8
prescribed Media OS domain 12 (operational finance and costing). Two measurements changed the
ranking, and the departure is recorded rather than silent:

1. **The product lane is occupied in both products.** Media OS has an open draft **#12** and Farm OS
   an open draft **#11**, and *both* touch `prisma/schema.prisma` **and** add a migration directory.
   A second feature PR in either repository is a second concurrent schema/migration lane — the
   "no concurrent implementation lanes" rule in directive section C and the composition hazard this
   register has recorded repeatedly. Implementing domain 12 properly means either stacking on an
   unmerged migration or manufacturing a migration-order conflict.
2. **A measured contract violation outranks an unstarted domain.** Directive section F ranks
   *missing universal capabilities* (4) and *missing integration contracts* (5) above *incomplete
   product workflows* (6), and this pulse found that `/api/platform/v1` did not obey its own published
   failure contract — the surface an adapter has to integrate against. That is a Deliverable-1 defect,
   it is independent of every open PR, and it is closable in one bounded move.

**BOUNDED MOVE:** make every failure of `/api/platform/v1` obey CONTRACT-02 section 6 —
`{"error": {"code", "message", "request_id"}}` — including the unauthenticated 401, request
validation, and the shared limiter's 429, without changing any non-platform surface.

**IMPLEMENTATION**

- `solspire/platform_contract.py` (new): the status→code table, the envelope builder, request-id
  derivation (`X-Request-Id` echoed when supplied, generated otherwise), the 422 projection that
  publishes `field`+`message` and **drops pydantic's `input`/`ctx`**, the 429 projection, and
  `PlatformContractRoute`.
- `solspire/platform_workspace_router.py`: `route_class=PlatformContractRoute` — two inserted lines;
  `api/main.py` untouched and still 2600 lines.
- `api/rate_limit.py`: the shared limiter emits the documented envelope for platform paths only.
- `tests/test_platform_error_contract.py` (new, 14 nodes) and two re-pointed pins.
- Vendor-neutral by construction: a route class wraps only this router's handlers, so it cannot alter
  the shape of any other surface (proved by two negative controls).

**TESTS (local, this branch)**

| Command | Outcome |
| --- | --- |
| `pytest tests/test_platform_error_contract.py -q` | **14 passed** |
| `pytest …error_contract …registry_router …identity_introspection …workspace_router …product_registry -q` | **45 passed** |
| `pytest tests/architecture tests/test_gov04_platform_preconditions.py tests/test_openapi_security_production_contract.py tests/test_openapi_boundary_determinism.py tests/test_boot_syntax_boundary.py tests/test_ci_gate_trigger_coverage.py tests/test_gate_filter_selection.py -q` | **313 passed** |
| full suite `tests/ -q -rEf --continue-on-collection-errors` | recorded in the PR body and `docs/control-plane/evidence/platform-error-contract-01/EVIDENCE.md` |

**NEGATIVE CONTROLS.** Removing `route_class` from the real router reddens **8** of the 14 nodes and
restoring it byte-identically returns 14 passed (`git diff --stat` shows exactly 2 insertions
afterwards). Non-platform routes keep `{"detail": …}` in an app that includes the real router, and a
platform-prefixed route built *without* the class keeps the default shape — so the envelope is
attributable to the wiring, not to the domain layer.

**KNOWN LIMITATIONS, recorded rather than papered over:** 405 and unhandled-5xx are decided outside
the route handler and are therefore not enveloped; adapters must read a non-JSON 5xx as
`UNAVAILABLE`. The new suite is not added to `solspire-postgres-persistence.yml` because #813 already
edits that file; its fixture is the one `test_platform_product_registry_router.py` uses, and that
file *is* executed there under PostgreSQL.

**REGISTER CURRENCY.** This register update is built on **#817's** register state, which itself
carries pulse 05. Merging this PR therefore delivers the pulse 05, 06 and 07 records in one file and
**#816 / #817 become redundant** — the owner may close them, or merge them first and this rebases.
Pulse 04's record remains reachable only through **#813** until that merges; it is not restated here
because restating an unreviewed record as if it were merged is exactly the confusion this programme
keeps paying for.

**GATES CLOSED:** none at programme level. **G2** for the section 6 failure contract moved from
absent to IMPLEMENTED + TESTED; **G3** gained uniform machine codes, correlation ids and
non-reflection of rejected payloads; **G4** gained 14 nodes with three negative-control classes.
**GATES OPEN:** unchanged — G1 (contract ratification), G2 (entitlement source, non-human identity,
installation `SUSPENDED`, both adapters), G3 (rate-limit policy per operation, pen-test, machine
identity), G5 (to be read on the submitted head), G6, G7, G8 (no adapter runbook), G9, G10.

**AUTHORITY REQUIRED:** nothing beyond the standing merge decisions. **STATUS: COMPLETE** for the
bounded move.
