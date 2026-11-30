# Portfolio Weaver — Durable Ledger

**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01`
**Role of this file:** reconstruction aid, not an authority source. If an entry
here conflicts with live GitHub state, live state wins; reconcile and keep the
historical record (append-only). Every field below is a *measured* observation
with its timestamp, or it is marked `UNKNOWN`.

This ledger is the durable substrate that lets an hourly pulse resume across
fresh sandboxes. It records what was observed, what was done, and what the next
legal action is — never a claim of completion.

---

## Pulse log

### Pulse 01 — 2026-11-30T09:06Z (first pulse of this directive)

**Selection:** Sonata. Reason: oldest verified `last_progress_at` among the
three repositories with a legal, unblocked task (Sonata `pushed_at`
2026-11-30T05:13:34Z < FSN 2026-11-30T07:11:56Z < Arkadia 2026-11-30T08:21:13Z).

**Work performed:** one bounded implementation in Sonata — repair two
`TextNormalizer` punctuation rules that corrupted `and/or` and `snake_case`
into wrong speech. Draft PR #15, 451 tests (base 441), two negative controls.

### Pulse 02 — 2026-11-30T10:07Z

**Selection:** Family Safety Network. Reason: oldest verified `last_progress_at`
at selection time among the repositories with a legal, unblocked task — FSN
`pushed_at` `2026-11-30T07:11:56Z` < Sonata `09:14:00Z` < Arkadia `09:15:40Z`.
Sonata's clock moved at 09:14 by pulse 01's own push, so Sonata is no longer
the oldest.

**Work performed:** one bounded reconciliation in FSN. The repository had no
unowned defect — `main` `18c7297` is green (61 passed against a real PostGIS)
and every open issue is owned by an open draft. The one unowned F0 item was the
composed queue's backend suite, which `documentation/F0-INTEGRATION-COMPOSITION.md`
(PR #31) recorded as never executed for want of a PostGIS runtime. It is now
executed: **169 passed, 0 failed**, 0 `main` nodes lost. Recorded on PR #31,
head `35ec9383`.

**Correction to pulse 01:** FSN's open-PR inventory was recorded as **17** while
the same row listed sixteen numbers. The live count at 10:15Z is **16** (#10,
#12, #14, #15, #16, #17, #18, #19, #21, #23, #25, #27, #29, #31, #33, #35).
A count that disagrees with its own enumeration is a defect in the ledger, not
in the repository; corrected here and the earlier figure left visible.

The same row's `Open issues` of **27** was also a mixed count: `GET
/issues?state=open` returns pull requests too, and 16 PRs + 11 issues = 27. The
issue-only count is **11** (`#9, #11, #13, #20, #22, #24, #26, #28, #30, #32,
#34`), every one owned by an open draft. Counts must name what they count.

---

## R1 — Arkadia

