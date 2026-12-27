# Pulse 13 — Media OS read-only Arkadia integration adapter (M5, first proof)

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 13
**SANDBOX:** fresh automation session (no pre-cloned state; every claim below re-measured against
GitHub and against trees this session built)
**DELIVERABLE:** Media OS (Deliverable 2) — integration with Deliverable 1
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (primary); this record lives in
`Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** Arkadia `a64b7a9cb90819b3ddb56b9e69004da701a7aa30`, church-media-os
`f53fe438f4294d2d4c30e54731b13b51b871413d` — both read with `git ls-remote` at pulse start
**FINAL SHA:** church-media-os branch head `feat/arkadia-readonly-integration-adapter` (a document
cannot contain its own hash, so the exact head is recorded on the pull request)
**PR:** church-media-os **#14** (draft); this record is a new file on `prog/pulse-13-mediaos-adapter-01`
**AUTHORITY:** none exercised. No merge, no deployment, no production data access, no credential
action, no acceptance. Every live observation below was made against a **locally started** Arkadia
application, not a deployment.

---

## 1. State reconstruction at pulse start

Measured 2026-12-27 against GitHub; nothing carried over from the register or from any prior pulse.

| Repository | `main` | Open PRs |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `a64b7a9c` | **9** |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **2** (#12, #13) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **2** (#11, #7) |

The nine open Arkadia drafts, measured this pulse (`gh pr view <n> --json …`):

| PR | Purpose | Base | Head | Disposition |
| --- | --- | --- | --- | --- |
| #822 | pulses 04–11 composed platform slice | `main` | `10ad774b` | **24/24 checks `success`** — the composition candidate |
| #823 | pulse 12 register (Media OS editorial calendar) | `prog/pulse-11-composition-01` | `4c278c2a` | stacked on #822; **2** checks only |
| #816 | pulse 05 Media OS domain audit | `main` | `b291d00f` | docs only; 7 checks |
| #817 | pulse 06 Farm OS domain audit | `main` | `2b9561f9` | docs only; 7 checks |
| #813 | pulse 04 idempotency keys | `main` (older) | `39d665cb` | **superseded by #822** |
| #818 | pulse 07 error contract + rate limit | `main` | `9c1a747a` | **superseded by #822** |
| #819 | pulses 04–08 composition | `main` | `3d774507` | **composed into #822** |
| #820 | pulse 09 installation suspension | `prog/pulse-08-composition-01` | `0a22b5c3` | **composed into #822** |
| #821 | pulse 10 foundation acceptance | `main` | `91b72f5c` | **composed into #822** |

`#822` is a genuine superset: its file list contains the union of #819’s, #820’s and #821’s
production and test files plus `docs/programme/pulses/PULSE-03..11.md`. Five of the nine drafts
therefore exist only as history. **This pulse did not touch any of them** and opened no competing
Arkadia code branch.

Branch protection: `/branches/main/protection` returns **403** to this token and the repositories
report **0** rulesets. That is `UNKNOWN`, not "no required checks"; no claim below depends on it.

**The register on `main` stops at pulse 03b.** Pulses 04–12 exist only on unmerged branches. This
pulse writes a new file in the structure #819 introduced (`docs/programme/pulses/`) and deliberately
does **not** rewrite `ARK-ECOSYSTEM-001-REGISTER.md`: four open drafts already rewrite or append to
it, and a fifth editor would make the next composition worse, not better. The register pointer and
the §9 queue are owned by whoever lands #822 + #823 + #816 + #817.

---

## 2. The defect this pulse exists to close

Directive section F ranks a missing integration contract and an incomplete product workflow above
documentation, and section E states the whole point plainly: **“a documented integration contract
does not constitute an operational integration.”** After twelve pulses the programme had:

- an Arkadia platform API at `/api/platform/v1` (workspaces, membership, product registry,
  installations, identity introspection) — real, merged, tested;
- **zero adapters** on either side. The platform catalogue itself reports
  `adapter_state: "NOT_IMPLEMENTED"` for `church-media-os` and `rhema-farm-os`, read live this
  pulse from `GET /api/platform/v1/products`.

M5 and M6 (both read-only integration proofs) are the dependencies of M7 (cross-product
orchestration) and of directive gates G6, G7 and the entire cross-product section. Nothing else in
the queue unblocks them.

**Why the previous pulses did not do this, and why that reason no longer holds.** Section 8 of the
pulse-03b register listed M5/M6 as "BLOCKED on blocker 2 (ratification) and on the controlled write
that an explicit tenant mapping requires". Reading the contract rather than the summary shows the
block is narrower than recorded:

- CONTRACT-02 §4.2 **does** select the credential model for the first slice: *"prefer a
  user-delegated call that forwards the user's short-lived Firebase ID token"*. The absent machine
  credential is explicitly for *background jobs with no human user context*. M5 does not need one.
