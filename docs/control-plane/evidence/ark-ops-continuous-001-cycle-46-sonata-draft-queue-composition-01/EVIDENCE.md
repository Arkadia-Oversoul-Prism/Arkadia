# Cycle 46 — the Sonata draft queue does not compose, and one draft now does

**Cycle:** 46 (fix record; no bare `…-cycle-46/` directory is created, following the
two-record convention in `docs/control-plane/evidence/ark-ops-continuous-001/LEDGER.md`)
**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01` (multi-repository hourly Weaver)
**Contract:** `ARK-OPS-CONTINUOUS-001`
**Execution timestamp:** 2026-11-29T02:06Z (sandbox); measurements 02:07Z–02:25Z

## 1. Reconstruction (measured, not inherited)

| field | value |
|---|---|
| authenticated identity | `Arkadia-Oversoul-Prism` (`gh api user`) |
| Arkadia `main` | `8f746f9eab6df51733f6d43c8bab26af63eb6471` (2026-11-27T00:13:03Z) |
| sonata default branch | `feature/sonata-tts-app` (discovered, not `main`) @ `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` |
| family-safety-network `main` | `18c729735fd428622ea70b76571aa38e518a9774` |
| open PRs | Arkadia 64 · sonata 5 · FSN 14 — **all drafts** |

**Fairness input at pulse start**, read from the derived ledger rather than memory:

| repository | `last_progress_at` |
|---|---|
| sonata | 2026-11-28T15:18:50Z |
| family-safety-network | 2026-11-28T17:10:38Z |
| Arkadia | 2026-11-29T01:14:03Z |

Oldest verified clock → **sonata**. Cycle 45 selected Arkadia because sonata and FSN were both
recorded `blocked`; this pulse re-derived that block instead of inheriting it.

**The block as cycle 45 recorded it:** every actionable Sonata slice is owned by an open draft,
so the only remaining step is human review. That is true of each PR. It was never tested on the
**queue**: the five drafts had not been compared with each other.

## 2. The defect: ten of ten PR pairs conflict

GitHub compares each PR with its base and never with another PR, so five
`MERGEABLE/CLEAN` heads can still be mutually unmergeable. Measured with
`git merge-tree --write-tree --name-only` over the five fetched PR heads:

```
#9  + #10 : CONFLICT  MainActivity.kt, ci-evidence.log, SONATA_IMPLEMENTATION_LEDGER.md
#9  + #11 : CONFLICT  ci-evidence.log, SONATA_IMPLEMENTATION_LEDGER.md
#9  + #12 : CONFLICT  SONATA_IMPLEMENTATION_LEDGER.md
#9  + #13 : CONFLICT  ci-evidence.log, SONATA_IMPLEMENTATION_LEDGER.md
#10 + #11 : CONFLICT  ci-evidence.log, SONATA_IMPLEMENTATION_LEDGER.md
#10 + #12 : CONFLICT  SONATA_IMPLEMENTATION_LEDGER.md
#10 + #13 : CONFLICT  ci-evidence.log, SONATA_IMPLEMENTATION_LEDGER.md
#11 + #12 : CONFLICT  SONATA_IMPLEMENTATION_LEDGER.md
#11 + #13 : CONFLICT  ci-evidence.log, SONATA_IMPLEMENTATION_LEDGER.md
#12 + #13 : CONFLICT  SONATA_IMPLEMENTATION_LEDGER.md
```

Ten of ten. `docs/SONATA_IMPLEMENTATION_LEDGER.md` accounts for **all ten**; `ci-evidence.log`
for six; exactly **one** pair (`#9 + #10`) conflicts in **source** (`MainActivity.kt`).

This is a property of two single-append-point files, not of any one change: all five branches
append at end-of-file, and each appended section is individually correct.

`#12`'s own record had already named the repair and declined it:

> Recorded, not repaired: giving each slice its own evidence file (and letting the ledger
> reference it) would remove the class. That is a repository-structure change touching three
> open PRs and is a separate decision for the owner.

## 3. The bounded change (one PR, additive, non-destructive)

`feat/s3-document-file-import-01` (PR #12), head `206344da` → **`c7a3e09`**, one new commit:

| Path | Change |
|---|---|
| `docs/evidence/s3-document-file-import-01.md` | **new** — the slice's 131-line record, preserved, with the measured conflict table added as §7 |
| `docs/SONATA_IMPLEMENTATION_LEDGER.md` | restored to its base bytes (`7c4e6a6`) |

| claim | evidence |
|---|---|
| no source, test, or harness input altered | `git diff --name-only pr/12 -- app narration-core ci .github \| wc -l` → **0** |
| the commit touches two documents | `git diff --cached --stat pr/12` → 2 files, +145/−131 |
| shared ledger byte-identical to base | `git diff 7c4e6a64 -- docs/SONATA_IMPLEMENTATION_LEDGER.md` → empty |
| the PR now composes with every sibling | `merge-tree` vs `pr/9`, `pr/10`, `pr/11`, `pr/13` → **4/4 OK** |

Before/after, same oracle, same sibling heads:

```
before  #12 @ 206344da   + #9 CONFLICT  + #10 CONFLICT  + #11 CONFLICT  + #13 CONFLICT
after   #12 @ c7a3e09    + #9 OK        + #10 OK        + #11 OK        + #13 OK
```

A docs-only change cannot change a test outcome; that is a reason, not a measurement. The code's
harness result is unchanged from the recorded `total_tests=460`, both jobs exit 0. Sonata CI
(`Sonata CI`, `Build Sonata APK`) re-ran on the pushed head; the PR body records the observed
conclusion rather than predicting it.

## 4. What this does not fix (recorded, not repaired)

- **Six of the ten conflicts remain** among `#9`, `#10`, `#11`, `#13` on the same two files.
  Repairing them means touching four open branches in one pulse; that is a separate bounded
  decision and is now this repository's named next legal task.
- **`#9 + #10` conflict in source** (`MainActivity.kt`) — a semantic resolution of two primary
  edits to one 803-line activity. That is the owner's, not an agent's.
- **No merge, no ready-marking, no release, no deployment, no device claim.** All five PRs stay
  drafts. GOV-04 merge execution is not exercised by this pulse.

## 5. Next-action block

- **State:** sonata `feature/sonata-tts-app` @ `7c4e6a64`; five open drafts; `#12` head
  `c7a3e09` composes with all four siblings; the other six pairs still conflict.
- **Evidence:** this file §2–§3; PR #12 body; the `git merge-tree` runs above.
- **Blocker:** none for the bounded unit below; the `#9 × #10` source conflict is owner-only.
- **Authorized action:** de-collide `#9`, `#10`, `#11`, `#13` by moving each slice's ledger
  append into `docs/evidence/<branch>.md`, one commit per branch, no force-push, proving each
  PR against its siblings with `merge-tree` afterwards.
- **Forbidden:** merge, mark ready, force-push, resolve `MainActivity.kt`, deploy, release,
  claim device validation, or open a sixth PR for a slice an open draft owns.
- **Completion condition:** all ten pairs `merge-tree` clean, or every remaining conflict is
  attributed to a named semantic decision recorded as the owner's.
