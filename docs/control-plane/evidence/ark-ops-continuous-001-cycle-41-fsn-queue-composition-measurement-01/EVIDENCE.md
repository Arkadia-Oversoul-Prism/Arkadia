# ARK-OPS-CONTINUOUS-001 — cycle 41: FSN is the fair selection, and its fourteen drafts do not compose

**Executed:** 2026-11-28T15:56Z–16:25Z
**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Portfolio directive:** `PORTFOLIO-WEAVER-2026-11-26-01` (three repositories, one bounded task per pulse)
**Authority:** read-only reconstruction, read-only composition measurement, and a ledger update.
No merge, no deployment, no acceptance. No FSN source was mutated.

## 1. Fresh-sandbox reconstruction

Identity `gh api user` → `Arkadia-Oversoul-Prism`. All three canonical repositories
discoverable and verified; none omitted.

| repository | default branch | head SHA | open PRs | open issues | last_progress_at |
|---|---|---|---|---|---|
| `Arkadia-Oversoul-Prism/sonata` | `feature/sonata-tts-app` | `7c4e6a64` | 5 (all drafts) | 1 | 2026-11-28T15:18:50Z |
| `Arkadia-Oversoul-Prism/family-safety-network` | `main` | `18c72973` | 14 (all drafts) | 9 | **2026-11-28T13:11:41Z** |
| `Arkadia-Oversoul-Prism/Arkadia` | `main` | `8f746f9e` | 64 (all drafts) | 10 | 2026-11-28T15:21:09Z |

`sonata` has no `main` branch: `GET /repos/.../sonata/commits/main` →
`422 {"message": "No commit found for SHA: main"}`. The ledger reads `default_branch`, so
the row survives; a tool that hardcoded `main` would have dropped a repository from the
fairness comparison.

### Observation limits recorded, not worked around

- **FSN check-runs are not observable to this credential.**
  `GET /repos/.../family-safety-network/commits/<sha>/check-runs` →
  `403 Resource not accessible by integration` (the repository is private and the token
  lacks `checks:read`). FSN per-commit CI state is therefore **UNKNOWN** here, not green.
  What *is* observable is the Actions run list: `main` `18c72973` → `FSN CI`,
  `completed/success`, created `2026-11-26T08:22:37Z`.

## 2. The selection

Re-derived live, not inherited: `python scripts/portfolio_state_refresh.py` at 16:08Z →

```
sonata   VERIFIED head=7c4e6a64  pulls=5   issues=1   progress=2026-11-28T15:18:50Z
FSN      VERIFIED head=18c72973  pulls=14  issues=9   progress=2026-11-28T13:11:41Z
Arkadia  VERIFIED head=8f746f9e  pulls=64  issues=10  progress=2026-11-28T15:21:09Z
next: family-safety-network -- oldest verified last_progress_at among unblocked repositories
```

Cycle 40 worked Sonata at 15:18Z; the fair selection this pulse is **FSN**.

## 3. Task selection: every open FSN issue is owned or human-gated

The 14 open PRs and 9 open issues were read one by one. Each open issue maps to an open
draft that already owns it (`#28`→`#29`, `#26`→`#27`, `#24`→`#25`, `#22`→`#23`, `#20`→`#21`,
`#13`→`#14`, `#11`→`#12`, `#9`→`#10`), except **`#30`**, which is `HUMAN_DECISION_REQUIRED`
because every repair changes the schema or the erasure semantics.

So no unowned implementation slice exists. §4.2's fallback applies: *"If no coherent
implementation is possible, perform a bounded evidence-reconciliation task and record the
blocker."* §4.1's objective — progressive completion of the queue, not PR inflation —
makes the composition of that queue the highest-value decidable question: 14 drafts whose
landing order nobody has measured.

The cursor carried a composition measurement for **two** branches. It now carries one for
**fourteen**.

## 4. What was measured

Read-only, in a scratch clone: `git fetch origin '+refs/heads/*:refs/remotes/origin/*'`,
then per branch `git merge-base origin/main origin/<branch>` and
`git diff --name-only <base> <head>`; then real merges (`git worktree add --detach`,
`git merge --no-edit origin/<other>`) — never `git apply --3way`, which answers "do the
hunks land", not "does the tree work".

### 4.1 Every draft is based on the current main

All 14 branches report merge-base `18c72973` = current `main`. There is no stale base to
rebase for its own sake.

| PR | branch | head |
|---|---|---|
| #31 | `fsn/f0-migration-graph-guard-01` | `e0817455` |
| #29 | `fsn/f2-member-erasure-grant-revocation-01` | `39e9cac9` |
| #27 | `fsn/f2-erasure-identity-revocation-01` | `0e9f66f0` |
| #25 | `fsn/f4-release-gate-checklist-01` | `37199cb9` |
| #23 | `fsn/f4-transport-tls-boundary-01` | `93af128d` |
| #21 | `fsn/location-read-audit-completeness-01` | `796d4a6a` |
| #19 | `fsn/f3-manifest-boundary-guard-01` | `4c6a71ff` |
| #18 | `fsn/f0-integration-closure-01` | `299d1f85` |
| #17 | `fsn/f4-scheduled-purge-runner` | `b11052c0` |
| #16 | `fsn/route-rate-limit-coverage-01` | `977d6f4b` |
| #15 | `fsn/resource-existence-oracle-01` | `03001d9f` |
| #14 | `fsn/ratelimit-memory-bound-01` | `80b6a669` |
| #12 | `fsn/f5-audit-append-only` | `cac9e661` |
| #10 | `fsn/f6-signing-key-rotation` | `4d4ade52` |

