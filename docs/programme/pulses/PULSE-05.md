<!-- Extracted verbatim from p816 (docs/programme/ARK-ECOSYSTEM-001-REGISTER.md), the branch that owns this pulse.
     Append-only: later pulses must not edit this file. -->

## Pulse 05 — Media OS domain audit + review/approval domain — 2026-12-27

**PROGRAMME:** Arkadia Ecosystem Integration Programme
**PULSE:** 05
**SANDBOX:** fresh automation session (no pre-cloned state; all three repositories re-read from
GitHub, nothing carried over from pulse 04's sandbox)
**DELIVERABLE:** Media OS (Deliverable 2)
**REPOSITORIES:** `Arkadia-Oversoul-Prism/church-media-os` (implementation), `Arkadia-Oversoul-Prism/Arkadia` (this register)
**BASE SHA:** church-media-os `f53fe438f4294d2d4c30e54731b13b51b871413d`; Arkadia `a64b7a9cb90819b3ddb56b9e69004da701a7aa30`
**FINAL SHA:** church-media-os `fded572` → `d69c13b` on `feat/mediaos-review-approval-domain`; this register's own commit on `docs/programme-register-pulse-05`
**PR:** church-media-os **#12** (draft); this register update is a second draft PR

**RE-RANKING AT PULSE START.** Section F ranks security/data-integrity first, and pulse 04 spent its
whole budget there: idempotency keys are implemented on draft PR **#813** and its checks are 17
`success` / 1 `skipped` / 2 provider failures. That work is *done and unmerged*; merging is a human
act, so no further agent move can advance item 1. Items 2 (contract ratification), 4 (Vercel Preview
environment), 5 (entitlement source) and 1's remaining half (non-human identity contract) are all
human decisions. Under section F the highest-ranked **eligible** move is therefore item 7 — unaudited
product scope — which this register had never measured for either product. Deliverable 2 and 3 both
sat at "domain coverage not audited", so a fifth foundation pulse would have left the two product
vertical at zero measured progress.

**BOUNDED MOVE.** Audit the 13 required Media OS domains against the real application, then implement
the single highest-value `ABSENT`/`PARTIAL` domain. Section 2 carries the resulting domain × evidence
table (6 `PRESENT`, 3 `PARTIAL`, 3 `ABSENT`). Domain 9 — **review, revision and approvals** — was
chosen over the three `ABSENT` domains because the absence was a *workflow* hole in a surface that
already exists (an asset can reach `REVIEW` but cannot be sent back), it needs no new external
integration, and it strengthens the audit trail every other domain depends on.

**IMPLEMENTATION (church-media-os)**

- `prisma/schema.prisma`: `ReviewDecision` enum and `MediaReview` model — decision, rationale,
  reviewer, and the **exact `MediaVersion` reviewed** (`mediaVersionId` + `versionNumber`), with
  `onDelete: Cascade` from the asset and `Restrict` from the version so a reviewed version cannot
  vanish under its decision. Additive migration `20261227001147_media_reviews`: one enum, one table,
  three indexes, four FKs. No column drops, no enum change, no data rewrite.
- `src/lib/domain/media.ts`: `REVIEW → ORIGINAL` added to the transition map as a recorded
  *changes requested* decision (the only exit from `REVIEW` before this was approval or archive). Both
  decisions now run through `transitionMedia`: `media.approve` permission, department scope, a
  mandatory ≥ 10-character rationale for change requests, a latest-version lookup inside the
  transaction, an optimistic `lifecycle: "REVIEW"` predicate on the update, one `MediaReview` row and
  one `ActivityEvent` in the same transaction.
- `src/app/actions/media.ts`: `decideMediaReviewAction` maps the reviewer's choice onto
  `APPROVED`/`ORIGINAL` and calls the same domain function — there is no second path into the state
  machine.
- `src/app/(app)/media/[id]/page.tsx`: decision form (approve / request changes + note) shown only in
  `REVIEW` to roles holding `media.approve`, plus an append-only **Review history** card showing
  decision, version, reviewer, time and a `Self-reviewed` badge.
- Deliberate design choice, stated so it is not mistaken for an omission: **self-review is labelled,
  not blocked.** A single-operator church must still be able to approve its own work; blocking it
  would have broken a real workflow and hidden nothing. The fact is recorded in the activity metadata
  (`reviewerIsUploader`) and surfaced in the UI.

**TESTS (real PostgreSQL 17 in a disposable `postgres:17` container, no mocks)**

| Command | Outcome |
| --- | --- |
| `npm test` on `f53fe438` (baseline, before any change) | **67 passed / 67** |
| `npm test` on the branch | **78 passed / 78** (12 files) |
| `npm run typecheck` | clean |
| `npm run lint` | clean |
| `npm run build` | compiled; route table emitted |

`tests/integration/media-review.test.ts` — 11 nodes: approval bound to the reviewed version; missing
or short rationale refused with a 422 field error and no row written; changes requested returns the
asset to its author and history reads `[CHANGES_REQUESTED v1, APPROVED v2]` with the first row
unmodified; approval is not inherited by a new version (and publishing is refused until re-approved);
a decision on a non-`REVIEW` asset is a 409; two concurrent reviewers produce one decision and one
row; `VOLUNTEER`/`VIEWER` refused; department leads confined to their department and to
department-scoped assets; another institution's asset is `NotFoundError` on decide and `null` on read;
self-review recorded in the audit metadata; the detail read exposes the history with the reviewer name.

**NEGATIVE CONTROLS** (each mutates `src/lib/domain/media.ts`, runs one node, restores the file
byte-identically — `diff -q` clean): removing `REVIEW → ORIGINAL` reddens the changes-requested node;
removing the rationale requirement reddens the validation node; binding the review to the *first*
version instead of the latest reddens the version-binding node. **One control did not discriminate and
is recorded rather than hidden:** removing the `lifecycle: "REVIEW"` predicate from the guarded
update left the concurrency node passing, because the losing caller usually reads the post-commit
lifecycle and is rejected by the transition check. That predicate is defence in depth against the
true interleaving, not a test-proven path; the test comment says so.

**A SECOND, UNPLANNED DEFECT WAS REPAIRED AND IS DECLARED.** PR #12's first CI run failed
`validate` on `tests/unit/firebase-session.test.ts::rejects a modified cookie` — a node this pulse
never touched. Measured on unmodified `main` `f53fe438`: **2 failures in 40 runs (~5%)**, so every PR
in this repository carried a random red gate. Cause: the node flipped the last base64url character of
the cookie, i.e. of the 43-character HMAC, whose final character carries only two unused bits — `a`
and `b` decode to byte-identical signatures, so the tampered cookie is *correctly* accepted. The node
now tampers with the payload, a significant signature character and a trailing segment; measured
**0 failures in 40 runs** after the change, and deleting the `timingSafeEqual` check reddens it (so it
still tests the HMAC). This is section F item 3 (broken test pipeline), which ranks above the product
work this pulse chose, and it is a test-only change inside the same repository.

**CI:** church-media-os `#12` head `d69c13b3f89886813242fd976c9c26fc90bd976a` — `validate`
**pass**, `Typecheck, lint, tests, build` **pass**, `Vercel Preview Comments` **pass**. The `Vercel`
**deployment** status is `fail`, and it is classified as the documented Preview-environment gap
(blocker 4), not as a defect of this branch: built locally with no `DATABASE_URL` at all, both
`main` `f53fe438` and this branch fail identically (`exit 1`, `UnsafeDatabaseError: DATABASE_URL is
not set` raised from `.next/server/app/api/auth/demo`). `main`'s own Vercel status is `success`
because main is deployed to the environment that *has* the variable. Arkadia `main` `a64b7a9c` was
not re-measured this pulse.

**ENVIRONMENT NOTE.** The automation sandbox injects `DATABASE_URL`/`TEST_DATABASE_URL` for an
unrelated database; `src/lib/db/safety.ts` refuses it and the tests must be run with both unset. After
checking out `main` to measure the flake, `prisma generate` must be re-run on the branch — a stale
client (no `mediaReview` delegate) produced 13 spurious failures that were mistaken for a regression
for one run. Both facts are recorded because they will recur.

**GATES CLOSED:** **G5 for church-media-os PR #12 head `d69c13b`** (every GitHub Actions check
`success` on the exact submitted head). At programme level nothing closed. **G2** for Media OS domain
9 moved from PARTIAL to IMPLEMENTED; **G4** gained 11 nodes against real PostgreSQL plus a de-flaked
node; the Media OS test pipeline defect (random ~5% red `validate`) is closed on evidence.
**GATES OPEN:** G1, G2 (entitlement source, non-human identity, `SUSPENDED` installation endpoint,
both adapters; Media OS domains 4, 10, 12 and the `PARTIAL` halves of 3, 8, 11, 13), G3, G6, G7, G8,
G9, G10.

**AUTHORITY REQUIRED:** merges of church-media-os #12, Arkadia #813 and this register PR; the four
human decisions in section 9.

**STATUS: COMPLETE** for the bounded move.
