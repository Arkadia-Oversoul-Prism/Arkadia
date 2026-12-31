# Pulse 60 — Farm OS: the actor's organisation is part of its identity

**Date:** 2026-12-30
**Deliverable:** Farm OS (3) / cross-product foundation (1)
**Repository:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**Base:** `36f71ca` (`feat/farmos-ai-capture-knowledge-01`, stack top; `main` is `f8e10472`)
**Head:** `583b880e` — PR **#19**, draft, base `feat/farmos-ai-capture-knowledge-01`
**Register:** §24

## 1. Blocker selected

Directive §F ranks security and data-integrity first. Pulse 59 recorded
`src/lib/access.ts::assertDivisionAccess` as org-blind for `ADMIN`/`EXECUTIVE` and deferred it. The
dependencies are satisfied (it is a code property of a file, blocked on nothing), so it is the highest
eligible move. The broken product mains are class 3 and their repairs are **blocked on human merge**
(#14, #20), so they were left alone.

## 2. What the measurement changed about the defect

The recorded defect was the write-side bypass: an administrator of another organisation passes
`assertDivisionAccess` for a division id it has learned. Measured at the source, the cause is one level
up:

```ts
// src/lib/session.ts, before
return { id: user.id, name: user.name, role: user.role, ... };   // User.orgId discarded
```

`Actor` carries no organisation, so no helper *can* be organisation-scoped. `visibleDivisionIds`
returned `null` for an org-wide role and sixteen call sites turned `null` into `{}` — an unfiltered
query. Reads therefore spanned every organisation **without the caller learning any id**.

`grep -c` on the private workarounds: `actorOrgId(` appears three times (`harvests`, `inventory`,
`ai-capture`) plus `actorOrg(` in `procurement` — four services patching one cause locally, each with a
comment that names it.

## 3. Change

`Actor.orgId`; `session.ts` and the adapter's `toActor` populate it. `assertDivisionAccess` requires the
division to belong to the actor's organisation before the org-wide early return.
`visibleDivisionIds` returns concrete ids for every role. Sixteen sentinels removed.
`organisation.ts` scopes division/user/location/settings reads, creates accounts and divisions in the
actor's organisation, and refuses cross-organisation grants. Three `actorOrgId()` lookups deleted.

Refusals stay distinct: outside the organisation → `404` (concealed, so the refusal is not an existence
oracle); inside without the level → `403`.

## 4. Evidence

`npx tsc --noEmit` 0 errors. Unit 211, acceptance 24, atomicity **136** (125 + 11 new), e2e **15**.
PostgreSQL 16 in a disposable container. Backup suite **NOT RUN**: `spawnSync psql ENOENT`, `apt` blocked
— environment, not the tree, and identical on the base.

`tests/atomicity/org-isolation.test.ts` — two organisations, an administrator in each: tenancy boundary,
concealment/refusal split, register and summary scoping, creation landing in the actor's organisation,
cross-organisation grant and write refusal.

**Negative control:** `access.ts` reverted to the pre-repair shape reddens exactly **5** of 11 nodes;
file restored byte-identically (`sha256sum -c` OK). The 6 that pass on both trees are enforced in
`organisation.ts` and are reported as such.

**A regression the type checker could not see.** The first full run failed e2e H on
`church-owned assets must stay distinguishable`: an asset may be recorded **without a division**, and a
concrete-id filter excluded it. The behaviour that predates the boundary is preserved by
`withOrgWideRows`, which keeps unattributable rows visible to any actor who can see at least one
division and shows them to nobody who can see none. This is why the slice is not declared on `tsc`
alone.

## 5. Found and not repaired

1. Only `Division` and `User` carry `orgId`; `Customer` carries neither `orgId` nor `divisionId`. Eight
   more models reach a tenant only through a nullable `divisionId`. Attributing those rows needs a
   column **and a backfill** — a data decision, so a separate bounded move.
2. The four concealment wrappers are redundant for the cross-organisation case; removal is a cleanup.
3. `procurement::actorOrg` returns organisation *and currency*; kept.

## 6. Gates

G1/G3 this change · G2/G4 measured · G5 read at `583b880e` · G6 unaffected (adapter already org-scoped)
· G7/G9/G10 **open**. Nothing `DELIVERED`, nothing merged, nothing deployed.

## 7. Next eligible bounded move

Entity tenancy: give the tenant-less entities an `orgId` (starting with `Customer`, which has no
division at all so its records are invisible to the boundary entirely), with a backfill that classifies
existing rows as **unknown** rather than guessing — an unknown attribution is not zero, the same
principle domain 14 already encodes. This is a migration, so it needs an explicit decision on
backfill semantics before implementation.