- §5.5 tenant mapping is required before product domain records are scoped — not before identity,
  workspace and installation discovery. §11 Slice 2 (*installation discovery*) is read-only and
  grants no domain data by design.

So a defensible first proof exists that needs no ratification, no machine credential and no
controlled write. This pulse built it.

---

## 3. Bounded move

Implement, in `church-media-os`, a read-only Arkadia discovery adapter proving identity mapping,
workspace mapping, installation discovery, permission enforcement, failure isolation, contract
version negotiation and revocation behaviour — and prove it against the actual Arkadia application.

## 4. Implementation

Fourteen files, `+1661` lines, on `feat/arkadia-readonly-integration-adapter`. Full detail is in the
PR; the load-bearing decisions:

1. **The token cannot be forwarded from the session, because the product does not keep it.**
   `src/lib/auth/session.ts` verifies the Firebase ID token once and stores only an HMAC-signed
   `cmo_session` cookie containing `uid` and `email`. §4.2’s forwarding model therefore requires the
   browser to present its own ID token to the adapter route. Discovering this changed the design.
2. **Product authorization precedes every platform call.** `discover()` resolves an ACTIVE Media OS
   membership from the product database before the first outbound request, so an Arkadia-valid
   identity without a Media OS membership cannot even learn which workspaces exist. Proven by
   asserting the local platform server received **zero** requests.
3. **One deliberate exception to fail-closed.** A `404` on the installation read is an *answer*
   ("this product is not installed"), reported as `installation: null`. Every other failure fails the
   whole discovery. Collapsing the two would let an outage read as "not installed" — the exact
   dangerous direction for a surface whose job is to report installation state.
4. **Redirects are refused.** `redirect: "error"`; following one would move the bearer token to
   another origin.
5. **`integrated` requires all three predicates** (workspace `ACTIVE`, caller membership `ACTIVE`,
   installation `ENABLED`) per §9. A partial predicate never widens access.
6. **Bounded fan-out.** At most 25 organisation workspaces are probed, and truncation is announced
   rather than silently dropping workspaces.

## 5. Tests — commands and observed outcomes

All executed in this sandbox against `postgres:17` in Docker (`127.0.0.1:5432`,
`church_media_os_test`, `prisma migrate deploy` applied 2 migrations).

| Command | Outcome |
| --- | --- |
| `npx vitest run` (full product suite) | **96 passed / 96**, 13 files |
| `npx tsc --noEmit` | clean |
| `npx eslint .` | clean |
| `npx next build` | **compiled**; `/api/integration/arkadia/discovery` and `/api/integration/arkadia/health` emitted |

96 = the 67 nodes already on `main` **plus 25** new unit nodes **plus 4** new integration nodes.
Attribution measured, not inferred: the new files contain exactly 25 and 4 `it()` cases.

The 25 unit nodes drive the adapter over **real HTTP** against a real `node:http` server — `fetch` is
never replaced, so transport, timeout, redirect policy and headers are exercised as they run. The 4
integration nodes exercise the response mapping against **real Prisma membership rows** and a real
RSA signing key.

### Negative controls (the suite was proved to bite, then the source restored byte-identically)

| Injected defect | Observed |
| --- | --- |
| collapse every installation failure to `null` | `1 failed` — `fails the whole discovery when an installation read is an outage, never reporting 'not installed'` |
| remove the product-membership gate | `1 failed` — `refuses a caller with no Church Media OS membership before touching the platform` |

Combined: `2 failed | 23 passed (25)`. Restored → `25 passed (25)`; `git diff` empty for both files.

## 6. Live proof against the actual target API

The canonical Arkadia application was started from `main` `a64b7a9c` in this sandbox —
`python -m uvicorn api.main:app` on `127.0.0.1:8099`, `SOLSPIRE_DATA_DIR` pointed at a temporary
directory, `DATABASE_URL` **unset** so the platform store stayed on its local SQLite substrate and no
external database was contacted. The **real adapter code** was then driven against it over HTTP.

| Step | Observation |
| --- | --- |
| `GET /api/platform/v1/me` | `subject_ref` = the token’s subject, `contract_version` `1` |
| create organisation workspace + install `church-media-os` | `state: ENABLED` |
| `scripts/arkadia-integration-proof.ts` | `lifecycle=ACTIVE role=OWNER installation=ENABLED integrated=true` |
| revoke the installation | `installation=NOT_INSTALLED integrated=false` |
| reinstall, then suspend the workspace | workspace leaves discovery entirely |
| second subject reads the workspace / installation | `404` / `404` |
| second subject’s workspace list | `[]` |
| no token | `401` |

**What this is:** the real product adapter communicating with the real platform application over
HTTP, at an exact source revision, with revocation and tenant isolation observed.
**What it is not:** a deployment observation, a production claim, or acceptance. The platform leg of
the token was a development-mode decode (Arkadia’s `api/auth.py` dev path); the **product** leg ran
the real RS256 verifier in its own tests.

