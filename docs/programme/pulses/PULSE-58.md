# Pulse 58 — Media OS domain 10 could describe a delivery but could not perform one

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 58
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — publishing and distribution transport
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub at 2026-12-30T09:16Z
(`evidence/pulse-58/start-state.txt`).

| Claim inherited from pulse 57 / register §21 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main`, `git ls-remote` | **confirmed** — unchanged, and this clone's `HEAD` |
| Arkadia open drafts = **10** (#863–#872) | `gh pr list --state open` | **stale by one** — **11** (#863–#873); #873 is pulse 57's own record PR, opened after §21 was written |
| Media OS `main` = `df3dd60d`, both checks **failure** | `gh api .../commits/main` | **confirmed** |
| Media OS open drafts = **5** (#20–#24) | same | **confirmed** — a stack: #20 → #21 → #22 → #23 → #24 |
| Farm OS `main` = `f8e10472`, `validate` **failure** | same | **confirmed** — 4 open drafts (#14–#17) |

The register's own queue count is a function of when the counting pulse looked: a pulse cannot
count the record PR it is about to open. That is a live measurement, not a constant.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security / data integrity** — F-1 and F-1b are merged; the remaining identity and entitlement-source questions are owner decisions | **No.** Owner authority. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | **No.** Owner authority. |
| 3 | **Broken pipelines** — both product `main`s red | **No.** Repairs #20 and #14 exist, are green on their heads, and are **unmerged**. A branch off a red `main` cannot produce a trustworthy verdict. BLOCKED on human merge. |
| 4 | Missing universal capabilities | **No — occupied.** Rows 12/13 are reserved by CONTRACT-02 §2.6 and the rest are claimed by open heads (#863–#866). |
| 5 | Missing integration contracts | **No.** Nothing unclaimed; §9's platform half was proven in pulse 46 and the product half is product-owned. |
| 6 | **Incomplete product workflows** | **Yes.** Media domain 10 was `PARTIAL` for a *functional* reason (see §3) and no open head touches `distribution.*`. |
| 7–8 | Acceptance suites, ops docs | Blocked by rank 3 or a strictly weaker use of one pulse than a real capability. |

Rank 6 was selected, and within it the single Media row that fails functionally rather than
analytically. Pulse 56's re-derived table measured Media at **11 PRESENT / 2 PARTIAL / 0 ABSENT**;
the two partials are domain 11 (no time-series analysis — an analytical gap) and domain 10, whose
own code says it:

```
$ git show 01b60b2:src/lib/domain/distribution.ts | grep -n -A5 "DISPATCH_ADAPTER = {"
33:export const DISPATCH_ADAPTER = {
34-  state: "NOT_CONFIGURED" as const,
35-  reason: "No publishing transport is configured, so automated dispatch cannot be recorded. …",
36-};
```

and `git grep "fetch(\|https.request\|axios\|node:https" 01b60b2 -- src/lib` returned **nothing**.
A Media OS that records what a person published elsewhere is a logbook, not a publishing system.

## 3. The bounded move

One property, four surfaces, plus the gate that selects them — in `church-media-os`, stacked on
#24 because that is where the product tree currently is.

| Change | Path |
| --- | --- |
| Transport: resolve, sign, deliver, never throw for a delivery failure | `src/lib/dispatch/transport.ts` (new) |
| Orchestration: verify, record the attempt, then the delivery | `src/lib/domain/distribution-dispatch.ts` (new) |
| Schema: `transport` / `endpointUrl` / `credentialRef` and the attempt ledger | `prisma/schema.prisma`, `prisma/migrations/20261231120000_distribution_dispatch/` |
| Surface: dispatch form, per-destination transport state, attempt ledger | `src/app/(app)/distribution/page.tsx`, `src/app/actions/distribution.ts`, `src/lib/validation/schemas.ts`, `src/lib/domain/distribution.ts` |
| The guards | `tests/unit/dispatch-transport.test.ts`, `tests/integration/distribution-dispatch.test.ts` (new) |

## 4. What the measurement found

**The product could not transmit anything, and no code path in the repository could.** That is
not a documentation gap: `recordDistribution` refused `deliveryMode: "AUTOMATED"` with
`DISPATCH_NOT_CONFIGURED`, and the suite pinned that refusal
(`tests/integration/distribution.test.ts:145`). Domain 10 was therefore `IMPLEMENTED` for the
*record* and absent for the *transport*.

**What the slice now does.** A destination declares `transport = HTTP_WEBHOOK`, an endpoint and a
**credential reference** — the name of an environment variable, never the secret. Dispatch:

1. verifies the asset is `APPROVED`/`PUBLISHED` and the version belongs to it;
2. reads the stored bytes and **refuses to transmit** if they do not match `MediaVersion.checksum`;
3. writes `DistributionDispatchAttempt` **`PENDING` before the network call**, so a crashed process
   leaves evidence rather than a silent gap;
4. signs `timestamp.body` with HMAC-SHA256 and posts the envelope — destination, asset, version
   metadata, optional editorial entry, and the base64 bytes with their own sha256;
5. writes a `DistributionRecord` with `deliveryMode: AUTOMATED` and `evidenceRef: dispatch:<id>`
   **only** when the destination acknowledges; a `4xx`, a `5xx` after three attempts, or a timeout
   leaves `FAILED` and no record, plus a `distribution.dispatch_failed` activity event.

**Deliberate controls, each of which a reviewer can check by reading one function.**

| Control | Why it is not decoration |
| --- | --- |
| only `MEDIAOS_DISPATCH_SECRET_*` may be resolved | `credentialRef: "DATABASE_URL"` cannot turn a database URL into a signing key |
| non-loopback endpoints must be HTTPS; no userinfo in the URL | a delivery never crosses a network in clear text, and the secret is the credential |
| partial unique index `(destinationId, mediaVersionId) WHERE state <> 'FAILED'` | single-flight under concurrency; a *failed* attempt deliberately does not block a retry |
| bounded retries (3) with a deterministic `Idempotency-Key` | a retry is safe for the receiver to deduplicate; a `4xx` is final and is never retried |
| stored bytes verified against the recorded checksum | the product never transmits a file that is not the version it recorded |

**Two behaviours recorded rather than changed.** `recordDistribution` still refuses
`deliveryMode: "AUTOMATED"`; it records what a person did, and re-labelling a manual delivery as
automated would be a lie even once a transport exists. Its message now says so, and the code stays
`DISPATCH_NOT_CONFIGURED` so the existing pin holds. And `DISPATCH_ADAPTER.state` is no longer a
constant: `getDistributionSummary().dispatchAdapter` is derived from the destinations whose
transport actually resolves, so the badge reports `CONFIGURED` only when a delivery could really
be made in that process.

## 5. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| New unit guards | `npx vitest run tests/unit/dispatch-transport.test.ts` | **10 passed** |
| New integration guards | `npx vitest run tests/integration/distribution-dispatch.test.ts` | **14 passed** |
| Whole suite | `npx vitest run` | **331 passed / 28 files** (base `01b60b2`: 307 / 26 — the `+24` is exactly this slice) |
| Typecheck / lint | `npx tsc --noEmit`, `npx eslint .` | exit 0 / exit 0 |
| Migration from scratch | `prisma migrate deploy` on an empty PostgreSQL 17 database | applied; `migrate diff` → *"This is an empty migration"* |
| Build | `npm run build` | `EXIT=0`, `/distribution` emitted |

Evidence: `evidence/pulse-58/tests-migration-build.txt`.

**The receiver in the integration suite is a real `node:http` server on loopback**, and it verifies
the HMAC and recomputes the sha256 of the decoded bytes itself. A sender-side stub could not pass
those assertions, which is the point: the authority on what crossed the wire is the receiver.

**Five negative controls**, each planted at the definition so every call site inherits it, then
restored with a verified `sha256` (`evidence/pulse-58/negative-controls.txt`):

| Planted defect | Nodes that reddened |
| --- | --- |
| omit `x-mediaos-signature` | **1** — the receiver's signature assertion |
| `if (!result.ok && false)` — record a delivery anyway | **3** — refusal, 5xx exhaustion, timeout |
| allow a non-approved version | **1** — lifecycle refusal |
| drop the tenant predicate in `findDistributionDestination` | **1** — cross-tenant destination |
| `isRetryable → true` | **2** — 4xx is final (unit + integration) |

CI at the exact head is recorded in §5.2 rather than asserted here.

### 5.1 A defect this pulse found in its own verification

The first head (`598e29d`) failed CI's `Typecheck` step with three `TS2352` errors in
`tests/unit/dispatch-transport.test.ts`: the guard cast a plain object to `NodeJS.ProcessEnv`, which
`@types/node` 24 declares with a required `NODE_ENV`. **The local `tsc --noEmit` had run before the
guard files existed**, so the guards were never typechecked in this sandbox — the green local
typecheck was evidence about a tree that did not yet contain them.

The repair is at the definition, not at the cast sites: `resolveTransport`'s second parameter is now
`Record<string, string | undefined>` (which `NodeJS.ProcessEnv` satisfies), so a guard can pass a
plain object without asserting past the compiler. Re-measured: `tsc --noEmit` exit 0 **with the
guards present**, full suite still **331 passed**.

This is recorded rather than quietly amended because "I ran the typecheck" and "the tree I
typechecked is the tree I shipped" are different claims.

### 5.2 CI at the exact head

Read from GitHub at the full 40-character SHA (`evidence/pulse-58/ci.txt`). Head
`1e78466` (`feat/mediaos-distribution-transport-01`):

| Check | Result |
| --- | --- |
| `Typecheck, lint, tests, build` | **pass** (2m23s) |
| `validate` | **pass** (2m35s) |
| `Vercel Preview Comments` | pass |
| `Vercel` | fail — **pre-existing**, not attributable |

The `Vercel` failure was classified rather than assumed: `commits/df3dd60d/status` (product `main`)
and `commits/01b60b2/status` (this branch's own base, PR #24) both report `Vercel failure`. It is
the known Preview-environment defect the register carries as blocker 4 (a Preview deployment has no
`DATABASE_URL`), so it says nothing about this tree.

**A green head on a red base is still not merge readiness.**
`feat/mediaos-post-production-domain-01` sits on `main` `df3dd60d`, whose `CI` and `validate` are
**failure** until #20 merges.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | domain 10 had a record model and no transport | transport is a separate, Prisma-free module; the domain layer orchestrates it |
| G2 Implementation | "nothing leaves the system" | **a delivery leaves the system**, is signed, retried and recorded |
| G3 Security | no outbound surface existed to attack | credential **name** not secret in the DB; prefix allowlist; HTTPS-only; checksum gate; tenant-scoped; refusal writes nothing |
| G4 Testing | 0 transport tests | **+24 nodes**, five negative controls |
| G5 CI | — | **pass** on both required checks at `1e78466`; the base is red until #20 merges, and `Vercel` is pre-existing (§5.2) |
| G6 Integration | read-only Arkadia discovery proven | unchanged — this is a *publishing* transport, not the Arkadia adapter; the deployed leg stays unmeasured |
| G7 Operational acceptance | OPEN | **OPEN** — no authorised identity, no representative data, no real publisher |
| G8 / G9 / G10 | OPEN | OPEN |

**No programme gate was closed.** Domain 10 moves `PARTIAL → IMPLEMENTED + TESTED` **on an unmerged
branch**. That is one state, not four.

## 7. What this does not claim

- **No external publisher was contacted.** The transport is proven against a receiver this sandbox
  controls. A real destination needs its own endpoint and credential, which is an operator
  configuration act, not an acceptance.
- **`P`'s role and resource policy are untouched.** Dispatch reuses the existing
  `distribution.manage` permission; CONTRACT-02 §9's last three predicates remain product-owned.
- **This does not make Media OS `ACCEPTED`.** CONTRACT-01/02 are unratified and no authorised
  identity has run a real workflow.
- **No merge, no deployment, no data mutation, no credential change.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **11** (#863–#873) + this branch | #873 is pulse 57's record |
| church-media-os | `df3dd60d` | **6** (#20–#24 + #25 this slice) | `main` red; #20 green; #21–#25 a stack on #24 |
| rhema-farm-os | `f8e10472` | **4** (#14–#17) | `main` red; #14 green |

This branch touches `docs/programme/` only, so it contends with nothing but the register append,
which is end-of-file and purely additive.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 58
**SANDBOX:** fresh session; three repositories re-read from GitHub before any mutation
**DELIVERABLE:** Media OS (Deliverable 2) — domain 10, publishing and distribution integrations
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os`
**BASE SHA:** `01b60b2bc2db9d0fd6ee0a71548ba89d7e814c30` (the Media stack head, PR #24)
**FINAL SHA:** `1e78466` on `feat/mediaos-distribution-transport-01` (first head `598e29d`, whose
`Typecheck` failure is recorded in §5.1; a record cannot contain its own hash)
**BOUNDED MOVE:** give domain 10 a real, governed publishing transport so an approved version can
leave the system, with an attempt ledger that distinguishes "we tried" from "it happened".
**IMPLEMENTATION:** `src/lib/dispatch/transport.ts`, `src/lib/domain/distribution-dispatch.ts`,
the additive schema + migration, the dispatch action and UI surface, and two new guard files.
**TESTS:** 24 new (10 unit, 14 integration against a real HTTP receiver); whole suite **331
passed**; `tsc` and `eslint` clean; migration applied from scratch with zero drift; build `EXIT=0`.
**CI:** `Typecheck, lint, tests, build` **pass** and `validate` **pass** at `1e78466`; `Vercel`
**fail** and pre-existing on `main` and on this branch's own base (§5.2). The base is red until #20
merges, so a green head here is not merge readiness.
**PR:** draft, `Arkadia-Oversoul-Prism/church-media-os#25`, base `feat/mediaos-post-production-domain-01`.
**EVIDENCE:** `docs/programme/evidence/pulse-58/` (start state, the pre-change audit, tests and
build, the five negative controls).
**GATES CLOSED:** none.
**GATES OPEN:** G5 UNKNOWN-until-read at the head and red at the base; G6 deployed leg unmeasured;
G7, G8, G9, G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** rank 1 and 2 (owner decisions), rank 3 (both product `main`s red, repairs green and
unmerged: media #20, farm #14).
**NEXT PULSE:** Media domain 11 is the only remaining Media partial and it is analytical
(no time-series/trend reporting) — *but* it must be sliced after #20 merges, or taken as a
report-only measurement. The higher-value alternative is Farm domain 14 (AI-assisted capture with
human verification), the only remaining Farm row that is a data-integrity requirement rather than a
reporting one: directive §D forbids an AI-derived record silently becoming confirmed operational
data, and nothing in the programme has yet measured whether Farm OS can do that.
**AUTHORITY REQUIRED:** human merges (media #20 first, then the #21–#25 stack; farm #14 then
#15–#17; Arkadia #863–#874); ratification of CONTRACT-01/02; the entitlement-source and
machine-identity decisions; any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.