| Field | Value |
|---|---|
| Repository | `Arkadia-Oversoul-Prism/Arkadia` |
| Canonical branch | `main` |
| Latest verified base SHA | `8f746f9eab6df51733f6d43c8bab26af63eb6471` (observed 2026-11-30T09:06Z) |
| Active trajectory | Residual recovery / governed engineering / PR reconciliation |
| Current phase | Open-PR reduction and residual revalidation (see below) |
| Last verified progress | 2026-11-30T09:15:40Z (`pushed_at`, observed 10:15Z) |
| Last execution | 2026-11-30T10:07Z (read-only reconstruction this pulse) |
| Active task ID | none this pulse (Sonata selected) |
| Active branch | `docs/portfolio-weaver-ledger-01` (this ledger only) |
| Active PR | #753 (draft) https://github.com/Arkadia-Oversoul-Prism/Arkadia/pull/753 |
| Latest tested SHA | `537fc3ad` (ledger branch; docs-only, CP10 judge PASS) |
| CI state | not evaluated this pulse (docs-only change) |
| Open PR inventory | **67** open PRs (observed 2026-11-30T10:15Z; 66 at pulse 01 + this ledger's own #753) |
| Open issues | 76 |
| Blockers | large open-PR inventory; reconciliation requires per-PR evidence |
| Required human decisions | none to proceed with read-only reconciliation |
| Next legal action | per-PR reconciliation pass: unique-work vs superseded, head-vs-main, duplicates |

**Residual workstreams to revalidate (do not assume still missing):**
- R482 history-depth test coverage — revalidate against current `main`.
- R572 shallow-clone detection — inspect preserved implementation + callers.
- R499 `merged_acceptance_pending` — **authority-adjacent**; if the change
  requires interpreting acceptance/merge authority, stop for a human decision.

**Governance in force:** ADR-016 single canonical deployment (Render origin);
GOV-04 bounded merge delegation (designated operator, fail-closed); CP10
mutation boundary admits `docs/control-plane/portfolio/…` (verified
`--judge` exit 0 at `8f746f9e`).

---

## R2 — Sonata

| Field | Value |
|---|---|
| Repository | `Arkadia-Oversoul-Prism/sonata` |
| Canonical branch | `feature/sonata-tts-app` (repository default; discovered, not assumed) |
| Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (observed 2026-11-30T09:06Z) |
| Active trajectory | Bounded recursive evolution (Issue #1) — S1…S7 |
| Current phase | S1 (playback truth) and S3/S4 in open drafts |
| Last verified progress | 2026-11-30T09:14:00Z (`pushed_at`, observed 10:15Z — advanced by pulse 01's own push to #15) |
| Last execution | 2026-11-30T09:06Z (toolchain provisioned; baseline + branch tested) |
| Active task ID | `sonata/normalizer-punctuation-truth-01` |
| Active branch | `fix/normalizer-punctuation-truth-01` |
| Active PR | #15 (draft) https://github.com/Arkadia-Oversoul-Prism/sonata/pull/15 |
| Latest tested SHA | `3e84c00` (branch head) |
| CI state | GitHub checks `in_progress` at observation; local harness PASS |
| Open PR inventory | **7** open drafts (#9,#10,#11,#12,#13,#14,#15) |
| Open issues | 1 (#1 — mission) |
| Blockers | S2 neural voice blocked on model licensing (human decision); S5 STT blocked on an unverified contract; device validation needs hardware |
| Required human decisions | model/licence choice for S2; merge of the 6 green drafts (human-only) |
| Next legal action | continue S1 correctness work; do not duplicate the six open PRs |

**Verified local test evidence (this pulse):**
- Baseline `7c4e6a6`: `ci/run-ci.sh --check` → `total_tests=441`, both jobs exit 0.
- Branch `3e84c00`: → `total_tests=451`, both jobs exit 0 (+10 new tests).
- Negative controls: each fix reverted alone reddens exactly its own two tests.

**Toolchain note (costly to rediscover):** the JVM harness needs JDK + Kotlin
1.9.22 + nine pinned jars. `ci/run-ci.sh` resolves `KOTLINC`, `LIB`, `STD` from
the environment. Provisioning used: `openjdk-21-jdk-headless`; kotlin-compiler
1.9.22 from the JetBrains release zip (extract with Python — `unzip` is absent);
jars from `repo1.maven.org` with `annotation-jvm-1.7.1.jar` saved as
`annotation-1.7.1.jar` (the harness's expected name).

**Task record — `sonata/normalizer-punctuation-truth-01`:**

| Field | Value |
|---|---|
| Originating directive | PORTFOLIO-WEAVER-2026-11-26-01 §6 S1 (text normalization) |
| Exact missing behavior | `and/or`→`and or or`; `snake_case_var`→`snakecasevar` |
| Acceptance criteria | `and/or` reads once; intraword `_` separates words; `_emphasis_`, `*emphasis*`, `his/her`, `24/7` unchanged |
| Base SHA | `7c4e6a64…` |
| Head SHA | `3e84c00` |
| Changed files | `TextNormalizer.kt`; new `TextNormalizerPunctuationTest.kt`; `docs/evidence/normalizer-punctuation-truth-01.md` |
| Tests executed | `ci/run-ci.sh --check` → 451 pass; new class 10/10 |
| Tests not executed | Android Gradle build (no SDK); device run (no hardware) |
| Evidence refs | `docs/evidence/normalizer-punctuation-truth-01.md` |
| PR state | #15, draft, mergeable, base `feature/sonata-tts-app` |
| Review state | none requested (draft) |
| Merge eligibility | NOT CLAIMED — human-only for Sonata |
| Remaining work | human review/merge; CI to complete |
| Next action | poll #15 CI; if green, leave for human merge |

**Recorded observations, not repaired (separate scope):** `TCP/IP` on a
standalone line sentence-cases to `Tcp or ip`; `$1,250` becomes `dollars 1250`
(unit before number). Both are candidate follow-ups with their own evidence.

---

## R3 — Family Safety Network

| Field | Value |
|---|---|
| Repository | `Arkadia-Oversoul-Prism/family-safety-network` (private) |
| Canonical branch | `main` (repository default; discovered) |
| Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (observed 2026-11-30T10:07Z; unchanged since 2026-11-26) |
| Active trajectory | F0 integration/CI → F1 security → F2 privacy → F3 device → F4 deployment → F5/F6 |
| Current phase | F0 closed out by measurement this pulse; F1/F2/F4/F5/F6 work sits in 16 open drafts |
| Last verified progress | `2026-11-30T07:11:56Z` at selection (this pulse's own push advanced it to `10:12:34Z`) |
| Last execution | 2026-11-30T10:07Z (composition built and executed against a real PostGIS) |
| Active task ID | `fsn/f0-composed-tree-execution-01` |
| Active branch | `fsn/f0-migration-graph-guard-01` (PR #31 — the record that owns the claim) |
| Active PR | #31 (draft) https://github.com/Arkadia-Oversoul-Prism/family-safety-network/pull/31 |
| Latest tested SHA | `e9bbe38e49310f23540de7df30a16d5ac61a4815` (composed 16-draft tree, **artefact** — not a branch) |
| CI state | PR #31 head `35ec9383`: FSN CI running at 10:12Z on both `push` and `pull_request`; result not yet read |
| Open PR inventory | **16** open drafts (corrected from pulse 01's 17) |
| Open issues | 11 open issues, every one owned by an open draft |
| Blockers | 16 drafts awaiting owner draft→ready and human merge; Defect A (two migration heads) and Defect B (#15 vs #21 contract text) need an owner decision |
| Required human decisions | merge order and the #12/#27 chain direction; the #15/#21 authorization-semantics contradiction; merge of the 16 green drafts |
| Next legal action | read #31's CI result; then F1's unowned item — a shared rate-limit store (README "Not implemented"), which is a design change and should be scoped before implementation |

**Stack note:** `backend/` is Python (FastAPI + alembic + pytest, `backend/tests/`
has 3 modules); `android/` is the Android client. Python tests are verifiable in
this sandbox, unlike Sonata's Kotlin harness before provisioning.

**Task record — `fsn/f0-composed-tree-execution-01`:**

| Field | Value |
|---|---|
| Originating directive | PORTFOLIO-WEAVER-2026-11-26-01 §7 F0 (integration and CI recovery) |
| Exact missing behavior | The composed queue's backend suite had never been executed; the composition record could only claim textual mergeability |
| Acceptance criteria | Compose all open heads on `main`, migrate a clean database, run the whole suite, attribute every node by id, and record the result on the PR that owns the claim |
| Base SHA | `18c729735fd428622ea70b76571aa38e518a9774` |
| Head SHA | composed tree `e9bbe38e49310f23540de7df30a16d5ac61a4815` (artefact); recorded on PR #31 head `35ec938361afea6c867f65023b6df4cb3d7c9220` |
| Changed files | `documentation/F0-INTEGRATION-COMPOSITION.md` (PR #31); no code changed |
| Tests executed | `alembic heads` / `alembic upgrade head` / `alembic check` / `pytest tests/` on `main` (61 passed) and on the composed tree (169 passed) |
| Tests not executed | Android JVM tests and `assembleDebug` on the composed tree (no Android SDK here); physical-device acceptance |
| Evidence refs | PR #31 `documentation/F0-INTEGRATION-COMPOSITION.md`, section "Re-measured 2026-11-30 — the composed sixteen-draft tree executed against a real PostGIS" |
| PR state | #31, draft, mergeable, base `main` |
| Review state | none requested (draft) |
| Merge eligibility | NOT CLAIMED — human-only for FSN |
| Remaining work | Defects A and B are unresolved by design; the Android job is unexercised on the composed tree |
| Next action | human review of #31; owner decides the #12/#27 chain and the #15/#21 contradiction |

**Runtime note (costly to rediscover):** FSN's suite needs PostgreSQL with
PostGIS, and neither exists in a fresh sandbox. `sudo dockerd` starts the daemon
(the unprivileged path fails), `postgis/postgis:15-3.3` reproduces CI exactly,
and the venv is `pip install -r backend/requirements.txt` with
`$HOME/.local/bin` on `PATH` for `alembic`. A clean database per measurement
avoids state carried between runs.

---

## Reconstruction discipline

- Every SHA above was read from the live GitHub API at 2026-11-30T09:06Z (pulse
  01) or 2026-11-30T10:07Z–10:15Z (pulse 02), not from memory or a prior session.
- A repository's `pushed_at` is advanced by the pulse's own push. Pulse 02 moved
  FSN from `07:11:56Z` to `10:12:34Z`, so record the clock *at selection* and the
  clock *after* the push separately, or the fairness rule reads its own output.
- An abbreviated SHA must never be passed to `?head_sha=` — it silently returns
  zero runs. Use the full 40-char SHA.
- `gh pr checks` shows only the latest run; a read-only check can be both green
  and red at one SHA.
- All Sonata and FSN PRs are drafts; drafts require owner action to become
  ready, and merge is human-only for both repositories under the active
  contract. An agent finishing a turn is not permission to mark ready or merge.
