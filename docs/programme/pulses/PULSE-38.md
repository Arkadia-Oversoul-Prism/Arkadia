# Pulse 38 — Farm OS build recovery

**Date:** 2026-12-29
**Deliverable:** Farm OS (Deliverable 3) — broken build and migration pipeline recovery
**Repository changed:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**Programme record:** this repository (`Arkadia-Oversoul-Prism/Arkadia`)
**Authority:** none exercised. No merge, deployment, production data access, credential
change or acceptance. `main` stays red until a human reviews and merges.

---

## 1. Selection — why this move

Directive section F ranks a broken build and migration pipeline third, ahead of every
missing capability and contract. At pulse start, measured rather than carried over:

| Repository | `main` | Open PRs | Checks at `main` |
| --- | --- | --- | --- |
| `Arkadia` | `accd44b8` | 2 drafts (#851, #852) | green |
| `church-media-os` | `df3dd60d` | 1 draft (#20) | **CI failure, validate failure** |
| `rhema-farm-os` | `f8e10472` | **0** | **CI failure, validate failure** |

Media OS already had its repair open as #20 (pulse 37), so the only red `main` with no
repair in flight was Farm OS. That is the eligible move: a red pipeline blocks every
other gate in that product, and nothing else in this pulse could be verified against it.

Pulse 37 had already diagnosed the first cause (§7 of `PULSE-37.md`). This pulse
re-derived it from a fresh clone instead of trusting the record, then found that the
diagnosis was correct but **incomplete** — a second, independent cause sits behind it.

## 2. The blocker, measured

Both Farm OS workflows run `npm run typecheck` before anything else, so a typecheck
failure makes every downstream step unreachable — build, unit, acceptance, atomicity,
end-to-end, backup. Four diagnostics, exit 2 (`evidence/pulse-38/typecheck-before-after.txt`):

```text
scripts/arkadia-integration-proof.ts(211,37): error TS2322 Promise<{divisionId: string|null}[]> is not Promise<FarmDivision[]>
scripts/arkadia-integration-proof.ts(211,45): error TS2345 FarmDivision[] is not {divisionId: string|null}[]
scripts/arkadia-integration-proof.ts(286,56): error TS2339 Property 'subject_ref' does not exist on type 'MappedIdentity'
scripts/arkadia-integration-proof.ts(286,94): error TS2339 Property 'provider' does not exist on type 'MappedIdentity'
```

**This is not merge-loss.** The file is new in the merge's second parent and the merge kept
it byte-identical (`f8e10472^1` absent, `f8e10472^2` = `f8e10472` = `a1e82c21`). Nothing was
discarded; the file was authored and merged without ever compiling. The distinction matters
because pulse 37's finding was the opposite shape and the two must not be conflated.

Behind the typecheck sat a second cause: once the typecheck is repaired, `npm run
test:acceptance` still fails, so repairing only the diagnosed defect would have left `main`
red. That is why this pulse did not stop at the first cause.

## 3. Repair — two causes, two commits

### 3.1 The proof script typechecks (`68a52fe`)

*Divisions scope by their own id.* The stand-in port reused the `divisionId`-keyed helper for
`readDivisions`, but a division has no `divisionId` column. The old call was wrong in two
ways, not merely untyped: it filtered on a field divisions do not have, and it ignored
`isActive`. The production reader is the specification:

```ts
// repository.ts::readDivisions — what the stand-in now mirrors
const scopeFilter = scope.divisionIds === null ? {} : { id: { in: scope.divisionIds } };
return prisma.division.findMany({
  where: { orgId: scope.orgId, isActive: true, ...scopeFilter },
  take: scope.limit
});
```

An empty scope still stays empty — it is never widened to "all", which is the fail-closed
direction the contract states for a tenant boundary.

*The platform claim is reported, not dropped.* The summary printed `subject_ref`/`provider`
from `MappedIdentity`, which is the **Farm** mapping. `discover()` verified the platform claim
and then discarded it, so the proof could not name the platform subject it had bound — the
one fact a cross-product proof exists to establish. `IntegrationDiscovery` now reports it as
`claim`, and the summary reads it from there. Additive, read-only, and no new field class:
the claim's email is the value the binding already matched the Farm record on.

### 3.2 The domain audit stops requiring a live gap (`5aafa0c`)

With the typecheck fixed, `test:acceptance` fails on one node:

```text
AssertionError: Expected values to be strictly equal:
+ actual - expected
+ 'PRESENT'
- 'ABSENT'
```

Measured drift at `f8e10472` — one domain, improved:

| | PRESENT | PARTIAL | ABSENT |
| --- | --- | --- | --- |
| declared | 7 | 7 | 1 |
| measured | 8 | 7 | 0 |

Domain 2 ("Land, facilities and infrastructure") is the only declared `ABSENT` domain, and the
facilities register landed as #11 (`c6b5234`), so all three of its required items resolve.
Its declared gap prose is obsolete: `Location` now carries `facilityType`, `status`,
`areaHectares` (extent, nullable so unknown is not zero), `nominalCapacity` and `parentId`
(hierarchy), and `FacilityMaintenance` records verification.

**The contract says which side is the defect.** `domain-contract.ts` documents `state` as
*"State measured at the base revision. A floor: improvement is allowed, regression is not."*,
and `findings()` reports only a measurement ranking *below* the declared floor. So the
declaration is not the defect — the test's premise was: it read the live `ABSENT` domain out
of `FARM_DOMAINS` and required the corpus to still contain a gap.

The repair demonstrates the "resolves none" leg on a claim with no evidence, which is what
the assertion is about (`measure`, not the current corpus), and keeps the PRESENT leg on the
live corpus. The regression direction stays covered by the two existing negative controls,
untouched.

**Deliberately not done:** domain 2's floor was left at `ABSENT`. Raising a floor changes the
programme's completeness claim for a directive domain, which is an audit decision with its own
evidence. The measured state is recorded here instead, so the durable record is true without a
build-recovery change asserting it.

## 4. Tests

| Check | Local (sandbox) | CI at `5aafa0ce` |
| --- | --- | --- |
| `npm run typecheck` | 0 errors (base: 4, exit 2) | success |
| `npm run build` | exit 0 | success |
| `test:unit` | 144 / 144 | success |
| `test:acceptance` | 24 / 24 (base: 1 fail) | success |
| `test:atomic` | not run — no PostgreSQL here | success |
| `test:e2e` | not run — no PostgreSQL here | success |
| `test:backup` | not run — no PostgreSQL here | success |
| Prisma migrations applied + status verified | not run — no PostgreSQL here | success |

Three negative controls were run and then restored byte-identically
(`evidence/pulse-38/local-suites.txt`): removing `claim: subject` reddens exactly the new
assertions (19/20); giving the synthetic no-evidence claim one resolvable model reddens the
repaired assertion (7/9); and the pre-repair tree is its own control for the acceptance defect
(8/9 on clean `f8e10472`, measured before any edit).

**Limitation, stated rather than papered over:** the proof script's stand-in port has no unit
test of its own — it is a script with a top-level `main()`, and importing it would execute that
entrypoint. The division-scoping repair is held by the type system plus its mirroring of
`repository.ts::readDivisions`, whose behaviour *is* covered against a real database by
`tests/atomicity/arkadia-integration-readers.test.ts` (CI ran it at the exact head). A
behavioural test of the stand-in needs the script to expose its port, which is a refactor this
bounded move deliberately does not make.

## 5. CI

Head `5aafa0ce9ae91f2fcf36458b6c7a48a1d73789b7`, PR #14 (draft). Every check-run `success`:
`validate`, `validate-and-test`, `Vercel`, `Vercel Preview Comments`. The `validate` job's
steps were read individually rather than inferred from the job conclusion, because a green job
is not evidence that tests ran: all fifteen steps executed, including the three
PostgreSQL-dependent suites (`evidence/pulse-38/ci-at-head.txt`).

This is evidence about **the branch**, not about `main`. `main` `f8e10472` remains red until
the PR is merged.

## 6. Gates

- **G1 architecture** — closed for this change: the stand-in now mirrors the production
  reader, and the discovery result gained one additive read-only field.
- **G2 implementation** — closed: the pipeline steps that were unreachable now execute.
- **G3 security** — not applicable and not claimed: no authorization, tenant or data-handling
  change. The division scope stays fail-closed.
- **G4 testing** — closed for this branch (unit, acceptance, atomicity, e2e, backup, migrations
  all green in CI).
- **G5 CI** — closed at `5aafa0ce`; **open for `main`** until merge.
- **G6 integration** — **open.** No live platform run: `ARKADIA_PLATFORM_BASE_URL` and a
  bearer token are not available here, so the proof script was typechecked, not executed
  against a running Arkadia One.
- **G7 operational acceptance** — **open.** No authorised identity has exercised a Farm
  workflow.
- **G8 documentation** — unchanged by this pulse.
- **G9 human acceptance** — **open**, and human-only.
- **G10 commissioning** — **open**, and human-only.

## 7. Remaining blockers, in rank order

1. **Merge of Farm OS #14** (human). Until then `main` is red, which is the blocker this pulse
   addresses.
2. **Merge of Media OS #20** (human). Its repair is complete and green on its branch; `main`
   `df3dd60d` stays red until merged.
3. **Merge of Arkadia #852** (human). Closes the F-1 credential-authorization finding; #851 is
   bookkeeping for the already-merged execution-authority pulse.
4. **G6 for both products** — needs a running platform and a bearer token.
5. **CONTRACT-01 / CONTRACT-02 ratification**, **G7**, **G9**, **G10** — human authority.
6. **Domain 2's declared floor** — measured PRESENT; raising the floor is an audit decision.

## 8. Directive section J report

- **PROGRAMME:** Arkadia Ecosystem Integration Programme
- **PULSE:** 38
- **SANDBOX:** fresh session, 2026-12-29
- **DELIVERABLE:** Farm OS (Deliverable 3)
- **REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os`; record in `Arkadia-Oversoul-Prism/Arkadia`
- **BASE SHA:** `f8e10472aac93a4034943d80fb5c46d3fa7bae21` (Farm OS `main`);
  register base `accd44b8a0afc6b77dcfea59171c41251bb1ce29` (Arkadia `main`)
- **FINAL SHA:** `5aafa0ce9ae91f2fcf36458b6c7a48a1d73789b7` (`fix/farmos-proof-script-typecheck-01`)
- **BOUNDED MOVE:** restore the Farm OS build pipeline, whose typecheck gate made every
  downstream step unreachable and which had a second, independent cause behind it
- **IMPLEMENTATION:** 2 commits — the proof script's division scoping and claim reporting
  (+ a `claim` field on `IntegrationDiscovery`), and the domain audit's live-gap premise
- **TESTS:** §4 — local typecheck/unit/acceptance/build plus three negative controls; CI
  covers the three PostgreSQL-dependent suites this sandbox cannot run
- **CI:** §5 — `5aafa0ce`, all checks `success`, all fifteen `validate` steps executed
- **PR:** `rhema-farm-os` **#14** (draft) — `fix/farmos-proof-script-typecheck-01`
- **EVIDENCE:** `docs/programme/evidence/pulse-38/`
- **GATES CLOSED:** G1, G2, G4, G5 (branch only)
- **GATES OPEN:** G5 on `main` (pending merge), G6, G7, G8 unchanged, G9, G10
- **BLOCKERS:** §7
- **NEXT PULSE:** raise domain 2's declared floor to its measured `PRESENT` with the schema
  evidence, and re-measure the whole 15-domain table — it is the one place where the
  declaration is now measurably behind the tree, and it is the prerequisite for the Farm OS
  acceptance suite to describe the product truthfully
- **AUTHORITY REQUIRED:** merge of `rhema-farm-os` #14, `church-media-os` #20, Arkadia #852;
  ratification of CONTRACT-01/02; a platform base URL and bearer token for G6; deployment,
  operational acceptance and commissioning
- **STATUS:** COMPLETE (bounded move); programme not complete
