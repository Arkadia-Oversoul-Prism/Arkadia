# Pulse 39 — the audit trail was write-only, so provenance could not be read or checked

**Date:** 2026-12-29
**Deliverable:** Arkadia One (Deliverable 1) — audit trails and provenance
**Repository changed:** `Arkadia-Oversoul-Prism/Arkadia`
**Programme record:** this repository (`Arkadia-Oversoul-Prism/Arkadia`)
**Authority:** none exercised. No merge, deployment, production data access, credential
change or acceptance. CONTRACT-02 remains unratified; §5.6 records what was built and grants
nothing.

---

## 1. Pulse-start re-verification

Every inherited claim was re-measured from GitHub before any work.

| Claim inherited from pulse 38 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8`, 2 open drafts (#851, #852) | `git ls-remote`, `gh pr list` | **stale** — **4** open drafts: #851, #852, #853 (pulse 37 record), #854 (pulse 38 record) |
| Media OS `main` = `df3dd60d`, red, #20 open | `git ls-remote`, `check-runs`, `gh pr list` | **confirmed** — 2 check-runs, both `failure`; #20 draft |
| Farm OS `main` = `f8e10472`, red, #14 open | same | **confirmed** — 2 check-runs, both `failure`; #14 draft |
| Arkadia `main` green | `commits/<full sha>/check-runs` | **confirmed** — 14 `success`, 1 `skipped`, 1 `cancelled` |

**Finding — the programme register on `main` is four pulses behind, and pulse 36 is recorded
only on a security branch.** `docs/programme/pulses/` on `main` stops at `PULSE-35.md`.
`PULSE-36.md` exists only on `security/credential-route-authorization-01` (#852), `PULSE-37.md`
only on `prog/pulse-37-mediaos-merge-loss-restoration-01` (#853), `PULSE-38.md` only on
`prog/pulse-38-farmos-build-recovery-01` (#854). All three branches also append to
`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`, so the durable-memory queue is now three
append-only documents competing for one file. This is the defect pulse 31 and pulse 32 each
recorded; it is recorded again rather than repaired here, because composing those branches is
a separate bounded move and merging is human-only.

**Check-run reading hazard, restated because it decides attributions.** #852's two red checks are
`beta-beta-01-english` and `bundle-beta-evidence` — the N-ATLAS external-beta workflow, which
drives a live external provider. They are not branch defects and not this pulse's scope.

## 2. Move selection

Directive section F ranking, applied to the measured blockers:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data-integrity policy: non-human caller identity, entitlement source, rate limits | No — owner decision |
| 2 | CONTRACT-01 / CONTRACT-02 unratified | No — owner decision |
| 3 | Broken build pipelines: Media OS `main`, Farm OS `main` | **Repairs already in flight** (#20, #14); nothing to add without duplicating them |
| 4 | **Missing universal capability: audit trails and provenance is write-only** | **Yes, and implemented** |
| 5 | Integration contracts — the deployed leg for both adapters (G6) | Blocked on deployment authority |
| 6 | Product acceptance suites tied to the domain lists | Larger than one pulse |
| 7 | Adapter runbook / platform recovery procedure | Yes, but documentation-only; directive §A forbids substituting prose for the system |

Rank 4 was selected. It is the highest-ranked *eligible* item whose dependencies are satisfied,
and it is a functional gap rather than a measurement or documentation gap: the platform wrote
audit records that no caller could read, and nothing detected an edited record.

## 3. The bounded move

**Make the platform audit trail readable and tamper-evident.**

### 3.1 What was actually missing

`workspace_audit_events` already carried actor, event, target, details and request id, and the
acceptance suite already proved those fields. Two things did not exist:

1. **No read surface.** `grep` over the platform router found no `/audit` route. An operator
   could obtain the trail only by opening the store directly, which no product adapter and no
   authorised console can do.
2. **No tamper evidence.** The rows were append-only by convention. Nothing distinguished a
   record that was written from a record that was written and later edited, so "the audit says
   X" was a claim about current bytes, not about history.

### 3.2 Implementation

| Change | Where |
| --- | --- |
| `workspace_audit_chain` table (`workspace_id`, `seq`, `event_id`, `prev_hash`, `entry_hash`) + unique index on `event_id` | `solspire/organisation_workspace_manager.py` |
| Chain entry appended inside `record_audit_event`, the single write path used by the workspace store *and* the product registry | same |
| `read_audit_trail` (sequence cursor, `event_type` filter, `unchained_events`) and `verify_audit_chain` (five distinguishable break reasons) | same |
| `OrganisationWorkspaceManager.audit_trail` / `audit_verification` with OWNER/ADMIN authorization over an ACTIVE workspace | same |
| `GET .../audit` and `GET .../audit/verification` on the existing `PlatformContractRoute` router, so failures are already in the CONTRACT-02 §6 envelope | `solspire/platform_workspace_router.py` |
| CONTRACT-02 §5.6 records the surface and its rules | `docs/architecture/ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02.md` |

Design decisions worth stating, because each rejects a plausible alternative:

- **A separate chain table, not new columns on the event table.** The durable substrate
  materialises schema additively and has no column-migration path; a new table is
  `CREATE TABLE IF NOT EXISTS` on both SQLite and PostgreSQL, so an existing deployment gains
  the capability without a data migration and without a destructive statement.
- **Chaining inside `record_audit_event`, not in the callers.** There are two writer modules
  (workspace store, product registry). A writer that could skip the chain would make coverage
  unprovable, so the chain is written where the event is written.
- **Legacy rows are counted, never called a break.** An event written before the chain existed
  is `unchained_events`, not `BROKEN`. Reporting it as tampering would be a false alarm; not
  reporting it at all would present an unknown as a verified zero.
- **A sequence cursor, not an offset.** An offset over a feed that grows while it is read skips
  or repeats events; `before_seq` cannot.
- **403 for a member, 404 for a non-member or a suspended workspace.** This is the store's
  existing concealment rule, reused rather than re-invented: the trail names other members and
  their changes, so it is an administrative read, and a workspace that is concealed from a
  member must not leak through its audit surface.

### 3.3 The acceptance matrix moved with the code

`tests/test_arkadia_one_foundation_acceptance.py` declared "Audit trails and provenance" as
`PARTIAL` with the gap "there is no read, export or tamper-evidence surface". The row is now
`PRESENT`, naming six evidence nodes — four of them new. The matrix refuses progress without an
executable assertion in the same module (`globals().get(name)`), so a promotion cannot be a
comment.

**One unrelated staleness found and deliberately not repaired:** the "Error handling,
observability and recovery" row still declares a `PARTIAL` gap for the CONTRACT-02 §6 envelope,
but its own detector now reports the gap closed (`test_declared_gaps_are_still_real` **skips**
with "promote to PRESENT with evidence: Error handling, observability and recovery"). The
envelope is implemented in `solspire/platform_contract.py`. Promoting that row is a separate
bounded move — it is a measurement repair with its own evidence requirement, not part of this
change.

## 4. Tests

All commands were run in this sandbox against the working tree (base `accd44b8`).

| Check | Result |
| --- | --- |
| `pytest tests/test_arkadia_one_foundation_acceptance.py -q` | **57 passed, 1 skipped** (base: 51 passed, 1 skipped; `+6` = the four new nodes plus two generic route-walk nodes the new routes enter) |
| `pytest <all platform/workspace/openapi/gov04 modules> -q` | **275 passed, 6 skipped** |
| `pytest tests/architecture -q` | **11 passed** |
| `pytest tests/test_openapi_boundary_determinism.py tests/test_openapi_security_production_contract.py -q` | **12 passed** after re-adjudicating 390 -> 392 operations |

Three negative controls were run and restored byte-identically
(`evidence/pulse-39/negative-controls.txt`): disabling the chain reddens exactly four nodes;
dropping the OWNER/ADMIN check reddens exactly the concealment node; retiring the routes
reddens the same four as the first control.

**Environment note, stated because it changes a local baseline.** This sandbox initially
reported 3 failures / 21 errors across the platform modules. They were missing packages
(`cryptography`, `python-multipart`, `requests`, `pyjwt`), not defects: with them installed the
same modules are **32 passed, 1 skipped**. A local failure count without its dependency set is
not comparable to CI's.

**Not run here:** the PostgreSQL-backed durable path. The new table and the chain writes are
dialect-translated by `persistence/durable.py` and CI runs the composed suite, but this sandbox
has no PostgreSQL, so "the chain works on PostgreSQL" is **not claimed** by this pulse.

## 5. CI

PR **#855**, head `b92180b2bf9f3ee3b67fc2932e39c8ee2df29196`, base `main` `accd44b8`:
**20/20 check-runs `success`** — `evidence/pulse-39/ci-at-head.txt`.

The three checks that judge this change directly all passed: `router-composition` (executes
`tests/test_arkadia_one_foundation_acceptance.py`, where the new nodes live), `boundary` (the
OpenAPI auth-boundary determinism pin, which is what forced the 390 -> 392 re-adjudication) and
`persistence-contract` (the durable store's dialect contract). `console-contract` — the longest
run — is also `success`, so the change was judged by the console gate as well.

This is evidence about **the branch**, not about `main`: the capability is not on `main` until a
human merges #855.

## 6. Gates

- **G1 architecture** — closed for this change: the surface is on the existing versioned router
  with the existing route class, the store keeps one write path, and the boundary inventory is
  re-adjudicated rather than bypassed.
- **G2 implementation** — closed: the capability exists in the application and is exercised
  through HTTP in the acceptance suite.
- **G3 security** — closed for the read path: authorization (OWNER/ADMIN), tenant isolation
  (workspace-scoped query, foreign-workspace chain entry is a break), concealment (403/404) and
  tamper evidence are each asserted, with three negative controls proving the assertions bite.
- **G4 testing** — closed locally and in the targeted sweep; PostgreSQL path **open** (not run).
- **G5 CI** — closed for the branch (20/20 `success` at `b92180b2`); **open for `main`** until merge.
- **G6 integration** — **open.** No deployed platform was contacted; this is a repository
  change.
- **G7 operational acceptance** — **open.** No authorised identity has exercised a product
  workflow.
- **G8 documentation** — closed for this surface (CONTRACT-02 §5.6, including the explicit
  "amendment pending ratification" statement).
- **G9 human acceptance** — **open**, human-only.
- **G10 commissioning** — **open**, human-only.

## 7. Remaining blockers, in rank order

1. **Merge of Farm OS #14, Media OS #20, Arkadia #852** (human). Both product `main`s stay red
   until merged; #852 closes the F-1 credential-authorization finding.
2. **The programme-record queue** — #852/#853/#854 each append to the register; composing them
   into one exact head is the next bounded technical move, and merging is human.
3. **G6 for both adapters** — needs a running platform and a bearer token.
4. **CONTRACT-01/02 ratification**, **G7**, **G9**, **G10** — human authority.
5. **The error-envelope capability row** — measured closed, unpromoted (see §3.3).
6. **Farm OS domain 2's declared floor** — pulse 38 handed this forward; it remains a Farm OS
   audit decision, and this pulse did not touch that repository.

## 8. Directive section J report

- **PROGRAMME:** Arkadia Ecosystem Integration Programme
- **PULSE:** 39
- **SANDBOX:** fresh session, 2026-12-29
- **DELIVERABLE:** Arkadia One (Deliverable 1)
- **REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
- **BASE SHA:** `accd44b8a0afc6b77dcfea59171c41251bb1ce29`
- **FINAL SHA:** `b92180b2bf9f3ee3b67fc2932e39c8ee2df29196` (`feat/platform-audit-trail-read-01`)
- **BOUNDED MOVE:** make the platform audit trail readable through the API and tamper-evident
- **IMPLEMENTATION:** hash-chained audit writes on the single write path; `GET .../audit` and
  `GET .../audit/verification` with OWNER/ADMIN authorization, sequence-cursor pagination and
  five distinguishable break reasons; CONTRACT-02 §5.6; capability row promoted to `PRESENT`
  with four new evidence nodes; OpenAPI boundary inventory re-adjudicated 390 -> 392
- **TESTS:** §4 — 57 passed / 1 skipped in the acceptance module, 275 passed / 6 skipped across
  the platform sweep, architecture 11 passed, three negative controls
- **CI:** §5 — 20/20 `success` at `b92180b2`, including `router-composition`, `boundary` and `persistence-contract`
- **PR:** **#855** (draft) — `feat/platform-audit-trail-read-01`
- **EVIDENCE:** `docs/programme/evidence/pulse-39/`
- **GATES CLOSED:** G1, G2, G3, G4 (locally; PostgreSQL leg open), G8
- **GATES OPEN:** G4 PostgreSQL leg, G5 on `main` (pending merge), G6, G7, G9, G10
- **BLOCKERS:** §7
- **NEXT PULSE:** compose the programme-record queue (#852/#853/#854) into one exact head and
  prove the composed tree, so `main`'s register stops being four pulses behind — unless a
  human supplies the platform URL and bearer token, in which case G6 is the higher-ranked move
- **AUTHORITY REQUIRED:** merges of #14, #20, #852, #853, #854 and this PR; ratification of
  CONTRACT-01/02; a platform base URL and bearer token for G6; deployment, operational
  acceptance and commissioning
- **STATUS:** COMPLETE (bounded move); programme not complete