## 7. CI

Read on the exact head `b822222d56fdfbd30f79127d51dbcb6333e12001` of church-media-os **#14**:

| Check | Result |
| --- | --- |
| `Typecheck, lint, tests, build` | **pass** (1m49s) |
| `validate` | **pass** (1m38s) |
| `Vercel Preview Comments` | pass |
| `Vercel` | **fail** |

The `Vercel` failure is **not attributable to this branch**, and that is measured rather than
assumed: open PRs **#12** and **#13** carry the identical `Vercel` failure on their own heads, while
church-media-os `main` `f53fe438` reports `Vercel` **success**. A status that fails on three
independent branches and succeeds on `main` is a Preview-environment configuration gap, which is
already registered as blocker 4 (the Preview environment has no `DATABASE_URL`). A local
`next build` with a real database compiled successfully, so the build itself is sound.

Consequence: **G5 is closed for `b822222d`** on the two checks this repository's own workflow
defines, and the Preview deployment gap stays open as a separate, human-owned blocker. It is not
reclassified as a pass.

## 8. Gates

**GATES CLOSED**

- **G6 (Integration) — first half, for Media OS.** The real product adapter communicates with the
  actual target API. Observed, not asserted.
- **G8 (Documentation) — for this slice.** `docs/integration/ARKADIA-INTEGRATION-01.md`: surfaces,
  configuration, complete failure mapping, security properties, a recovery table, and an explicit
  limitations list. Includes the operator tool’s usage and exit codes.

**GATES OPEN — unchanged by this pulse**

- **G1** Architecture: CONTRACT-01/02 still self-declare `Implementation authority: NONE`.
- **G2** Implementation: tenant mapping, machine identity, entitlement source, project/production/
  task/approval discovery all absent.
- **G3** Security: no pen-test, no rate-limit proof at the product boundary, no machine identity.
- **G4** Testing: Media OS 96/96 and Farm OS suites still unaudited as a whole; no end-to-end test
  against a live *deployment*.
- **G5** CI: pending for the #14 head.
- **G7** Operational acceptance: no authorised identity has exercised this against a deployment.
- **G9** Human acceptance: none.
- **G10** Commissioning: none.

## 9. Blockers, re-ranked after this pulse

1. **GOVERNANCE (human).** Four Arkadia drafts and five product drafts await a human merge decision.
   `#822` is the composed candidate and is green; five entries in the set are superseded. Until a
   human acts, every delivered slice stays DELIVERED-but-not-ACCEPTED and the register stays stale.
2. **TENANT MAPPING (human, §5.5).** Required before any product domain record can be scoped to a
   workspace, i.e. before project/production/task/approval discovery. It is a controlled write
   needing explicit approval and audit. **This is now the single gate in front of the rest of M5.**
3. **ENTITLEMENT SOURCE (human).** The registry’s catalogue is the entitlement source today.
4. **MACHINE IDENTITY (human, §4.2).** Only blocks background jobs; not on the M5 path.
5. **PLATFORM `adapter_state` (technical, platform-side).** The catalogue still reports
   `NOT_IMPLEMENTED` for both products. Updating it needs a platform-side decision about how adapter
   state is registered; this pulse did not fake the field.
6. **UI SURFACE (technical, eligible).** The discovery route is tested but nothing consumes it. A
   workspace picker is the next bounded slice and needs no authority.

## 10. Next pulse — one recommended bounded move

**Consume the discovery surface in the product UI** — a read-only Arkadia panel in Church Media OS
settings showing the caller’s eligible workspaces with `integrated` state, the consumed contract
version, and the operator health route, wired to `GET /api/integration/arkadia/discovery`.

Rationale: it is the smallest remaining step that converts proven server behaviour into a real user
workflow (G7 preparation), it needs no human authority, no tenant mapping and no new credential, and
it keeps the adapter read-only. It must **not** invent a connection state when discovery fails —
`PLATFORM_UNAVAILABLE` must render as unavailable, never as "not connected".

Alternative if a human supplies the tenant-mapping decision first: implement the mapping (a
controlled write with audit) and then Slice 1’s cross-tenant negative tests.

## 11. Authority required

- Merge decisions for church-media-os **#14**, **#12**, **#13**; Arkadia **#822**, **#823**, **#816**,
  **#817** (and closure of the five superseded drafts). No merge was performed by this pulse.
- Ratification or rejection of CONTRACT-01/02 as governing design.
- The §5.5 tenant-mapping approval, without which the rest of M5 is blocked.
- Entitlement-source decision; machine-identity contract for background jobs.
- Any deployment, production data access, acceptance or commissioning act.

## 12. Status

**STATUS: COMPLETE** for the bounded move — implementation, tests, live proof, PR and this record.
**The programme is not complete.** One integration proof exists for one product; the second product,
the tenant mapping, and every acceptance and commissioning gate remain open.
