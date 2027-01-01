# Pulse 104 — Three Farm OS domains were merged and `main` received none of them

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 104
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Farm OS (Deliverable 3)
**Repository:** `Arkadia-Oversoul-Prism/rhema-farm-os`

---

## 1. Pulse-start re-verification (nothing inherited)

| Claim inherited from pulse 103 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `08898620`, green | `git/ref/heads/main` + `check-runs` | **unchanged** — `08898620`, five checks `success`, `validate-workflow` `skipped` |
| Arkadia drafts = 5 (#914–#918) | `pulls?state=open` | **superseded** — **6** (#914–#919); #919 is pulse 103's own register PR |
| Media OS `main` = `93acb10f`, 0 open, green | `git/ref/heads/main` + `pulls?state=open` | **superseded** — 1 open: **#30** (pulse 103's composition), `UNSTABLE` |
| Farm OS `main` = `8c6c6ac`, #28 open and green | `git/ref/heads/main` + `pulls?state=open` | **unchanged** — `8c6c6ac`, #28 open, draft, `CLEAN` |

The six Arkadia drafts each append a register section on their **branch**, not on `main`: §19 (#914),
§20 (#915), §21 (#916), §22 (#917), §22–§23 (#918) and §24 (#919). `main` still ends at §15.1, so a
pulse that reads `main` alone reads a register four pulses behind the programme. All six were read.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode JWT verification | **No.** Authorization-model change, reserved to the owner. |
| 2 | Architectural — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | Broken pipelines — Arkadia `main` | **No.** Green at `08898620`. |
| 3 | Broken pipelines — Farm OS `main` | **No.** Red at `8c6c6ac`, but claimed: #28 is open and green. |
| 3 | Broken pipelines — Media OS `main` | Green; its stranded merges are claimed by #30. |
| 4 | Missing universal capabilities | No — #915–#918 claim `ASSET`, `RESOURCE`, `PRODUCTION`, `PERSON`, `EVENT` and their composition. |
| 6 | **Incomplete product workflows — three Farm OS domains merged and absent from `main`** | **Yes.** Nothing claimed it; #28 repairs the tree they were built on. |

Rank 3's *state* was red but its *repair* was already prepared; rank 6 in Farm OS was free.

## 3. The bounded move

`#25` (canine operations), `#26` (reporting/forecasting) and `#27` (workforce) were each opened with
the previous branch's head as the base, so the chain merged into itself and terminated on
`feat/farmos-reporting-forecasting`. Measured, not assumed:

```
c6ea0b1 (#24)  b209e4e (#25)  bdd2b80 (#26)  6186ddf (#27)   -> all ABSENT from main
canine  main=1 composed=7 | forecast main=0 composed=8 | workforce main=0 composed=7
```

Neither `#28` nor the chain contains the other, so `compose/farmos-stranded-domains-01` (`3926c38`)
is the only tree where both are present — which makes it the only tree on which the domains can be
verified at all.

### 3.1 Two resolutions, both parent blobs

| Path | Shape | Resolution |
| --- | --- | --- |
| `tests/e2e/workflows.test.mjs` | one conflicted hunk, HEAD side empty | take the incoming tail. `pr-28`'s blob is the chain tip's blob **minus exactly the 56-line `P. workforce` node**, so the composed file is byte-identical to the chain tip |
| `tests/unit/destructive-database-paths.test.ts` | **auto-merged to `#28`'s blob** (exact enumeration of 14 guard users) and then red | adopt the chain tip's blob (8 required users, none forbidden). The composed tree has **17** users because `canine-certificates`, `forecasts` and `workforce` adopt the guard — the very behaviour the same file's first test demands, so an exact enumeration reddens on the change it asks for |

The second is a **design** conflict that git did not report: it took one side cleanly, and that side's
pin is wrong for the composed tree. It is recorded as a design decision, not as a conflict resolution,
because no conflict existed.

## 4. Verification (executed, not asserted)

CI's own environment reproduced: PostgreSQL 16 server (docker) + client 16.16, `DATABASE_URL`,
`TEST_DATABASE_URL`, `ATOMIC_DATABASE_URL`, `BACKUP_TEST_ADMIN_URL` and `AUTH_*` as `validate.yml`
sets them.

| Step | Result |
| --- | --- |
| `prisma migrate deploy` on an **empty** database | **exit 0**, 15 migrations, `Database schema is up to date!` |
| `npm run typecheck` | **exit 0**, 0 errors |
| `npm run build` | **exit 0**, compiled |
| `npm run test:unit` | **279 / 279**, 13 suites |
| `npm run test:acceptance` | **29 / 29** |
| `npm run test:atomic` | **192 / 192** |
| `npm run test:e2e` | **17 / 17** — both `#28`'s node O and the chain's node P |
| `npm run test:backup` | **14 / 14** |

A first `typecheck` run reported eight errors in `tests/atomicity/workforce.test.ts`. They were the
**ungenerated Prisma client**, not the tree: `npx prisma generate` then `tsc --noEmit` exits 0. The
first failure is recorded because diagnosing it as a composition defect would have been wrong.

## 5. The finding this pulse corrects and does not repair

The register (§0.0) recorded that **no adapter exists for Farm OS**, because the catalogue reports
`adapter_state: "NOT_IMPLEMENTED"`. That is the dataclass default at
`solspire/platform_product_registry.py:65`; nothing derives it from either product repository.

Farm OS `main` carries a real read-only adapter (`src/lib/integration/arkadia/`, 11 modules;
`/api/integration/arkadia/{discovery,health}`; five test files) and it **executes** on this tree:
**83 unit nodes + 10 atomicity nodes, all passing** — case-insensitive identity binding,
division-scoped reads, no-grant reads nothing, revocation stops discovery before the reader is used,
discovery mutates nothing, `UNKNOWN` is not zero, pending approvals visible but not enactable.

D.3 items 1–4 and 8–9 therefore have executing repository evidence. The blocker is **re-stated, not
closed**: conformance of that adapter against the live platform, and any deployed observation, remain
open.

## 6. What this does not do

- **No product code was written.** Every line was already merged on `#24`–`#27`; this is a composition.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**
- **G5 is read from CI on this head**, not from the constituent PRs: nine green PR heads do not
  compose into a verified tree, which is the whole lesson of §3.1.
- **`#28` and the branches behind `#25`–`#27` become redundant** if #29 merges. Merge order is the
  human's.

## 7. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 104
**SANDBOX:** fresh session; `main`, the open queues and CI re-read from GitHub before any mutation
**DELIVERABLE:** Farm OS (Deliverable 3)
**REPOSITORY:** `Arkadia-Oversoul-Prism/rhema-farm-os`
**BASE SHA:** `8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef`
**FINAL SHA:** `3926c38c86f3f7c2010848255376cc68a3c866bb` (`compose/farmos-stranded-domains-01`)
**BOUNDED MOVE:** compose the three Farm OS domains stranded on non-`main` bases (`#25`–`#27`) onto
the pipeline repair (`#28`) and prove the composed tree executes the whole `validate` chain.
**IMPLEMENTATION:** merge of `6186ddf` onto `7315fef`; 40 files, +4435/−42; two resolutions, both
parent blobs; `docs/programme/evidence/pulse-104/` (`derivation.txt`, `composition.txt`,
`verification.txt`, `adapter-correction.txt`).
**TESTS:** migrations 15 from empty; typecheck 0 errors; build compiled; unit 279/279; acceptance
29/29; atomic 192/192; e2e 17/17; backup 14/14.
**CI:** `validate` and `validate-and-test` run on the pushed head; the result is recorded in PR #29.
G5 is **UNKNOWN** until read, not claimed.
**PR:** `Arkadia-Oversoul-Prism/rhema-farm-os#29` — **draft**, base `main`.
**EVIDENCE:** `rhema-farm-os` `docs/programme/evidence/pulse-104/`; register §25 (this PR).
**GATES CLOSED:** none. G2 evidence strengthened; nothing merges.
**GATES OPEN:** G5 (this head), G6 deployed leg, G7, G8, G9, G10; CONTRACT-01/02 unratified.
**BLOCKERS:** human merge of Farm OS #29 (or #28); human merges of Arkadia #914–#918 and Media OS
#30; `PERSON`/`EVENT` bindings sit in drafts; deployment authority for G6/G10; the Arkadia catalogue's
`adapter_state` is a constant and should stop being read as a measurement.
**NEXT PULSE:** the Farm OS **read-only integration proof** — the adapter exists and 93 nodes pass,
so the next honest gap is conformance against the platform contract
(`solspire/platform_adapter_conformance.py` needs a manifest from the product side) rather than
composing more heads.
**AUTHORITY REQUIRED:** merge of #29 / #28 (human-only under GOV-03/GOV-04); merges of the Arkadia
and Media queues; CONTRACT-01/02 ratification; deployment authority.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