### 4.2 Nine file-overlapping pairs; eight merge clean, one does not

| pair (A ← B) | result | unmerged files |
|---|---|---|
| #29 ← #27 | clean | — |
| #27 ← #21 | clean | — |
| #27 ← #16 | clean | — |
| #27 ← #15 | clean | — |
| #27 ← #12 | clean | — |
| #21 ← #16 | clean | — |
| **#21 ← #15** | **CONFLICT** | `documentation/api/API-CONTRACT-v1.md` |
| #16 ← #15 | clean | — |
| #12 ← #10 | clean | — |

The conflict is **order-independent**: `#15 ← #21` conflicts on the same file. Both edit
the section 3.13 sentence for `GET /v1/devices/{device_id}/last-location`:

- #15 appends *"A caller who is not a member of the device's family receives
  `404 device_not_found`, the same response an unknown device id produces."*
- #21 replaces the sentence with *"…It is the same sensitive read, so it writes the same
  `location.read` row to `audit_events` (`target_type: "device"`), on the allowed and the
  denied outcome alike."*

The two additions are complementary, not contradictory — keeping both sentences is the
resolution — but **no merge order produces that text**, so one branch must be rebased onto
the other by its owner before either merges.

### 4.3 The composed tree has two Alembic heads

Composing all fourteen onto `main` in PR-number order merges **13 cleanly** and stops #15
on the file above. The composed versions directory then reads:

```
0001_initial_schema.py          revision 0001_initial          down None
0002_retention_indexes.py       revision 0002_retention_idx    down 0001_initial
0003_audit_immutability.py      revision 0003_audit_immu       down 0002_retention_idx   (#12)
0003_user_erasure_identity.py   revision 0003_erasure_identity down 0002_retention_idx   (#27)
HEADS = ['0003_audit_immu', '0003_erasure_identity']  count = 2
```

Two revisions descend from `0002_retention_idx`, so `alembic upgrade head` — the step FSN's
CI runs to apply migrations to a clean database — refuses with *"Multiple head revisions are
present for given argument 'head'"*. #12 and #27 therefore cannot both land as written.

This confirms across the whole queue the finding the cursor had recorded for two branches
only. It is also the shape #31's guard asserts; #31 does not by itself linearise anything.

### 4.4 A text-clean merge that is semantically inconsistent

This is the finding no individual PR and no `git merge` result can observe.

`device_last_location` on `main` reads:

```python
viewer = require_membership(db, device.family_id, user.id)     # 404 family_not_found
...
authorize_view(db, viewer, subject)
```

- **#21** wraps `authorize_view` so a denial writes `location.read` (`target_type: "device"`,
  `outcome: "denied"`) and states in API-CONTRACT §3.13 that the device read audits
  "on the allowed and the denied outcome alike".
- **#15** replaces that first line with
  `require_membership_hidden(db, device.family_id, user.id, detail="device_not_found")`.

On the composed tree the non-member denial is raised **before** `authorize_view`, so it
writes **no** audit row — and #21's §3.13 sentence, which the composed file contains, is
false for that denial class. `git` merges these two cleanly on `routes.py`; the code and its
own contract disagree only once both are present.

The non-member path is not *newly* unaudited (it is unaudited on `main` too), so this is not
a regression. It is a documentation claim that composition makes wrong, and it is the reason
the #21/#15 reconciliation cannot be treated as a mechanical rebase alone.

## 5. What was not measured

- **No DB-backed suite run.** The composed tree cannot apply migrations (two heads), so a
  PostgreSQL/PostGIS run would measure the head collision rather than the composed code.
  FSN `main` `18c72973` itself is `completed/success` in `FSN CI`.
- **No physical-device acceptance.** F3 stays `BLOCKED` on hardware; CI is not device
  evidence.
- **No FSN per-commit check-runs.** `403` on the private repository with this credential —
  recorded as `UNKNOWN`, not as a pass.

## 6. Evidence boundaries

- Composition is measured by real merges in a detached worktree. `git apply --3way --check`
  was not used and would not have answered the question.
- "Merges cleanly" is a statement about text. §4.4 is the counter-example for reading it as
  semantic compatibility.
- No FSN source, test, or document was modified. No PR was opened, closed, or marked ready.
  Merge execution remains human-only under GOV-04.

## 7. Next legal action

Two reconciliation units are now decidable and neither is a new slice:

1. **Rebase one of #21/#15 onto the other**, keeping both §3.13 sentences, and (because of
   §4.4) either move the denied-outcome audit ahead of the membership gate or narrow #21's
   claim to the denial it actually covers.
2. **Linearise the migration chain**: whichever of #12/#27 lands second moves its
   `down_revision` onto the first's revision, or a merge revision is added.

Both are actions on existing draft branches by their owners. Opening a parallel PR would
duplicate owned work.
