# Pulse 14 — Media OS workspace panel (M5 user surface), and why M6 is blocked

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 14
**SANDBOX:** fresh automation session (no pre-cloned state; every claim below re-measured against
GitHub and against a tree this session built)
**DELIVERABLE:** Media OS (Deliverable 2) — user surface for the integration proof
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (primary); this record lives in
`Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** Arkadia `a64b7a9cb90819b3ddb56b9e69004da701a7aa30`, church-media-os
`f53fe438f4294d2d4c30e54731b13b51b871413d`
**FINAL SHA:** church-media-os `d022f1b8b445522df9987e0b4bbe33cd5bef8b35` on
`feat/mediaos-arkadia-workspace-panel`
**PR:** church-media-os **#15** (draft, base `feat/arkadia-readonly-integration-adapter`); this
record is a new file on `prog/pulse-14-arkadia-panel-01`
**AUTHORITY:** none exercised. No merge, no deployment, no production data access, no credential
action, no acceptance.

---

## 1. State reconstruction at pulse start

Measured 2026-12-27 against GitHub; nothing carried over from the register or from any prior pulse.
`gh pr view`/`pulls/<n>` and `commits/<full-sha>/check-runs` were read directly. Branch protection
returns 403 to this token and all three repositories report 0 rulesets, so required-check
configuration stays **UNKNOWN**, not "none".

| Repository | `main` | Open PRs |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `a64b7a9c` | **10** |
| `Arkadia-Oversoul-Prism/church-media-os` | `f53fe438` | **3** (#12, #13, #14) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `241ae03c` | **2** (#7, #11) |

Check-run conclusions per head, measured this pulse (nothing inferred):

| PR | Base | Head | Checks |
| --- | --- | --- | --- |
| **#822** | `main` | `10ad774b` | **24 success** — the composed candidate |
| #823 | `prog/pulse-11-composition-01` | `4c278c2a` | 2 success (stacked on #822) |
| #821 | `main` | `91b72f5c` | 19 success |
| #820 | `prog/pulse-08-composition-01` | `0a22b5c3` | 14 success |
| #819 | `main` | `3d774507` | 22 success |
| #818 | `main` | `9c1a747a` | 19 success, **1 failure** |
| #817 | `main` | `2b9561f9` | 7 success |
| #816 | `main` | `b291d00f` | 7 success |
| #813 | `main` | `39d665cb` | 16 success, **2 failure**, 1 skipped |
| #824 | `main` | `56b107bb` | 7 success |
| media #12 / #13 / #14 | `main` | `d69c13b3` / `9c3ebb36` / `b822222d` | 3 success each |
| farm #7 / #11 | `main` | `ecad5647` / `3371508a` | 2 / 3 success |

**The register on `main` still stops at pulse 03b.** Pulses 04–13 exist only on unmerged branches.
This record follows the structure pulse 13 established (`docs/programme/pulses/`) and deliberately
does **not** rewrite `ARK-ECOSYSTEM-001-REGISTER.md`: seven open drafts already rewrite or append to
it, and an eighth editor would worsen the next composition rather than improve it. The register
pointer is owned by whoever lands #822 + #823 + #816 + #817. The queue inventory above is the
durable state this pulse contributes in its place.

---

## 2. Re-ranking at pulse start, and why pulse 13's recommendation was not followed verbatim

Pulse 13 §10 recommended *"consume the discovery surface in the product UI"*. That recommendation is
correct in kind but was ranked below a gap pulse 13 did not measure: **M6 (the Farm OS read-only
integration proof)** is a directive Deliverable-3 requirement, and section F ranks a *missing
integration contract* (item 5) above an *incomplete product workflow* (item 6). Pulse 13 recorded M6
as "NOT STARTED", implying it was eligible.

It is not. This pulse measured the credential boundary rather than assuming it:

- `Arkadia/api/auth.py` accepts exactly one identity type: a Firebase ID token
  (`verify_firebase_token`), with a dev-mode fallback that skips signature verification and is
  explicitly local-development only. There is no second provider.
- CONTRACT-02 §4.2: *"prefer a user-delegated call that forwards the user's short-lived **Firebase ID
  token**"*, and *"No service-account token format or machine credential is selected here. A product
  must not place service credentials in browser code or impersonate a human."*
- `rhema-farm-os` authenticates with **NextAuth v5 credentials + Argon2id** and a JWT session
  (`src/auth.ts`, `src/auth.config.ts`). It holds **no Firebase ID token**, so there is nothing for
  §4.2's model to forward.

Every path from here is a reserved decision, not an implementation choice:

1. Farm OS adopts Firebase identity alongside NextAuth — an identity-model change to a product.
2. Arkadia implements a token-exchange / machine-identity contract for non-Firebase products — the
   authority-model change §4.2 explicitly declines to select.
3. A service credential — explicitly forbidden by §4.2.

**Conclusion: M6 is BLOCKED on a human identity/authority decision, not "NOT STARTED".** Building an
adapter today would require either forging a Firebase-shaped token from a NextAuth session
(impersonation) or running the platform leg in Arkadia's signature-skipping dev mode. Both would
produce a demo that reads as a proof. Neither was done. This correction is the pulse's most useful
finding for the next planner.

Under section F a blocked item is skipped, so the highest-ranked **eligible** move is item 6: the
user surface for the M5 proof that pulse 13 built. That is what this pulse executed — the same move
pulse 13 recommended, now reached by measurement rather than by preference.

---

## 3. Bounded move

Consume `GET /api/integration/arkadia/discovery` in Church Media OS Settings so a real user can see
their eligible Arkadia workspaces, the installation state and the consumed contract version — without
inventing a connection state when discovery fails.

## 4. Implementation

Four files, `+864` lines, on `feat/mediaos-arkadia-workspace-panel`, **stacked on #14** because the
route it consumes exists only there. The stacking is recorded on the PR rather than silently avoided;
it resolves when #14 merges.

1. **The state mapping is a pure module, not JSX.** `src/lib/integration/arkadia/panel.ts` turns a
   transport outcome into a discriminated `PanelState` (`NO_IDENTITY | UNAVAILABLE | UNAUTHENTICATED |
   DENIED | READY`). Putting it behind a pure function is what makes the invariant testable rather
   than reviewable.
2. **"We could not ask" never becomes "the answer is no."** `PLATFORM_UNAVAILABLE`, timeouts,
   transport errors, malformed payloads and every *unrecognised* error code render as `UNAVAILABLE`
   with the code and request id. A `200` carrying a body the panel does not fully understand is
   reported as `PLATFORM_MALFORMED_RESPONSE` instead of being rendered with invented defaults.
3. **A zero-integrated answer is a fact, not an outage.** When discovery succeeds and no workspace
   has the product enabled, the panel says exactly that and names the count. It does not say
   "not connected".
4. **Authorization answers stay distinct from outages.** Expired/invalid token → `UNAUTHENTICATED`
   with "sign in again"; missing product membership → `DENIED`. Collapsing either into `UNAVAILABLE`
   would hide an actionable user problem behind an infrastructure message.
5. **The browser presents its own short-lived ID token** (§4.2). `src/lib/auth/session.ts` keeps only
   a signed `uid`/`email` cookie, so nothing is forwarded from the session; the client awaits
   `authStateReady()` and calls `getIdToken()`. Demonstration sessions and deployments with no browser
   Firebase config render `NO_IDENTITY` with an explicit reason.
6. **No token is logged.** The panel contains no `console.*` call; a test asserts it.
7. **Operator health is read, not inferred.** The public `/api/integration/arkadia/health` route is
   surfaced as a configuration readout that claims configuration only, never reachability.

## 5. Tests — commands and observed outcomes

Executed in this sandbox against `postgres:17` in Docker (`127.0.0.1:5432`,
`church_media_os_test`, `prisma migrate deploy` applied 2 migrations), following the repository's CI
sequence.

| Command | Outcome |
| --- | --- |
| `npx vitest run tests/unit/arkadia-integration-panel.test.ts` | **23 passed** |
| `npx vitest run tests/unit` | **75 passed** (52 before + 23) |
| `npx vitest run` (full) | **119 passed / 119**, 14 files |
| `npx tsc --noEmit` | clean |
| `npm run lint` | clean |
| `npx next build` | compiled; `/settings` 5.19 kB / 149 kB |

96 → 119 is attributable by measurement, not inference: the new file contains exactly 23 `it()`
cases (`grep -c "  it("` → 23).

### Negative control (proved to bite, then restored byte-identically)

Replacing the unavailable fallback copy with `"This institution is not connected to Arkadia."`
reddened exactly the two invariant nodes and nothing else:

```
× reports PLATFORM_UNAVAILABLE as unavailable, never as 'not connected'
× treats every failure code in the platform vocabulary as non-READY
Tests  2 failed | 21 passed (23)
```

`cmp` confirmed the restored file is byte-identical; the re-run returned **23 passed**. The
exhaustive node derives its code list from `ARKADIA_FAILURE_HTTP_STATUS` rather than restating it, so
a newly added failure code is judged by the same rule.

## 6. CI

Read on the exact head `d022f1b8b445522df9987e0b4bbe33cd5bef8b35` of church-media-os **#15**.

**G5 is NOT claimed for this head, and the reason is structural rather than pending.**
`.github/workflows/ci.yml` in `church-media-os` triggers on `pull_request: branches: [main]`. PR #15
targets `feat/arkadia-readonly-integration-adapter`, so the repository's own `verify` job **never
starts**. Measured contrast on the same repository, same day:

| PR | Base | Checks observed |
| --- | --- | --- |
| #14 | `main` | `Typecheck, lint, tests, build` **success**, `validate` **success**, Vercel comments success |
| #15 | `feat/arkadia-readonly-integration-adapter` | **`Vercel Preview Comments` only** — no `verify`, no `validate` |

**This is a programme-level finding, not an inconvenience.** Any product PR stacked on a feature
branch is un-gated: the base-branch filter silently skips the gate, and nothing reports that it was
skipped. A green-looking PR page is therefore *no evidence at all* for a stacked product branch. The
consequence for this pulse: #15 cannot reach G5 until **#14 merges and #15 is rebased onto `main`**.
The local evidence in §5 is a substitute, not an equivalent.

The `Vercel` **Preview** failure is expected and pre-existing: the Preview environment has no
`DATABASE_URL` (blocker 4), which is why #12/#13/#14 carry the same status while `main` is green.

### Arkadia-side record PR (#825) — the beta failures are the provider, measured

`beta-beta-01-english` failed on `503ee961` with
`RUN_FAILED: external runtime did not return usable inference`, and `bundle-beta-evidence` failed
only because it consumes that evidence file. That workflow alternates on unchanged-ish trees within
minutes on this repository, which is the signature of the live external N-ATLAS runtime rather than
of a tree:

| Head | Branch | Conclusion |
| --- | --- | --- |
| `da7aa324` | `prog/pulse-11-composition-01` | failure |
| `b1cd882a` | `prog/pulse-11-composition-01` | success (13 min later) |
| `f1bc285f` | `docs/programme-register-pulse-06` | failure |
| `2b9561f9` | `docs/programme-register-pulse-06` | success (8 min later) |

A docs-only commit cannot influence an external inference call. Recorded so the next planner does not
attribute it to this branch.

**Same-branch control, observed inside this pulse.** The final head of this record PR,
`c3e9b439c881a32c193b6a8aca7bc6479305af8b`, reports **7/7 checks `success`** — including
`beta-beta-01-english` and `bundle-beta-evidence`, the two that failed on `503ee961` roughly twenty
minutes earlier. Two docs-only commits on the same branch, opposite conclusions on the same external
workflow: the outcome tracks the provider, not the tree. This is the strongest available form of the
attribution and it is why the failure is not carried forward as an open gate.

## 7. Gates

**GATES CLOSED — none.** No gate closes on this pulse.

**GATES ADVANCED**

- **G7 (operational acceptance) — preparation only.** A real user workflow now exists to view Arkadia
  workspaces from inside Media OS. No authorised identity has exercised it against a deployment, so
  G7 stays **OPEN**.
- **G2/G8** — the panel is implemented and its surfaces, failure mapping and limitations are
  documented on the PR. Not acceptance.

**GATES OPEN — unchanged**: G1 (contracts still declare `Implementation authority: NONE`), G2
(tenant mapping, machine identity, entitlement source, project/production/task/approval discovery),
G3 (no pen-test, no machine identity), G4 (no deployment-level end-to-end run), G5 (**unreachable for
`d022f1b8` while stacked** — the product gate does not run on a non-`main` base, §6), G6 (Farm OS half
absent and blocked; Media OS half proven at pulse 13), G7, G9, G10.

## 8. Blockers, re-ranked after this pulse

1. **GOVERNANCE (human).** **Seventeen** open programme PRs at the end of this pulse (Arkadia 11,
   church-media-os 4, rhema-farm-os 2 — including the two this pulse opened). **#822** is the composed
   Arkadia candidate and is 24/24 green; five Arkadia drafts (#813, #818, #819, #820, #821) are
   superseded by it. Until a human acts, every delivered slice stays DELIVERED-but-not-ACCEPTED and
   the register stays stale at pulse 03b.
2. **FARM OS IDENTITY (human, new precision).** M6 cannot be built under §4.2 because Farm OS holds
   no Firebase ID token (§2 above). One of three reserved decisions is required. This supersedes the
   register's "M6 NOT STARTED" wording.
3. **TENANT MAPPING (human, §5.5).** Still the single gate in front of the rest of M5
   (project/production/task/approval discovery).
4. **ENTITLEMENT SOURCE (human).** The registry catalogue is the entitlement source today.
5. **MACHINE IDENTITY (human, §4.2).** Now also the blocker for M6, not only for background jobs.
6. **PLATFORM `adapter_state` (technical).** The catalogue still reports `NOT_IMPLEMENTED` for both
   products. Not faked.
7. **MEDIA OS DOMAIN GAPS (technical, eligible).** Domains 4 (editorial calendar, PR #13), 10
   (publishing/distribution) and 12 (operational finance/costing) remain absent or in flight. Domain
   10 and 12 are the next eligible product moves and need no authority.
8. **STACKED PRODUCT PRs ARE UN-GATED (technical, eligible, new).** `church-media-os`
   `.github/workflows/ci.yml` filters on `pull_request: branches: [main]`, so a PR based on a feature
   branch executes **no** `verify` and **no** `validate` job and reports nothing about having skipped
   them. Measured on #15 vs #14 (§6). Every stacked product PR in this programme — #15 today, and any
   future stack — carries no CI evidence until it is rebased onto `main`. The repair is a one-line
   trigger change (drop the branch filter, or add the stack bases), which would make the gate judge
   every product PR rather than only main-targeted ones. It is **not** applied here: widening an
   execution surface is a separate bounded change, and doing it inside a feature PR would make this
   PR's own gate evidence self-referential.

## 9. Next pulse — one recommended bounded move

**Media OS domain 12 (operational finance and costing), implemented against real PostgreSQL** —
because it is the highest-ranked *eligible* item after this pulse: item 6, unblocked, and the last of
the three ABSENT domains that no open PR already owns (domain 4 is PR #13, domain 10 is untouched but
ranks below costing for operational value in a media department that already tracks equipment
custody and production tasks).

It must not touch church-specific workflows, and it must not restate a cost as a confirmed figure:
the Farm OS provenance discipline (primary / derived / reconstructed / human-confirmed / unknown)
applies here too, and **unknown is not zero**.

Alternative if a human supplies the Farm OS identity decision first: implement M6 against the
selected credential model. That decision is the only thing blocking Deliverable 3's integration proof.

## 10. Authority required

- Merge decisions for church-media-os **#15**, **#14**, **#13**, **#12**; Arkadia **#822**, **#823**,
  **#816**, **#817**, and closure of the five superseded drafts. No merge was performed.
- **The Farm OS identity/credential decision** (§8 item 2) — new, and the only blocker on M6.
- Ratification or rejection of CONTRACT-01/02 as governing design.
- The §5.5 tenant-mapping approval.
- Entitlement-source decision.
- Any deployment, production data access, acceptance or commissioning act.

## 11. Status

**STATUS: COMPLETE** for the bounded move — implementation, tests, negative control, PR and this
record.

**The programme is not complete.** One integration proof exists for one product and now has a user
surface; the second product is blocked on an identity decision; tenant mapping, entitlement, every
acceptance and every commissioning gate remain open.
