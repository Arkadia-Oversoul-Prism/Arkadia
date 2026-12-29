# Pulse 37 — the Media OS merge resolution discarded the schema its own migration creates

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 37
**Sandbox:** fresh session, 2026-12-29; all three canonical repositories re-read from GitHub
before any work
**Deliverable:** Media OS (Deliverable 2) — broken-build and migration-pipeline recovery
**Directive section J report:** section 8

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-measured against GitHub.

| Claim inherited from pulse 35 / pulse 36 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `89ee2c7c` | `gh api .../commits/main` | **advanced** to `accd44b8` (#848, #849, #850 merged) |
| Arkadia holds 0 open drafts | `gh pr list --state open` | **stale** — **2** open drafts (#851 register, #852 pulse-36 F-1 credential authorization) |
| Media OS `main` = `f53fe438`, 8 drafts | `gh api .../commits/main`, `gh pr list` | **stale on both counts** — `main` is `df3dd60d` and the queue is **empty** (#12–#19 all merged) |
| Farm OS `main` = `241ae03c`, 4 drafts | same | **stale** — `main` is `f8e10472`, queue **empty** (#7, #11, #12, #13 merged) |

**Pulse 36 is still open** (`#852`, draft). This pulse therefore did not touch its files and did not
repeat its move (credential-route authorization). The register section it adds is a single hunk at
line 305; this pulse's register record is appended at end-of-file, so the two are textually disjoint
and can merge in either order.

## 2. Move selection

Directive §F ranking applied to the blockers measured at pulse start:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data-integrity policy (non-human caller identity, entitlement, rate limits) | No — owner decision; F-1 already owned by open `#852` |
| 2 | CONTRACT-01 / CONTRACT-02 unratified | No — owner decision |
| 3 | **Broken build and migration pipelines — both product `main`s are red after their queues merged** | **Yes — selected** |
| 4 | Missing universal capability (platform-owned project / task / approval projection) | Needs a design decision |
| 5 | Integration contracts — the **deployed** leg | Blocked on deployment authority |
| 6 | Product acceptance suites tied to the domain lists | Yes, larger than one pulse |
| 7 | Adapter runbook / recovery procedure (G8) | Yes |

Rank 3 was selected because the programme's own merges produced it: the two product queues that
pulses 30–34 spent effort composing were merged on 2026-12-29 at 03:46Z and 03:53Z, and **both
`main` branches went red at the merge commit**.

| Repository | `main` | Checks at `main` |
| --- | --- | --- |
| `church-media-os` | `df3dd60d` | `CI` **failure**, `Church Media OS validation` **failure** (both stop at `Typecheck`) |
| `rhema-farm-os` | `f8e10472` | `Rhema Farm OS CI` **failure**, `validate` **failure** (`tsc` errors in `scripts/arkadia-integration-proof.ts`) |

Both are the same blocker class. Directive §C allows exactly one bounded move per pulse, so this
pulse took the Media OS one: it is the larger defect (a schema/migration disagreement, not only a
type error), and Farm OS is left as the next eligible move with its diagnosis already recorded in
§7.

## 3. The bounded move

**Make `church-media-os` `main` buildable again, and restore the content PR #19 was merged to
deliver.**

### 3.1 The defect is on `main`, and it arrived red

`gh api commits/df3dd60d/check-runs` → `CI` and `validate` both `failure`. The squash `df3dd60d`
carries the **identical tree** to PR #19's final head `2bacf2b3` (`a62d3aff`), and that head was
**already red before the merge**:

| Revision of PR #19 | `CI` | `validate` |
| --- | --- | --- |
| `9a01f19a` (earlier head) | success | success |
| `2bacf2b3` (**final head, a merge commit**) | **failure** | **failure** |

The human merge is not in question — the merge is the owner's act. The record matters because a
green *earlier* head is not evidence about the head that merged, and this programme's own register
treats "a green CI run" as scoped to the revision that produced it.

### 3.2 Cause: a merge resolution that took one side and lost the other

`2bacf2b3` is `Merge branch 'main' into prog/pulse-30-mediaos-queue-composition-01` with parents
`9a01f19a` (branch) and `aa975b1e` (main). For 6 of the 7 files it touched, the merge result is
**byte-identical to the main parent**, so the branch's content was discarded:

| File | merge blob | == parent 1 | == parent 2 |
| --- | --- | --- | --- |
| `prisma/schema.prisma` | `0dd8161a` | no | **yes** |
| `src/lib/integration/arkadia/client.ts` | `a571bdc7` | no | **yes** |
| `src/lib/integration/arkadia/contract.ts` | `78febdc8` | no | **yes** |
| `src/lib/validation/schemas.ts` | `1caede01` | no | **yes** |
| `tests/unit/arkadia-platform-client.test.ts` | `05c21b17` | no | **yes** |
| `src/components/shell/nav.ts` | `d7dace8c` | no | no (1 of 2 additions kept) |
| `src/lib/auth/policy.ts` | `66af1c25` | no | no (2 of 5 additions kept) |

Two consequences, and the first is the serious one:

1. **The schema and its own migration disagree.** `prisma/migrations/20261228090000_distribution_records/
   migration.sql` creates `DistributionDestinationStatus`, `DistributionRecordState`, `DeliveryMode`,
   `DistributionDestination` and `DistributionRecord`. The merged `prisma/schema.prisma` declares
   **0** of them. `prisma generate` therefore emits no such enums, and every consumer of the
   distribution domain fails to typecheck — 41 errors, led by
   `Module '"@prisma/client"' has no exported member 'DistributionRecordState'`.
2. **The CONTRACT-02 §6 envelope repair — the stated purpose of #19 — was discarded.** The merged
   `client.ts` reads only an ad-hoc `{"error":{"code"}}`; the declared
   `ARKADIA_ERROR_ENVELOPE_PATH` / `ARKADIA_ERROR_REQUEST_ID_PATH` reads and the correlator
   propagation exist only on the discarded side.

### 3.3 The repair, and why it is restoration rather than design

Restore the branch parent's blob for each of the seven files
(`git checkout 9a01f19a -- <the 7 files>`). The justification is mechanical, not aesthetic:

- every restored blob **is** the merge's own discarded parent — nothing was reconstructed by hand;
- for five of the seven files the branch parent is a **strict superset** of `main`
  (`diff aa975b1e 9a01f19a` → `prisma/schema.prisma` +74/−0, `contract.ts` +10/−0,
  `schemas.ts` +35/−0, `nav.ts` +2/−0, `policy.ts` +5/−0), so restoring it cannot drop anything
  `main` had;
- for `client.ts` and its test the difference is the repair itself (`+35/−23` and `+55/−34`), and
  the branch version is the one that reads the declared envelope paths.

No behaviour was invented, no dependency added, no schema written by hand, and no church-specific
workflow touched.

## 4. Observed results

| Measurement | Tree | Result |
| --- | --- | --- |
| `npx prisma generate` | repaired | OK (`Generated Prisma Client (v6.19.3)`) |
| `npx prisma validate` (with a dummy `DATABASE_URL`) | repaired | `The schema at prisma/schema.prisma is valid` |
| `npx tsc --noEmit` | repaired | **0 errors** |
| `npx tsc --noEmit` | **negative control**: only `prisma/schema.prisma` reverted to `df3dd60d` | **41 errors**, the same class CI reports |
| `npm run lint` | repaired | clean |
| `npx vitest run tests/unit` | repaired | **100 passed** (9 files) |

The negative control was performed by reverting **only** the schema to the merged blob and
regenerating the client, so it isolates the repair as the cause of the pass rather than attributing
a general clean run to it. The file was then restored and `tsc` returned to 0 errors.

`prisma validate` first reported `P1012: Environment variable not found: DATABASE_URL`. The schema
*loaded*; the validator stopped on the datasource URL. Re-run with a syntactically valid but
unreachable URL it validates. Recorded rather than silently corrected, because a validator's failure
mode is not a verdict on the model.

## 5. What this does not establish

- **Integration tests and the production build were not run in this sandbox** (they need the
  PostgreSQL service). They are measured by the PR's own CI at the same head and **pass** — see §9.
- **`main` stays red until a human merges the repair.** The evidence is about the branch.
- **Vercel Preview on the PR failed** (`Deployment has failed`). This is register blocker 4 — the
  Preview environment has no `DATABASE_URL` — and it reproduces on `main` without the variable. It is
  pre-existing and not attributable to this branch.
- **Farm OS `main` is still red** (`f8e10472`): `scripts/arkadia-integration-proof.ts` does not
  typecheck (three errors at lines 211, 286). Diagnosed in §7, not repaired here — one bounded move
  per pulse.
- No merge, no deployment, no production data, no credential change, no acceptance.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL — unchanged; a schema restored to agree with its own migration |
| G2 Implementation | PARTIAL | **advanced** — the distribution domain and the adapter envelope repair now exist on the branch instead of only in a discarded merge parent |
| G3 Security | PARTIAL, open | PARTIAL — unchanged; the envelope repair carries the platform's `request_id` correlator into adapter failures, which is provenance, not an authorization control |
| G4 Testing | PARTIAL | PARTIAL — 100 unit nodes green; integration suite delegated to CI |
| G5 CI | **RED on `main`** (`CI`, `validate`) | branch CI pending at the time of writing (§9); `main` goes green only on a human merge |
| G6 Integration | PARTIAL | PARTIAL — the adapter's envelope read is restored in source; the **deployed** leg remains unmeasured |
| G7 / G8 / G9 / G10 | OPEN | OPEN — no authorised identity, no runbook, no acceptance, no commissioning |

**No programme gate was closed by this pulse.** A buildable branch is not a capability, and a merge
is not an acceptance.

## 7. Farm OS, diagnosed but not repaired (the next eligible move)

`rhema-farm-os` `main` `f8e10472` fails `validate-and-test` at `npm run typecheck`:

```text
scripts/arkadia-integration-proof.ts(211,37): error TS2322: Type 'Promise<{ divisionId: string | null; }[]>' is not assignable to type 'Promise<FarmDivision[]>'
scripts/arkadia-integration-proof.ts(211,45): error TS2345: Argument of type 'FarmDivision[]' is not assignable to parameter of type '{ divisionId: string | null; }[]'
scripts/arkadia-integration-proof.ts(286,56): error TS2339: Property 'subject_ref' does not exist on type 'MappedIdentity'
scripts/arkadia-integration-proof.ts(286,94): error TS2339: Property 'provider' does not exist on type 'MappedIdentity'
```

The `select` shape at line 211 and the `MappedIdentity` field names at line 286 disagree with the
types the file imports. That is a proof-script type defect introduced by the #13 merge, not a
product-domain defect, and it is bounded. It is the recommended next move.

## 8. Directive §J report

- **PROGRAMME:** Arkadia Ecosystem Integration Programme
- **PULSE:** 37
- **SANDBOX:** fresh session, 2026-12-29
- **DELIVERABLE:** Media OS (Deliverable 2) — broken-build and migration-pipeline recovery
- **REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (record in `Arkadia-Oversoul-Prism/Arkadia`)
- **BASE SHA:** `df3dd60db075ccec4069420115932a6929fb193e` (`church-media-os` `main`);
  register base `accd44b8a0afc6b77dcfea59171c41251bb1ce29` (`Arkadia` `main`)
- **FINAL SHA:** `c7b34c563844b74d629ccdbc2418ab901cfaf838` (repair commit)
- **BOUNDED MOVE:** restore the seven files the `2bacf2b3` merge resolution discarded, so the
  Prisma schema declares the objects its own migration creates and the CONTRACT-02 §6 envelope
  repair is present
- **IMPLEMENTATION:** 7 restored blobs; no new code, no new dependency, no hand-written schema
- **TESTS:** §4
- **CI:** §9
- **PR:** `church-media-os` **#20** (draft) — `fix/mediaos-restore-merge-loss-01`
- **EVIDENCE:** `docs/programme/evidence/pulse-37/`
- **GATES CLOSED:** none in the programme's vocabulary
- **GATES OPEN:** G5 on `main` for both products, G6 deployed leg, G7, G8, G9, G10; CONTRACT-01/02
  unratified; F-1 owned by open `#852`
- **BLOCKERS:** Farm OS `main` typecheck (bounded, §7); the 3 pre-existing programme blockers
  (ratification, deployment observation, authorised identity)
- **NEXT PULSE:** repair the Farm OS proof-script typecheck (§7) — same blocker class, same
  bounded shape, different repository
- **AUTHORITY REQUIRED:** merge of `church-media-os` #20 and of Arkadia #852; ratification of
  CONTRACT-01/02; deployment and acceptance
- **STATUS:** COMPLETE (bounded move), programme not complete

## 9. CI at the exact head

`church-media-os` PR **#20**, head `c7b34c563844b74d629ccdbc2418ab901cfaf838` (base `main`
`df3dd60d`). Both checks that are **red on `main`** are **green at this head**:

| Check | `main` `df3dd60d` | this head `c7b34c56` |
| --- | --- | --- |
| `Typecheck, lint, tests, build` (`CI`) | **failure** (stops at Typecheck) | **success** — 1m31s |
| `Church Media OS validation` (`validate`) | **failure** (stops at Typecheck) | **success** — 1m57s |
| `Vercel Preview Comments` | n/a | success |
| `Vercel` (Preview deployment) | n/a | **failure** — pre-existing, see below |

This matters beyond a typecheck: `CI` applies the migrations to an isolated PostgreSQL service and
runs the unit **and integration** suites and the production build, and `validate` applies migrations
to isolated PostgreSQL, seeds KLCC, verifies KLCC counts and tenant boundaries, re-runs the seed to
prove idempotency, then re-verifies. Both passing means the restored `schema.prisma` and
`20261228090000_distribution_records/migration.sql` agree against a real database — the exact
property the merged tree broke.

`Vercel` Preview fails on this PR. It is register **blocker 4** (the Preview environment has no
`DATABASE_URL`) and reproduces on `main` without that variable, so it is pre-existing and not
attributable to this branch. It is not a pass and is not counted as one.
