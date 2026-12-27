<!-- Extracted verbatim from p813 (docs/programme/ARK-ECOSYSTEM-001-REGISTER.md), the branch that owns this pulse.
     Append-only: later pulses must not edit this file. -->

## Pulse 04 — platform idempotency (CONTRACT-02 section 7) — 2026-12-26

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 04
**SANDBOX:** fresh automation session (repos cloned; state re-derived from GitHub, not carried over)
**DELIVERABLE:** Arkadia One (universal foundation hardening)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `07dda4bb`
**FINAL SHA:** code commit `f0ae0d83`; this register update is the commit after it on `feat/platform-idempotency-01`
**PR:** #813 (draft)

**PULSE-START RE-VERIFICATION.** `git ls-remote` + `gh pr list`: Arkadia `main` `07dda4bb` (#810
register merged last), church-media-os `main` `f53fe438` (**0** open PRs), rhema-farm-os `main`
`aa422a4b` (open: draft #7 and #10, neither in this programme). Nothing in pulse 03b's record was
contradicted.

**BOUNDED MOVE.** Implement idempotency keys for platform mutations — the security/data-integrity
ranked item (section F item 1) and the register's option A — applied uniformly to **every** mutating
`/api/platform/v1` route, or not at all.

**IMPLEMENTATION.** New `solspire/platform_idempotency.py`: a durable `platform_idempotency_keys`
store (unique scope `(subject_ref, operation, idem_key)`) via `persistence.durable`; `begin()`
authoritative insert-or-classify, `complete()` stores status+body after the handler commits,
`abort()` releases on failure; an `@idempotent` decorator that pins the introspected signature so
the OpenAPI surface is unchanged (**387** operations, identical to the pin). Applied to all **13**
mutating routes in `solspire/platform_workspace_router.py`. The header is optional (section 7 says
"accepts"); because the subject is in the key, one tenant cannot replay another's result.
`solspire-postgres-persistence.yml` now runs the suite with a PostgreSQL-parity node.

**TESTS.** `tests/test_platform_idempotency.py` → **12 passed, 1 skipped** (the skip is the PG-parity
node; it runs in `persistence-contract`). Existing platform + OpenAPI: **62 passed**. Architecture +
gate selectors: **285 passed**. Full suite on the branch: **14 failed / 5872 passed / 31 skipped /
2 xfailed / 1 error** — the **15 failing/error nodes are identical on pristine `main` `07dda4bb`**
(10 `test_mission_lifecycle_adapter_contract.py` env-gap nodes, the CE-01 `test_autonomy` collection
error, the F-01 node, and `test_durable_substrate`, `test_github_webhook_surface_inventory`,
`test_canonical_browser_report` re-confirmed failing on a clean `main` worktree). Zero regressions,
attributed by node identity not totals.
Negative controls: reverting only the router wiring reddens **5** idempotency nodes; dropping the
subject from the store scope reddens the subject-scope node.

**CI:** **19/19** check-runs concluded `success` on `8b3373a0`, including `test`, `persistence-contract`
(the idempotency suite under real PostgreSQL), `boundary`, `security-metadata`, `router-composition`,
`posture-currency`, `console-contract` and `native-arkadia-golden-workflow`. G5 is closed for that exact head.

**GATES CLOSED:** **G5** for `8b3373a0` (19/19 checks green on the exact submitted commit); **G2/G3/G4**
evidence refreshed for M4 idempotency (IMPLEMENTED + TESTED).
**GATES OPEN:** G1 (contract ratification), G2 (non-human identity, rate limiting, `SUSPENDED`
endpoint, adapters), G3 (pen-test, machine identity), G6, G7, G8 (adapter runbook), G9, G10.

**AUTHORITY REQUIRED:** merge decision on #813; the standing ratification / entitlement / credential /
Vercel decisions below.

**STATUS: COMPLETE** for the bounded move (implementation, tests, PR, register). The programme is not complete.
