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

### Pulse 03 — 2026-11-30T11:06Z

**Selection:** Arkadia. Reason: oldest verified `last_progress_at` among the
repositories with a legal, unblocked task, measured from open-PR `updated_at`
with the portfolio's own documentation pushes excluded — Arkadia
`2026-11-30T08:21:14Z` (#744) < Sonata `09:14:10Z` (#15, pulse 01's own work) <
FSN `10:14:43Z` (#31, pulse 02's own record). Arkadia also holds the oldest
default-branch head of the three (`main` `8f746f9e`, committed 2026-11-27).

The raw `pushed_at` values at 11:06Z (Sonata `09:14:00Z`, Arkadia `10:14:11Z`,
FSN `10:14:42Z`) would have selected Sonata — the exact self-reading trap pulse
02 recorded. Arkadia's and FSN's clocks were moved only by pulse 01/02 ledger
commits (`docs/control-plane/portfolio/…`), which are not engineering progress
in those repositories. Selection used PR `updated_at` after excluding those
pushes.

**Work performed — residual revalidation by execution, not by presence.**

The directive requires R482 / R572 / R499 to be revalidated rather than assumed
missing. All three are landed on `main` `8f746f9e` and their guards pass:

| Residual | Guard | Measured |
|---|---|---|
| R482 history-depth coverage | `tests/test_history_depth_ci_wiring.py` | **17 passed** |
| R572 shallow-clone detection | `scripts/lane_state.py::clone_is_shallow` + `scripts/baseline_preflight.py::clone_is_shallow`; `tests/test_baseline_preflight.py`, `tests/test_lane_instruction_doc_currency.py` | **16 passed**, **66 passed** |
| R499 `merged_acceptance_pending` | `tests/test_router_schema_vocabulary_closure.py`, `tests/test_engineering_router_status_truthfulness.py`, `tests/test_trajectory_schema_conformance.py` | **17 / 14 / 6 passed** |

Total **136 passed, 0 failed** across the seven guard modules. No residual is
missing; **no reimplementation is warranted**, and none was performed. R499's
vocabulary exists in code and tests, but its *acceptance-authority* semantics
remain a recorded authority question (pulse 02 note stands) — presence of the
term is not a governance decision.

**Work performed — open-PR reconciliation, measured.**

67 open PRs at 11:07Z (`GET /pulls?state=open` → 67, all drafts). All 67 heads
were fetched (`refs/pull/N/head`) and classified by content, not by narrative:

- **head already an ancestor of `main`: 0.**
- **PR content fully present in `main`: 0.** No open PR is redundant by content;
  none can be closed as "already landed" on this evidence.
- 16 paths are touched by more than one open PR; those 16 paths yield **18
  contended pairs**, each composed in a detached worktree from `main`:

| Result | Pairs |
|---|---|
| clean compose (14) | #682+#684, #692+#704, #693+#716, #701+#711, #701+#717, #701+#729, #707+#728, #710+#713, #711+#717, #711+#729, #717+#721, #717+#729, #718+#734, #740+#752 |
| **conflict (4)** | #681+#687 (`tests/test_gate2_production_observation.py`), #684+#747 (`docs/control-plane/parallel-ui/lane-state.json`), #689+#728 (`.github/workflows/canonical-render-browser-smoke.yml`), #702+#752 (`tests/test_ci_gate_trigger_coverage.py`) |

The four conflicting pairs need an ordering decision before both sides can land;
each is a single-file contention, so a rebase of the later-merged side resolves
it. Textual cleanliness of the other 14 is **not** semantic compatibility — the
composed tree was not executed for those pairs.

**Work performed — `api/main.py` budget under composition.**

`api/main.py` is touched by four open PRs (#701, #711, #717, #729) and holds the
2600-line budget asserted by
`tests/architecture/test_layer_boundaries.py::test_api_main_line_count_within_budget`.

| Tree | Lines |
|---|---|
| `main` `8f746f9e` | **2597** (3 lines of headroom) |
| #701 / #711 / #717 / #729 alone | 2593 / 2597 / 2592 / 2598 |
| all four composed, in that order | **2589** |

The four compose with **zero conflicted files**, and the composed file is
**2589 ≤ 2600**. `python -m py_compile api/main.py` on the composed tree → OK,
and the budget test passes there (2 passed). The cohort is therefore
budget-safe in this order; #752's own subject (that no workflow selects
`api/main.py` for the budget test) is unchanged by this measurement and stays
with #752.

**Not done, deliberately:** no PR was closed, no branch deleted, no draft
converted to ready, no merge executed. All 67 Arkadia PRs are drafts awaiting
owner action and human merge under GOV-04 / ADR-016; a green measurement is not
merge authority.

**CI on the ledger head `a8401f15`** (read at 2026-11-30T11:12Z, 6 check-runs):
`Full-history secret scan` success, `provider-forensics` success,
`beta-beta-02-hausa` success, `native-arkadia-golden-workflow` skipped, and two
failures — `beta-beta-01-english` and `bundle-beta-evidence`. The beta job's own
log records `"reason": "external runtime did not return usable inference"`, and
the bundle job fails only because it requires both language evidence files to be
`PASS`. **Not attributable to this change**, measured rather than assumed: on
PR #752's head `832bab4dac0e0d44f4b4c9b44c7be627d33d452d` the *opposite* pair
failed (`beta-beta-02-hausa` failure, `beta-beta-01-english` success), on an
equally docs-only tree. The external beta pair flakes per language across
unrelated revisions, so it is never evidence about the repository tree.

**Confirmed on the next head.** The following commit on this same branch,
`776fcebb`, carries the identical docs-only change and returned **6/6
check-runs success** — `beta-beta-01-english`, `beta-beta-02-hausa`,
`bundle-beta-evidence`, `provider-forensics`, `Full-history secret scan`, and
`native-arkadia-golden-workflow` (which had been skipped). The same content
passed on one head and failed on the previous one, which is the definition of an
environmental flake. The R1 `CI state` row below names `a8401f15` and is left
standing as that head's measured result; this paragraph supersedes it for
`776fcebb`.

### Pulse 04 — 2026-11-30T12:07Z

**Selection:** Sonata. Reason: oldest verified `last_progress_at` among the
repositories with a legal, unblocked task, measured from open-PR `updated_at`
with portfolio-documentation pushes excluded — Sonata `09:14:10Z` (#15) < FSN
`10:14:43Z` (#31) < Arkadia `11:14:51Z` (#753, this ledger's own commit). The
raw `pushed_at` values at 12:07Z (Sonata `09:14:00Z` < FSN `10:14:42Z` < Arkadia
`11:14:40Z`) give the same order, so no divergence needed reconciling this pulse.

**Work performed — one bounded S1 implementation in Sonata.** Pulse 01's PR #15
recorded two observations it deliberately left unrepaired. One of them is now
repaired: **a currency unit was spoken before its amount**.

| Input | Before | After |
|---|---|---|
| `It costs $1,250.50 today.` | `dollars 1250.50` | `1250.50 dollars` |
| `A fee of $5 applies.` | `dollars 5` | `5 dollars` |
| `€1,250` / `£5` / `¥5` | `euros 1250` / `pounds 5` / `yen 5` | `1250 euros` / `5 pounds` / `5 yen` |

All four symbols had the same defect, so the repair is one data-driven rule
(`CURRENCIES`) rather than four replacements: the amount moves in front of the
unit, a symbol with no amount keeps its unit so it is still spoken, and the unit
takes no trailing space before punctuation (`5$.` no longer becomes
`5 dollars .`). Draft PR **#16**, head `128906a`.

Measured: `ci/run-ci.sh --check` **441 → 445 tests**, both jobs exit 0. Two
negative controls each redden only their own nodes (reordering removed → 4
failures; spacing lookahead removed → 1), then the file was restored
byte-identically. One existing assertion was **strengthened** from
`contains("dollars")` to the exact sentence — the weak form is what let the word
order through, and a stronger assertion is never a weakened one.

**Composition with #15, executed rather than assumed.** #15 edits the adjacent
rules in the same file. `git merge` of #15 onto #16's head produced **zero
conflicted files**, and the composed tree was run:
`SUMMARY total_tests=455 job1_exit=0 job2_exit=0` (441 + 4 + 10). Textual
cleanliness would have proven only that the hunks land.

**CI on #16 head `128906a`** (read at 12:17Z): `JVM verification (app core +
narration core)` **pass** (48s); `Build Release APK` and `Instrumented tests
(API 34 emulator)` still pending. The JVM job is the one that compiles and runs
the changed source; the APK/emulator jobs had not reported at observation.

**Arkadia inventory note — two competing ledger PRs, recorded not resolved.**
#753 adds `docs/control-plane/portfolio/PORTFOLIO_LEDGER.md` (1 file, head
`201d5a9a`) and #744 adds `docs/control-plane/openhands/hourly-weaver/portfolio-cursor.json`
plus `.github/workflows/portfolio-state.yml` (34 files, head `0dfd22a3`). Both
introduce a durable portfolio ledger, at different paths, and neither is a subset
of the other. A human must choose the canonical location; opening a third ledger
PR would be the accumulation the directive forbids, so this pulse appended to the
existing #753 instead.

**Not done, deliberately:** no merge, no draft converted to ready, no branch
deleted, no deployment, no acceptance, no device claim.

### Pulse 05 — 2026-11-30T13:06Z

**Selection: Sonata — and the reason is a rotation, not an oldest clock.**
Measured from open-PR `updated_at` with portfolio-documentation pushes excluded,
the clocks were Arkadia `08:21:14Z` (#744) < FSN `10:14:43Z` (#31) < Sonata
`12:17:06Z` (#16, pulse 04's own work). Arkadia is the oldest, so the rule's first
candidate is Arkadia; it is **BLOCKED** for this pulse and the rule rotates past
it:

- **Arkadia** — its remaining reconciliation is a human decision (merge order for
  the 4 conflicting pairs; draft→ready for 67 drafts), both already recorded in
  pulse 03. No unowned defect was found among the 67 drafts: all 67 were read for
  failing checks, and the **only** non-environmental red is #716's
  `Build MIE / Sonata debug APK`, which **#719** owns
  (`.github/workflows/mie-android-build.yml`, `sonata-android/app/build.gradle.kts`,
  `tests/test_android_unit_test_classpath.py`). A new Arkadia implementation would
  be PR #68 — the accumulation the directive forbids.
- **FSN** — `main` `18c7297` is green and pulse 02 measured no unowned defect;
  every open head is green (`FSN CI` completed/success), and each "Not
  implemented" item is owned by an open draft or gated on a design, device or
  human decision. #31's CI (the ledger's stated next action) was read this pulse:
  `FSN CI` **completed/success** on both `pull_request` and `push` at
  `35ec9383`.
- **Sonata** — holds a legal, unblocked *continuation*: #16 recorded two currency
  shapes it deliberately left unrepaired, and repairing them is the remaining
  work #16 named for itself.

**Work performed — one bounded continuation of Sonata #16 (no new PR).**

| Input | Before | After |
|---|---|---|
| `It costs $5-$10 today.` | `It costs 5 dollars-10 dollars today.` | `It costs 5 to 10 dollars today.` |
| `It costs $1,250.50-$2,500.` | `It costs 1250.50 dollars-2500 dollars.` | `It costs 1250.50 to 2500 dollars.` |
| `It costs US$5.` | `It costs US5 dollars.` | `It costs 5 US dollars.` |
| `It costs US$1,250.` | `It costs US1250 dollars.` | `It costs 1250 US dollars.` |

Two rules added inside the existing `CURRENCIES` loop — a range is spoken as
"to", and a currency prefix is part of the unit and spoken after the amount.
The single-amount rules are byte-identical to #16's first revision, so prior
behaviour is preserved. Head `a0a798e`.

Measured: `ci/run-ci.sh --check` **445 → 448 tests**, both jobs exit 0. Two
negative controls each redden **only** their own node (range rule removed →
`Failures: 1`, `a currency range…`; prefix rule removed → `Failures: 1`,
`a currency prefix…`), and the source was restored byte-identically.

**CI on #16 head `a0a798e`** — **all green**, read at 2026-11-30T13:26Z:
`Sonata CI` (push) **success**; `Build Sonata APK` on **both** `push` and
`pull_request` → `Build Release APK` **success** and `Instrumented tests
(API 34 emulator)` **success**. The harness job (`Sonata CI`) is the one that
compiles and runs the changed source; the APK/emulator jobs additionally compiled
it against the Android toolchain. This is CI evidence about the tree, not a
device acceptance claim.

**Arkadia changed nothing this pulse** — no PR opened, none closed, no branch
deleted. #753 and #744 remain two competing ledger implementations at different
paths; the canonical-location choice is a human decision, and no third ledger PR
was opened.

**Not done, deliberately:** no merge, no draft converted to ready, no branch
deleted, no deployment, no acceptance, no device claim.

### Pulse 06 — ≈2026-11-30T14:11Z–14:17Z (no entry; reconstructed from live evidence)

This ledger has no pulse 06 record. The ledger's head was `08896163` (13:26Z)
and Sonata PR **#17** was created at **14:11:24Z** with a body naming
`PORTFOLIO-WEAVER-2026-11-26-01`, so a pulse ran between them and did not append
here. Recorded as a gap, not reconciled, and not back-filled with anything the
evidence does not show: #17's two commits (`5c6d279`, `6bf658b`) are the only
trace, and they establish the selection was Sonata.

### Pulse 07 — 2026-11-30T15:05Z–15:20Z

**Selection: Sonata — by rotation, not by oldest clock.**

Clocks measured from open-PR `updated_at` with portfolio-documentation pushes
excluded: **Arkadia `08:21:14Z` (#744) < FSN `10:14:43Z` (#31) < Sonata
`14:17:29Z` (#17)**. Arkadia is oldest, so it is the rule's first candidate; it is
**BLOCKED** and the rule rotated past it. Both BLOCKED verdicts were re-measured
this pulse rather than inherited:

- **Arkadia — BLOCKED on human decisions.** 67 open drafts, all drafts. Every
  head's `statusCheckRollup` was read in one GraphQL query: **23 are not
  SUCCESS**, and they decompose into exactly three check names —
  `beta-beta-01-english` / `beta-beta-02-hausa` (external N-ATLAS runtime),
  `bundle-beta-evidence` (derived: it requires both language files to be PASS),
  and `native-arkadia-golden-workflow` (the same external provider). The only
  non-environmental red is **#716**'s `Build MIE / Sonata debug APK`, and **#719**
  owns that gate (its own rollup is SUCCESS). No unowned defect. This
  corroborates pulse 05's finding by independent measurement.
- **FSN — BLOCKED; no unowned bounded implementation.** 16 open drafts. All **11**
  open issues are owned by an open draft (#34→#35, #32→#33, #30 and #28→#29,
  #26→#27, #24→#25, #22→#23, #20→#21, #13→#14, #11→#12, #9→#10). The README's
  seven "Not implemented" items are each owned or gated: production auth provider
  (human decision), shared/distributed rate limiting (store choice — design,
  human), deployed purge scheduler (owned by #17), FCM push, map rendering,
  geofencing/check-in (all F5, gated on security+consent review), physical-device
  verification (needs hardware).
- **FSN CI state is `UNKNOWN` this pulse — not green.** `GET
  /commits/<sha>/check-runs` returns **403 `Resource not accessible by
  integration`** for every FSN head; the credential in this sandbox cannot read
  check-runs on the private repository. Pulse 02's "FSN CI completed/success" is
  a prior observation that this pulse could not corroborate, so it is **not**
  restated as current. This is a credential boundary, not a repository defect.

**Work performed — one bounded continuation of Sonata #17 (no new PR).**

#17 named its own missing evidence: *"With a JDK present, run `./ci/run-ci.sh` on
the composed tree to convert this textual result into a test result."* That is
now executed, on #17's own branch, as one evidence file
(`docs/evidence/sonata-composed-tree-execution-8-drafts-01.md`).

| Tree | job 1 app core | job 2 narration core | Total | Exit |
|---|---|---:|---:|---|
| base `7c4e6a6` | 272 / 20 classes | 169 / 6 classes | **441** | 0 / 0 |
| composed `8ce4bcb` | **398 / 30** | **187 / 11** | **585** | **0 / 0** |

**+144 tests, +15 test classes, 0 failures.** Composed tree head
`8ce4bcb008ac641415952af2c385b3780b13651b`, tree
`0731517b4562a8d965ea4141222f772d88b4f7ad`, 60 files, +6826 / −78. Seven of the
eight heads merge clean; `#10` × `#9` conflicts on `MainActivity.kt` alone, and
the two hunks were resolved as #17 specified (union of the disjoint field blocks;
`refreshLibrary()` kept above #9's `keepsTicking` guard, dropping #10's
superseded `speechService?.isPlaying` predicate). `canvas/TextNormalizer.kt` —
the file #15 and #16 share, and the composition #17 flagged as the risky one —
**is** in the harness scope, and both its test classes ran.

**What the 585 does not cover, measured with a negative control.** `ci/scope.py`
on the composed tree reports 57 MAIN / 26 OUT / 30 TEST, and the conflicted file
is one of the 26 excluded (`OUT …/MainActivity.kt`). Deleting #9's four
read-outcome fields from the composed `MainActivity.kt` — the exact silent loss
the merge could have produced — still yielded `total_tests=585 job1_exit=0
job2_exit=0`. The suite cannot see the file, so the resolution is **documented,
not verified**; only the Android Gradle build compiles it. The remaining missing
evidence is now narrow and named.

**Correction to the toolchain note carried in R2.** Two of the nine classpath
jars — `androidx/room/room-common/2.6.1` and
`androidx/annotation/annotation-jvm/1.7.1` — return **HTTP 404 from
`repo1.maven.org`** and are served only by `dl.google.com/dl/android/maven2`. A
download loop that ignores the 404 leaves the harness reporting
`RESULT=TOOLCHAIN_BROKEN`, which is correct behaviour and is not a code failure.

**Not done, deliberately:** no merge, no draft converted to ready, no branch
deleted, no new PR opened, no deployment, no acceptance, no device claim. Sonata,
FSN and Arkadia merges remain human-only under the active contract.

### Pulse 08 — 2026-11-30T16:06Z–16:19Z

**Selection: Sonata — by rotation, not by oldest clock.**

Clocks measured from open-PR `updated_at` with portfolio-documentation pushes
excluded: **Arkadia `08:21:14Z` (#744) < FSN `10:14:43Z` (#31) < Sonata
`15:15:57Z` (#17)**. Arkadia is oldest, so it is the rule's first candidate; it
is **BLOCKED** and the rule rotated past it. Both BLOCKED verdicts were
re-measured this pulse rather than inherited:

- **Arkadia — BLOCKED on human decisions.** 67 open drafts, all drafts. One
  GraphQL `statusCheckRollup` query over all 67: **23 not SUCCESS**, decomposing
  into exactly four check names — `beta-beta-01-english` (4),
  `beta-beta-02-hausa` (11), `bundle-beta-evidence` (14, derived: it requires
  both language files to be PASS) and `native-arkadia-golden-workflow` (8) — all
  the same external N-ATLAS runtime — plus one non-environmental red,
  **#716**'s `Build MIE / Sonata debug APK` (1). **#719** owns that gate and its
  own rollup is `SUCCESS`, re-read this pulse. No unowned defect.
- **FSN — BLOCKED; no unowned bounded implementation.** 16 open drafts and
  **11** open issues (`#9, #11, #13, #20, #22, #24, #26, #28, #30, #32, #34`);
  every one is referenced by at least one open PR's body. **FSN CI state is
  `UNKNOWN`, not green:** `GET /commits/<sha>/check-runs` still returns
  **403 `Resource not accessible by integration`** for `main` `18c7297` — a
  credential boundary, not a repository defect. Pulse 02's green is a prior
  observation this credential cannot corroborate and is not restated.
- **Sonata — holds a legal continuation.** Pulse 07 recorded exactly one
  unrepaired S1 observation: `TCP/IP` reads `Tcp or ip` on a line of its own and
  `TCP or IP` inside a sentence. It was recorded by **#15** in its own evidence
  doc as a "candidate follow-up … neither is in this diff", so #15 owns it.

**Work performed — one bounded continuation of Sonata #15 (no new PR).**

Reproduced first, on #15's head `3e84c00`, and the defect is wider than
recorded — every slash-joined initialism was mangled, not only `TCP/IP`:

| Input | Before | After |
|---|---|---|
| `TCP/IP` | `Tcp or ip` | `TCP IP` |
| `The TCP/IP stack carries the packets.` | `The TCP or IP stack carries the packets.` | `The TCP IP stack carries the packets.` |
| `AC/DC` | `Ac or dc` | `AC DC` |
| `THE TCP/IP STORY` | `The tcp or ip story` | `The TCP IP story` |
| `Y/N` | `Y or n` | `Y or N` |

Two faults behind one shape. The slash rule was written for `his/her`, where
"or" is right, and spoke a *name* as a choice. The case rule scanned a word only
up to the `/`, so a shouted line lowercased each half, and `isShoutedHeading`
classified `TCP/IP` as a shouted heading while classifying `NASA API` as not
one — the same input shape getting opposite verdicts.

The repair is structural, not a vocabulary: `ACRONYMS` stays an explicit set,
because a heuristic that guesses an acronym turns `US` into `us` and changes
meaning. `initialismRun()` returns the parts of a slash-joined run of one-to-five
upper-case letters or digits (so `24/7` stays a ratio); a run whose parts are all
two letters or more names one thing and is spoken with a pause; a single-letter
pair (`A/B`, `Y/N`) stays a choice and keeps `or`. The predicate only ever
*preserves* case, it never rewrites it. Head `49dd264`.

Measured: `ci/run-ci.sh --check` **451 → 459 tests**, both jobs exit 0 (18 nodes
in the punctuation class, was 10 at #15's head).

**Three negative controls, each reddening only its own nodes, source restored
byte-identically (`sha256 1a6d7d85…`):**

| Control | Reverted | Result |
|---|---|---|
| 1 | the compound rule in `normaliseSymbols` | **4 failures** — the four compound nodes; `A/B`, `Y/N`, `THE END` controls still pass |
| 2 | the `isShoutedHeading` change | **1 failure** — `a slash-joined initialism is not a shouted heading` |
| 3 | the `sentenceCase` change | **1 failure** — `a shouted line keeps an initialism pair` |

Controls 2 and 3 are each individually load-bearing and mutually redundant for
the bare `TCP/IP` input: either one alone keeps that line correct. Both are
therefore asserted directly rather than inferred from `clean()` — a control that
only exists downstream of another control cannot tell you which one works.

**CI on #15 head `49dd264`** — read twice, because the first read was partial.
At 16:19Z `JVM verification (app core + narration core)` was already
`completed/success` and the two Android jobs were still `in_progress`; at 16:29Z
**all 5 check-runs were `completed/success`** — `JVM verification (app core +
narration core)`, and `Build Release APK` and `Instrumented tests (API 34
emulator)` on both `push` and `pull_request`. The APK job compiled the changed
tree against the Android toolchain and the emulator job ran the instrumented
suite, which the local harness cannot do (`android_sdk=ABSENT`). That is CI
evidence about the tree — **not** a physical-device acceptance claim, and
emulator tests are not device validation.

**CI on this ledger's own head `5118276f`** (read at 2026-11-30T16:29Z): **6/6
`completed/success`**, including `beta-beta-01-english` and `beta-beta-02-hausa`,
which are red on 15 other Arkadia heads at the same instant. A docs-only tree
passing both while 15 others fail both corroborates pulse 03/07's finding that
those two are an external-runtime flake and never evidence about a repository
tree.

**Not done, deliberately:** no merge, no draft converted to ready, no branch
deleted, no new PR opened, no deployment, no acceptance, no device claim.
Android Gradle build and device tests remain **NOT RUN** (`android_sdk=ABSENT`)
and are never reported as passing.

### Pulse 09 — 2026-11-30T17:06Z–17:35Z

**Selection: Arkadia — by rotation, and the rotation is now driven by a PR that
appeared after pulse 08 ended.**

Clocks measured from open-PR `updated_at` with portfolio-documentation pushes
excluded: **FSN `10:14:43Z` (#31) < Sonata `16:24:42Z` (#15) < Arkadia
`16:57:10Z` (#754)**. FSN is oldest, so it is the rule's first candidate. All
three verdicts were re-measured this pulse rather than inherited:

- **FSN — BLOCKED; no unowned bounded implementation.** Re-measured: **16** open
  PRs, **11** open issues (`#9, #11, #13, #20, #22, #24, #26, #28, #30, #32,
  #34`). **FSN CI state is `UNKNOWN`, not green:** `GET
  /commits/18c7297…/check-runs` still returns **403 `Resource not accessible by
  integration`** — a credential boundary on the private repository, not a
  repository defect. Pulse 02's green is a prior observation this credential
  cannot corroborate and is not restated.
- **Sonata — BLOCKED; no unowned defect.** All **9** open drafts are
  `MERGEABLE` and **`SUCCESS`** in one GraphQL rollup query (#9 `21bbcd24`,
  #10 `f6ca2060`, #11 `60fedc62`, #12 `c7a3e09d`, #13 `eba24a80`, #14 `1a6189cc`,
  #15 `49dd2649`, #16 `a0a798e4`, #17 `825470f7`). Pulse 08 repaired the last
  recorded S1 text observation (`TCP/IP` and the slash-initialism class). What
  remains is human merge, the S2 model/licence decision, the S5 contract, and
  the `MainActivity.kt` composed-tree verification that needs owner
  authorization for a branch no open PR owns. Nothing unowned and agent-legal.
- **Arkadia — ELIGIBLE, and newly so.** PR **#754** was opened at
  **16:54:43Z** — eight minutes before this pulse began and *after* pulse 08
  closed at 16:29Z. It introduces a tracked `mie-android/` tree that the CP10
  mutation boundary does not admit. That is a verified missing behavior, not a
  human decision, so Arkadia is no longer blocked on agent work.

**Arkadia inventory corrected: 67 → 68 open drafts.** The R1 row below said 67
at 11:07Z; the live count at 17:07Z is **68**, the new member being #754. The
earlier figure is left visible rather than overwritten.

**Work performed — one bounded gate repair (new PR, because no open PR owned it).**

The defect, measured on #754's own tree in a detached worktree
(`refs/pull/754/head` → `7119eeb3`):

| Tree | `tests/test_m02a_ci_gate_integrity.py` |
|---|---|
| `main` `8f746f9e` | **76 passed** |
| #754 `7119eeb3` | **3 failed, 73 passed** |
| repair branch | **80 passed** |

The three red nodes are exactly the completeness invariants —
`test_allowlist_admits_every_tracked_top_level_prefix`,
`test_allowlist_covers_every_tracked_surface`,
`test_delegated_verdict_admits_every_tracked_surface` — and the delegated
`--judge` CLI exits **1** on `mie-android/app/build.gradle.kts`. `git ls-files
mie-android` is **11** on that tree and **0** on `main`.

This is the fourth instance of one recorded class (`arkadia-console-android/`
#233–235, `arkadia-webview-poc/` #608, `deploy/` #352). The surface is
legitimate; the **allowlist** is the incomplete inventory, so the repair belongs
to the boundary and not to #754.

Draft PR **#755** (`gate-hygiene/cp10-mie-android-surface-01`, head `5e237798`,
3 files, **+189 / −0**): one `LEGIT` entry `r"|mie-android/"` with its comment,
and the four companion pins the convention uses over the nine paths #754 ships
(surface legitimate; shipped change set passes; admission not overbroad; the
delegated CLI agrees with the API). `--collect-only` **80** → the `+4` is exactly
the new pins, measured per file.

**Composition proven, not assumed.** `git merge --no-edit` of the repair onto
#754's head `7119eeb3`: **0 unmerged files**, composed tree → **80 passed**.

**Live negative control.** Deleting only `r"|mie-android/"` from the real policy
module reddens exactly the three pins that depend on it (`3 failed, 77 passed`);
restored byte-identically (`sha256 0917a9fc…`) → **80 passed**. The three
*completeness* invariants do not redden in that control because `mie-android/` is
not tracked on `main`; they were measured red on #754's tree instead.

Other suites: `tests/architecture` **11 passed**; `test_m02a` +
`test_ci_gate_trigger_coverage` + `test_ci_suite_collection_continuation` +
`test_workflow_injection_boundary` **330 passed**; `py_compile` on the policy
module OK; `--judge` on the PR's full change set exit **0**.

**Gate selection is real for this branch — and now runtime-proven.** 
`sg-02-fe-2-v.yml` lists `scripts/cp10_mutation_boundary_policy.py` and
`tests/test_m02a_ci_gate_integrity.py` in its `paths:` filters for **both**
`push` and `pull_request`, and its boundary step pipes the changed set into
`--judge` — a PR that rewrites the boundary is judged by the boundary it
rewrites. Measured at head `5e237798`, polled to completion: **11/11 check-runs
`completed/success`**, including **`validate`** (the SG-02-FE.2-V CP10 gate),
`test`, `boot-syntax`, `posture-currency`, `console-contract`, `Full-history
secret scan`, `provider-forensics`, `bundle-beta-evidence`,
`native-arkadia-golden-workflow`, `beta-beta-01-english`, `beta-beta-02-hausa`.
The CP10 gate is green on the branch that rewrites it.

**Not done, deliberately:** no merge, no draft converted to ready, no branch
deleted, no deployment, no acceptance, no device claim, and **no change to
#754's own tree**. Merge order is human-only; recommended **#755 first, then
#754**, because #754's `test` check cannot go green while the failing assertion
is in the base tree.

### Pulse 10 — 2026-11-30T18:06Z–18:45Z

**Selection: Sonata — by rotation past two re-measured BLOCKED verdicts.**

Clocks measured from open-PR `updated_at` with portfolio-documentation pushes
excluded: **FSN `10:14:43Z` (#31) < Sonata `16:24:42Z` (#15) < Arkadia
`16:57:10Z` (#754)**. Arkadia's `17:19:26Z` (#755) and `17:19:25Z` (#753) are
pulse 09's own work and this ledger's own commit, so neither counts as
engineering progress.

- **FSN — BLOCKED; no unowned bounded implementation.** Re-measured, not
  inherited: **16** open drafts (`#10, #12, #14, #15, #16, #17, #18, #19, #21,
  #23, #25, #27, #29, #31, #33, #35`) and **11** open issues (`#9, #11, #13,
  #20, #22, #24, #26, #28, #30, #32, #34`), every issue owned by an open draft.
  **FSN CI state is `UNKNOWN`, not green** — the `check-runs` read is still
  refused for this credential on the private repository. Unchanged from pulse 09.
- **Arkadia — BLOCKED on human decisions.** Pulse 09's #755 is complete and
  verified green this pulse: head `5e237798`, **11/11 check-runs
  `completed/success`** including `validate` (the CP10 gate), `test`,
  `boot-syntax`, `posture-currency`, `console-contract`; `MERGEABLE`; still a
  draft. Nothing on it remains for an agent. **Inventory corrected: 68 → 69.**
  Pulse 09 recorded 68 at 17:07Z, but #755 was created at 17:12:21Z, five
  minutes later, so the live count is **69** — the earlier figure is left
  visible rather than overwritten. The newest PR is still #755; no PR has been
  opened in Arkadia since.
- **Sonata — NOT blocked, and pulse 09's BLOCKED verdict is corrected.** Pulse 09
  recorded "no unowned defect" and listed the remaining work as human merge, S2
  licensing, the S5 contract and the `MainActivity.kt` composed-tree
  verification. It **omitted a recorded observation that is owned by #16**:
  `$2,000` → `20 hundred dollars`. That is agent-legal work on an open draft, so
  Sonata held a legal continuation and was not blocked.

**Work performed — one bounded continuation of Sonata #16 (no new PR).**

The recorded observation, reproduced on #16's head `a0a798e` before any change:

| Input | Before | After |
|---|---|---|
| `It costs $2,000.` | `It costs 20 hundred dollars.` | `It costs 2000 dollars.` |
| `It costs $2000.` | `It costs 20 hundred dollars.` | `It costs 2000 dollars.` |
| `1,950 units shipped.` | `19 50 units shipped.` | `1950 units shipped.` |
| `2,099 members.` | `20 99 members.` | `2099 members.` |

The recorded case was one instance of a **class**: every comma-written quantity
in 1900–2099 was read as a year, not only money. Two faults, and the first is an
ordering fault rather than a pattern fault:

1. The year rule ran **after** the thousands separators were stripped, so
   `2,000` and `2000` were the same string by the time it ran. A year is never
   written with a thousands separator, so the separator is the signal — the rule
   now runs **before** the strip.
2. A currency amount written without a separator had no separator to warn it.
   `normaliseSymbols` runs first, so the unit word is already present, and a
   currency amount is never a year: the rule is skipped when the four-digit run
   is followed by `dollars|euros|pounds|yen`. The guard is limited to those four
   words because a general word guard would stop year detection altogether
   (`in 2026 the …` is a word too).

Head **`35d957f`**, 3 files, **+189 / −20**. The bounded 1900–2099 window and
the digit/decimal guards are unchanged, so `3.2026`, `12026`, and bare `2000` →
`20 hundred` all behave exactly as before.

Measured: `ci/run-ci.sh --check` **448 → 451 tests**, both jobs exit 0. The 448
baseline at `a0a798e` was re-measured this pulse rather than inherited.

**Two negative controls, each reverting one half alone, source restored
byte-identically (`sha256 5ad319be…`):**

| Control | Reverted | Result |
|---|---|---|
| 1 | the ordering (separator strip restored in front of the year rule) | **1 failure** — `a separator-marked quantity is not read as a year`; `$2000` still passes, because the guard alone protects it |
| 2 | the currency-unit guard | **1 failure** — `a currency amount is not read as a year`; `2,000` still passes, because the ordering alone protects it |

Neither control reddens `a bare year is still split` — the added control test
that keeps the repair from being "stop splitting years".

**CI on #16 head `35d957f`** — **all 5 check-runs `completed/success`**, read at
2026-11-30T19:05Z: `JVM verification (app core + narration core)`, and
`Build Release APK` + `Instrumented tests (API 34 emulator)` on **both** `push`
and `pull_request`. The JVM job is the one that compiles and runs the changed
source; the APK job compiled the changed tree against the Android toolchain and
the emulator job ran the instrumented suite, neither of which the local harness
can do (`android_sdk=ABSENT`). That is CI evidence about the tree — **not** a
physical-device acceptance claim, and emulator tests are not device validation.

**Not done, deliberately:** no merge, no draft converted to ready, no branch
deleted, no deployment, no acceptance, no device claim. Android Gradle build,
lint and instrumented tests remain **NOT RUN** (no Android SDK here) and are
never reported as passing. `2000 people` (bare, unseparated, non-currency) is
recorded as still misread and **not** repaired — it needs a quantity-versus-year
context model, a larger change than this continuation.

**Toolchain note, re-measured (supersedes the pulse-07 recipe in one respect).**
`openjdk-17-jdk-headless` is **not available** in this image; only
`openjdk-21-jdk-headless` is in the apt index, and Kotlin 1.9.22 runs on JRE 21
with `-jvm-target 17` unchanged. The extraction target must be writable —
`/opt/tools` is root-owned, so `zipfile.extractall('/opt/tools')` raises
`PermissionError` while still printing nothing fatal; extract into `/tmp/tools`
and pass `KOTLINC` / `LIB` / `STD`. `kotlinc`'s launcher scripts also need
`chmod +x` after a Python-based unzip, or the harness reports `COMPILE FAILED`
in 0.3 s. `annotation-jvm-1.7.1.jar` must be saved as `annotation-1.7.1.jar`,
the name the harness's classpath expects.

---

### Pulse 11 — 2026-11-30T19:06Z–19:45Z

**Selection: Family Safety Network — the oldest clock, and its BLOCKED verdict was
wrong for the third pulse running.**

Clocks measured from open-PR `updated_at` with portfolio-documentation pushes excluded:
**FSN `10:14:43Z` (#31) < Arkadia `17:19:26Z` (#755) < Sonata `18:18:12Z` (#16)**.
Arkadia's `18:23:20Z` (#753) is this ledger's own commit and is not engineering
progress. FSN is oldest, so the rule's first candidate was FSN — and FSN held a legal,
unblocked continuation.

**Correction 1 — FSN CI state is NOT `UNKNOWN`. It is measured, and `main` is green.**
Pulses 07, 08, 09 and 10 each recorded `UNKNOWN` because
`GET /commits/<sha>/check-runs` returns **403 `Resource not accessible by integration`**
on this private repository. That endpoint is refused; the adjacent one is not:
`GET /repos/…/actions/runs?head_sha=<full sha>` answers normally (**86** runs on
record). At `main` `18c729735fd428622ea70b76571aa38e518a9774` it returns
**`FSN CI` push → `completed/success`** (`created_at` 2026-11-26T08:22:37Z). Four
pulses reported an absence that was a property of the query, not of the repository —
the same class as the abbreviated-`head_sha` trap already recorded in this ledger.
Per-head CI is now readable the same way (used on this pulse's own head, below).

**Correction 2 — a BLOCKED verdict that omits a recorded observation is wrong.**
Pulses 07–10 declared FSN blocked on "no unowned bounded implementation", checking the
issue list and the README. Re-reading the sixteen PR bodies for observations their own
authors recorded and declined produced five candidates, classified by measurement:

| Recorded by | Observation | Classification |
|---|---|---|
| #29 | `DELETE /account` → 500 on a member-level grant with subject observations | **issue #30, `HUMAN_DECISION_REQUIRED`** — three schema options, an owner must choose |
| #16 | `GET /v1/health` runs `SELECT 1` + `PostGIS_Version()` unthrottled | design change (probe semantics); not agent-legal |
| #21 | THREAT-MODEL §5.5 stale, "left to #17" | **unowned** — #17's file list contains no `THREAT-MODEL.md` |
| #25 | THREAT-MODEL F3/F4 rows deny controls that exist, "the follow-up recorded in #24" | **unowned** — #25 *is* the fix for #24, and it declined them |
| #10 | THREAT-MODEL:90 "default secret"; README status block | README is #18's (already fixed there); the model clause was unowned |

So FSN was **not** blocked. The two defers ("left to #17", "recorded in #24") each
rested on a premise that measurement contradicts, which is why four pulses walked past
the work.

**Work performed — one bounded continuation of FSN #25 (no new PR).**

#25's own `RELEASE-CHECKLIST.md` measures F3 as `MET` and F4 as `PARTIAL` **and says in
both rows that the threat model still denies those controls**. The pull request therefore
contradicted itself about revision `18c72973`. Measured against that revision's source:

| Place | Model said | `main` `18c72973` measures |
|---|---|---|
| F1 | "a development HMAC token **with a default secret**" | `config.py:40` "There is deliberately NO default signing secret in source"; `issue_token` refuses without `FSN_TOKEN_SECRET` |
| F3 | "No TLS enforcement in application code" | `main.py:27` `enforce_https` → `400 https_required`; `config.py:150` refuses to boot in production without `FSN_REQUIRE_HTTPS` |
| F4 | "No data retention or deletion policy; no right-to-erasure path" | `retention.py:42,61,89` `purge_expired` / `erase_member_data` / `erase_account_data`, on three routes |
| §5.5 | "no retention or deletion policy is implemented" | the same three functions |

All four corrected in one commit (`e432abc`) on #25's own branch. **No finding is
closed:** F1 stays `OPEN — blocks release`, F3 keeps an open deployment gate, F4 stays
`PARTIAL` (no scheduler runs purge — #17; account erasure still 500 — #30).

New guard `backend/tests/test_threat_model_currency.py` (8 nodes) pins the class: no
stale denial may be restated, each repaired claim must sit in its own findings row, the
module each row cites must still define the symbol it names, and the checklist must
agree about F3 and F4.

Measured: `pytest tests/test_threat_model_currency.py tests/test_release_checklist.py -q`
→ **15 passed** (8 new + 7 existing). Three live negative controls:

| Control | Reverted | Result |
|---|---|---|
| A | stale F3 denial restored in the real model | **3 failed, 4 passed**; restored, sha256 `2f9b66f0…` identical |
| B | `async def enforce_https` renamed in `main.py` | **1 failed, 6 passed**; restored, sha256 `5d80f162…` identical |
| C | checklist F4 status changed to `MET` | **1 failed, 14 passed**; restored, sha256 `14253b85…` identical |

**The first cut of the guard had a real defect, found by its own control.** Control A
initially reddened **4** nodes, because `test_detector_flags_a_deleted_control` fed the
*live* model into a synthetic check and counted problems — so it was coupled to the
corpus it was meant to be independent of. It now builds its own model text from
`BACKED_CLAIMS`; the same control then reddens exactly the 3 nodes it should.

**Composition measured, not assumed.** #16 and #21 also edit `THREAT-MODEL.md`:

| Pair | Result |
|---|---|
| #25+`e432abc` × #16 | **conflict**, one contiguous block (the F1–F4 rows); resolves mechanically by keeping #16's F2 row beside the corrected F1/F3/F4 rows |
| #25+`e432abc` × #21 | **clean** |
| resolved `#25+#16+#21` tree | **15 passed** — same nodes as the branch alone |
| then × #15 | conflict on `documentation/api/API-CONTRACT-v1.md` = **recorded Defect B**, reproduced on `#25`+#21 **without** this change, so not attributable here |

Recommended order for a human: #25 and #21 in either order, then #16 with its four-row
resolution, then #15 with Defect B's.

**CI on #25 head `e432abc`** — `pull_request` run **`46492971245`
`completed/success`**, all three jobs: `Backend tests (PostgreSQL + PostGIS)`,
`Secret scan`, `Android build`. The backend job is the one that executes the DB-backed
suite this sandbox cannot run, so it is the authority for the modules the local run
skipped. The `push` run (`46492956217`) was still `in_progress` at observation and is
**not** claimed.

**Arkadia drift recorded.** `main` advanced `8f746f9e` → **`2790f3f7`** when a human
merged **#680** at 2026-11-30T18:14:33Z (merge commit `2790f3f7`). That merge also
explains the inventory: pulse 10 recorded **69** open PRs at 18:10Z; the live count at
19:07Z is **68**, and the delta is #680 closing, not a miscount.

**CI on this ledger's own head `0813bfd0`** (read at 2026-11-30T19:58Z): 3 runs —
`security-secret-scan` **success**, `N-ATLAS provider forensics` **success**,
`N-ATLAS external beta validation` **failure**. The failure is the external provider, not
this tree: job `beta-beta-02-hausa` logged
`"reason": "external runtime did not return usable inference"`, `bundle-beta-evidence`
failed as its derived consequence, and `beta-beta-01-english` **succeeded**. That is the
mirror of the reading recorded for #752's docs-only head (English failure, Hausa success)
— the pair flakes per language on docs-only trees, so neither outcome is evidence about
a repository tree.

**Not done, deliberately:** no merge, no draft converted to ready, no branch deleted, no
deployment, no acceptance, no device claim. Sonata and FSN merges remain human-only.


### Pulse 12 — 2026-12-01T00:07Z–00:40Z

**Selection: Family Safety Network — the oldest clock, and the candidate survived a near-miss.**

Clocks measured from open-PR `updated_at` with each pulse's own pushes excluded:
**FSN `10:14:43Z` (#31) < Arkadia `17:19:26Z` (#755) < Sonata `18:18:12Z` (#16)**.
FSN #25's `19:14:24Z` is pulse 11's own push and does not count; Arkadia #753's
`19:18:31Z` is this ledger's own commit. Default-branch heads are unchanged from
pulse 11: Arkadia `main` `2790f3f7`, Sonata `feature/sonata-tts-app` `7c4e6a64`,
FSN `main` `18c72973`.

**A near-miss, recorded because it nearly produced a duplicate.** The first candidate
defect this pulse was THREAT-MODEL row **F2** — "No rate limiting on `/v1/locations`
or read endpoints" — which is false at `18c72973`: `routes.py:395` charges `ingest` on
the location write, `:477` and `:537` charge `read` on both location reads, and
`require_maintenance_access` charges `maintenance` **as a dependency**, which a
route-body-only AST scan misses (it reports `run_purge` unthrottled and is wrong).
Measured by AST over 19 route decorators: exactly **five** authenticated routes charge
no budget — `GET /me`, `GET /families/{id}/members`, `GET /families/{id}/sharing-sessions`,
`GET /emergency-events/{id}`, `POST /emergency-events/{id}/acknowledge` — which is
precisely #16's subject, and **#16's own diff rewrites the F2 row**. The defect was
owned, so it was not touched. Checked the owning diff before authoring.

**Work performed — one bounded continuation of FSN #25 (no new PR).**

The unowned defect sat one section away. §5.2 said "The mode is recorded so the purpose
of a read is auditable." Only session **creation** records the mode (`sharing.start`
carries `mode=`/`scope=`); a `location.read` row carries actor, family, target and
outcome and **no** session; `authorize_view` returns the covering session and
`member_location` discards it; and `device_last_location` writes no read row at all
(that path is #21's). The audit trail therefore answers *who read whose location and
whether it was allowed*, not *under which consent purpose*.

Recorded as **F9** rather than described as a capability. Head **`57651e2`**, 6 files,
+175/−5: §5.2 corrected, F9 added (`OPEN`), a checklist row added (`NOT_MET`) and listed
in the release decision, evidence record
`documentation/security/READ-AUDIT-PURPOSE-GAP.md`, README index.

**Not repaired, deliberately.** The fix changes the two read handlers, and both are
edited by open drafts #16 and #21; a third concurrent edit would conflict with both.
F9 stays `OPEN` / `NOT_MET`. Recording a gap is not closing it.

**Guard, in both directions.** `test_threat_model_currency.py` pins the overclaim out,
requires the gap while the code omits the session, and fails if a read row ever carries
it. Measured **15 → 20 passed**. Three controls applied to the live files and restored
byte-identically (`959fc13c…` / `bcb8f49f…` / `4c8808cd…`): A (restore the overclaim)
**2 failed**; B (delete the F9 row) **3 failed**; C (give a `location.read` row the
session) **1 failed**. C is the load-bearing one — it proves the guard is not a one-way
string assertion.

**A pre-existing control was fragile, and this change exposed it.**
`test_release_checklist.py::test_negative_control_an_invented_finding_is_reported`
synthesised its invented finding as `F9`; with F9 now declared, that insertion became a
*duplicate* and the control failed. It now uses `F99`, so declaring a finding can never
silently convert the invention check into a duplicate check. The asserted property is
unchanged — this is a robustness fix, not a weakened assertion.

**CI on #25 head `57651e2`** — runs `46543506310` (`pull_request`) and the paired `push`
run, both **`completed/success`**; jobs `Backend tests (PostgreSQL + PostGIS)`,
`Secret scan`, `Android build`. Read the step log, not the conclusion: the backend job
reports **`81 passed, 1 warning`** and lists the five new nodes `PASSED`, so the guard
executes in CI and not only in this sandbox.

**Not done, deliberately:** no merge, no draft converted to ready, no branch deleted, no
deployment, no acceptance, no device claim. The DB-backed suite was not run here; CI is
its authority.

### Pulse 13 — 2026-12-01T01:06Z– (executed: queue-wide composition at current `main`)

**Selection: Arkadia.** Clocks from open-PR `updated_at` / default-branch head with each
pulse's own pushes excluded: **FSN `2026-11-30T10:14:43Z` (#31) < Arkadia
`2026-11-30T18:14:33Z` (the #680 merge on `main`) < Sonata `2026-11-30T18:18:12Z` (#16)**.
FSN held the oldest clock and was re-measured, not inherited, and is BLOCKED — see R3.
Arkadia is the next-oldest **and** the only one of the three whose remaining work is
verifiable in this sandbox, so it was selected.

**What this pulse did that no prior pulse had done: it merged the queue.** Pulses 03 and 07
measured contended *paths* and a four-PR cohort. Neither answered the question a merge
decision actually needs — *can these drafts merge onto today's `main`, and does the result
pass the gates?* Both are now measured by execution.

**1. Every draft against `main` individually** (`main` `2790f3f7`, 68 open drafts, all
`base.ref == main`). Worktree reset to `main` before each merge:

```
clean=67 conflict=1
CONFLICT 686 AGENTS.md
```

**#686 is the only draft that cannot merge onto `main` today.** `pulls/686` →
`mergeable: false`, `mergeable_state: dirty`, base `fd0a4fdc`, and `git merge-base` against
`main` is `fd0a4fdc` — **8 commits behind**. `AGENTS.md` is touched by **no other open PR**
(`grep` over all 68 file lists: only #686), so this is a *stale-base* conflict with `main`
itself, not a sibling-PR conflict. #686 is the `weaver/recon.py::git_identity` userinfo
redaction change; it needs a rebase or a `main` merge on its branch, both of which are
owner/authority actions here (a rebase needs a force-push, which §10 forbids an agent).

**2. The whole queue in ascending PR order.** One worktree at `main`, `git merge` each head
in turn, aborting on conflict and continuing:

```
clean=63 conflict=5
686 AGENTS.md
687 tests/test_gate2_production_observation.py
728 .github/workflows/canonical-render-browser-smoke.yml
747 docs/control-plane/parallel-ui/lane-state.json
752 tests/test_ci_gate_trigger_coverage.py
```

Four of the five are single-file sibling pairs; the fifth is #686 above.

**3. Correction to pulse 03 — merge *order* is not the remedy for those four pairs.** Pulse
03 recorded four conflicting pairs as needing "an owner ordering decision". Measured in
**both** directions, each pair conflicts either way:

| order | result |
|---|---|
| #687 then #681 | first ok, second **CONFLICT** `tests/test_gate2_production_observation.py` |
| #728 then #689 | first ok, second **CONFLICT** `.github/workflows/canonical-render-browser-smoke.yml` |
| #747 then #684 | first ok, second **CONFLICT** `docs/control-plane/parallel-ui/lane-state.json` |
| #752 then #702 | first ok, second **CONFLICT** `tests/test_ci_gate_trigger_coverage.py` |

Ordering cannot resolve these. Each needs a **content resolution** on one side, which is an
owner decision, not a scheduling one. Recording the distinction matters: an ordering
instruction would have sent a human into a merge that conflicts anyway.

**4. The composed tree was executed, not assumed.** After the 63 clean merges, on the
composed worktree (261 merge-ancestry commits, 0 dirty files):

| gate | result |
|---|---|
| `python -m py_compile api/main.py` | **OK** |
| `python3 -m pytest tests/architecture -q` | **11 passed** |
| governance guards (lane-currency ×2, m02a, boot-syntax wiring, repo-hygiene, pr-wave) | **229 passed** |
| `git ls-files \| python3 scripts/cp10_mutation_boundary_policy.py --judge` | **PASS**, exit 0 |
| `wc -l api/main.py` | **2589** / 2600 |

For comparison, the same five guard modules on `main` alone give **177 passed**; the extra
52 are #736's `tests/test_pr_wave_dry_run.py`, which the composed tree carries and which
passes there.

**5. The `api/main.py` budget is not this queue's blocker — measured, not assumed.** Only
**4 of 68** open drafts touch `api/main.py` at all, and their net effect is *negative*:

| PR | + | − |
|---|---:|---:|
| #701 | 15 | 19 |
| #711 | 2 | 2 |
| #717 | 1 | 6 |
| #729 | 22 | 21 |
| **net** | **40** | **48** |

Net **−8**, which is why the composed tree reads 2589. The 3-line headroom at `main` (2597)
is real but no open PR consumes it. Contention overall is low: 334 path-touches across
**316 distinct paths**, only **15** paths touched by more than one open PR.

**6. Sonata S0 discrepancy, measured — the installed build is not this tree.** The
directive's device observations include "a more natural online neural voice" and an
`UnknownHostException`. `app/src/debug/AndroidManifest.xml` **does** declare
`android.permission.INTERNET` (deliberately, for the MockWebServer instrumented suites),
while `app/src/main/AndroidManifest.xml` declares none and `R11` fails the build if it
returns. A **release** APK built from this tree therefore cannot open a socket, so an
observed online voice or DNS failure must come from a **debug** build or a different tree.
Recorded as an S0 repository/installed-build discrepancy; no code changed for it.

**FSN re-measured and BLOCKED (not inherited):** `main` `18c72973` unchanged; 16 open
drafts; all **11** open issues map to an open draft (spot-verified #30 → #29, whose body
reproduces the `ForeignKeyViolation`); F9 (read-audit purpose) remains recorded-not-repaired
and is sequenced behind #16 and #21, both still open; F1 (identity provider), F7
(certificate pinning) and F8 (Play Integrity) are human-gated or need Play Console
credentials. `FSN CI` on `main` `18c7297` is `push` **`completed/success`**
(2026-11-26T08:22:37Z) — readable via `actions/runs?head_sha=`, still `403` via
`commits/<sha>/check-runs`.

**Not done, deliberately:** no merge, no draft converted to ready, no branch deleted, no
rebase of #686 (force-push is forbidden), no deployment, no acceptance, no device claim. The
Android SDK and a physical device remain absent, so Sonata's instrumented suites and any F3
device acceptance stay `NOT TESTED` here.

**Next legal action:** #686 needs its stale-base conflict resolved by its owner (rebase or a
`main` merge). The four sibling pairs need a per-pair content resolution, not an ordering.
The other 63 drafts are individually mergeable onto `main` today and await owner
draft→ready plus human merge. Nothing in this pulse is a merge, deployment, or acceptance.

### Pulse 14 — 2026-12-01T02:06Z–02:50Z

**Selection: Arkadia — by rotation past a re-measured FSN BLOCKED, and the selected task was
pulse 13's own named next-legal-action.**

Clocks measured from open-PR `updated_at` / default-branch head with each pulse's own writes
excluded: **FSN `2026-11-30T10:14:43Z` (#31) < Arkadia `2026-11-30T18:14:33Z` (the #680 human
merge on `main`) < Sonata `2026-11-30T18:18:12Z` (#16)**. Pulse 12's push to FSN #25
(`2026-12-01T00:17:48Z`) and pulse 13's commit to Arkadia #753 (`2026-12-01T01:14:24Z`) are the
pulses' own writes and do not count as engineering progress. Default-branch heads are unchanged
from pulse 13: Arkadia `main` `2790f3f7`, Sonata `feature/sonata-tts-app` `7c4e6a64`, FSN `main`
`18c72973`.

**FSN re-measured, not inherited — this ledger records that FSN's BLOCKED verdict was wrong three
pulses running, so the verdict was re-derived from the PR bodies rather than from the issue list.**

- **16** open drafts, **11** open issues, every issue referenced by an open draft.
- All 16 PR bodies were re-read for observations their own authors recorded and declined:

| Recorded by | Observation | Classification |
|---|---|---|
| #16 | `GET /v1/health` runs `SELECT 1` + `PostGIS_Version()` unthrottled | changes **probe semantics** — a deployment/probe-contract change, not agent-legal |
| #29 | `erase_account_data` raises `ForeignKeyViolation` | **issue #30, `HUMAN_DECISION_REQUIRED`** (three schema options) |
| #25 (pulse 12) | **F9** — the `location.read` row carries no consent session | recorded-not-repaired, sequenced behind #16 and #21, **both still open** |
| #23 | widening the TLS scheme-list acceptance | deliberate security-control decision |
| #27 | guardian/minor consent boundaries | product and legal decision |

- FSN CI is **readable and `main` is green**: `FSN CI` `push` **`completed/success`** on
  `18c729735fd428622ea70b76571aa38e518a9774` via `actions/runs?head_sha=<full sha>`;
  `commits/<sha>/check-runs` still returns **403 `Resource not accessible by integration`**. The
  endpoint distinction recorded at pulse 11 still holds.

→ **FSN BLOCKED on human decisions for this pulse**; the rule rotates. Sonata was re-measured for
completeness — **9** drafts, all `MERGEABLE` / `SUCCESS` in one GraphQL rollup — and holds no
unowned defect (S2 licensing and S5's contract are human decisions).

**Work performed — one bounded reconciliation: #686's stale base resolved.**

Pulse 13's own next-legal-action named this unit: #686 was the **only** draft of 68 that could not
merge onto `main` (`mergeable: false`, `mergeable_state: dirty`, base `fd0a4fdc`, 8 commits
behind). It was reproduced first, in a detached worktree at `refs/pull/686/head` `330f5874`:
merging `main` conflicted on **exactly one file** — `AGENTS.md`, one region, in the GOV-04 block.

**Why the resolution is mechanically determined rather than a governance judgement:**

| | Carries |
|---|---|
| `fd0a4fdc` (this branch's base) | `## GOV-04 — bounded merge delegation (authorized; activation pending)` + *"GOV-03 human-only execution remains the active rule until this GOV-04 amendment is independently reviewed and human-merged…"* |
| `main` (later human merge **`aef65542`**, #724) | `## GOV-04 — bounded merge delegation (ACTIVE 2026-11-24; PR #722)` + the post-activation body |

`main`'s record is taken because it is the **later human-merged governance evidence**; keeping the
pre-activation wording would deny a human merge that actually happened. No governance sentence was
authored, invented, or softened — this is the recorded *loss-restoration* class, not a
reinterpretation. This branch's own contribution, its new
`## A tracked artifact turns a read-model leak into a published one (secret-hygiene)` section (37
lines), is preserved **verbatim**.

**Proof in both directions — the check that a merge-loss resolution needs:**

```
git diff origin/main -- AGENTS.md          -> 37 insertions(+), 0 deletions(-)
git diff refs/remotes/pr/686 -- AGENTS.md  -> 4 insertions(+), 2 deletions(-)
```

The first says the resolved file is `main` **plus this PR's section only**, so `main`'s governance
text is byte-identical. The second says the only content replaced is the two superseded governance
lines. The PR's total diff is still the same **6 files**; no scope was added.

| Gate | Result |
|---|---|
| `python scripts/agents_md_encoding_audit.py` | `alterations=0`, `oracle_reproduced=True`, Cyrillic `0 -> 0`, **exit 1** — identical to the `main` baseline measured this pulse, so the insert-only constraint holds |
| `pytest tests/test_repository_remote_redaction.py` | **18 passed** |
| `pytest tests/test_agents_md_encoding_adjudication.py` | **21 passed, 2 skipped** |
| `pytest tests/architecture` | **11 passed** |
| `git ls-files \| python3 scripts/cp10_mutation_boundary_policy.py --judge` | **PASS**, exit 0 |
| `py_compile` `weaver/recon.py`, `lab/observatory/git.py` | OK |

**GitHub agrees the conflict is gone.** Head `330f5874` → **`d3a15c06`** (a **fast-forward** push to
the PR's own branch; no force-push, no push to `main`), merge-base `fd0a4fdc` → `2790f3f7` (= `main`),
`mergeable` `false`/`dirty` → **`true`**/`unstable` → after CI, **16/16 check-runs
`completed/success`**, including `lab-security-contract` (the gate that executes this PR's own
guard), `validate` (the CP10 gate), `test`, `boot-syntax`, `console-contract`,
`trigger-coverage`, `verdict-step-integrity`, `posture-currency`, `provider-routing` (full suite),
`Full-history secret scan`, `provider-forensics`, `mvp2-validation`, `bundle-beta-evidence`,
`native-arkadia-golden-workflow`, `beta-beta-01-english`, `beta-beta-02-hausa`.

**Inventory unchanged: 68 open drafts.** No PR was opened, closed, or converted to ready this pulse.
#686 is no longer the odd one out — **all 68 are now individually mergeable onto `main`**; the four
sibling pairs still need a per-pair content resolution (pulse 13 measured that ordering cannot
resolve them).

**Not done, deliberately:** no merge, no draft converted to ready, no branch deleted, no rebase of
any other branch, no deployment, no acceptance, no device claim. The four contended pairs
(#681/#687, #689/#728, #684/#747, #702/#752) were not touched — each is a content decision on
another PR's subject.

**Next legal action:** the four sibling pairs need a per-pair content resolution by their owners;
then draft→ready for the queue and human merge. #686 itself now only needs human review at
`d3a15c06`.
### Pulse 15 — 2026-12-01T03:06Z– (fresh reconstruction; every repository re-measured, none inherited)

**Selection: no repository holds an agent-legal implementation task this pulse. The bounded work
performed was evidence reconciliation at the current base, plus this record.** The fairness rule was
still evaluated first, from live clocks with each pulse's own writes excluded:

| Repository | Oldest non-pulse clock | Source |
|---|---|---|
| FSN | `2026-11-30T10:14:43Z` | #31 |
| Arkadia | `2026-11-30T18:14:33Z` | the #680 human merge on `main` |
| Sonata | `2026-11-30T18:18:12Z` | #16 |

FSN is oldest, so the rule selects FSN. FSN was then **re-derived, not inherited** (pulse 14's own
lesson): **16** open drafts, **11** open issues (`#9 #11 #13 #20 #22 #24 #26 #28 #30 #32 #34`), every
issue referenced by an open draft, and the four recorded human decisions unchanged (Defect A / Defect
B, F9 sequenced behind #16 and #21, the F1 identity-provider replacement, issue #30's schema choice).
→ **FSN BLOCKED**, the rule rotates.

Sonata re-measured: **9** drafts, **1** issue (#1, the mission — not a task); S2 is licensing-gated and
S5's contract is unverified, both human. → **Sonata BLOCKED.**

Arkadia re-measured at `main` `2790f3f7`: **68** open PRs, all drafts; **10** open issues, none
bounded; `main` green (`test`, `posture-currency`, `engineering-scheduler`, `console-contract`,
`boot-syntax`, `Full-history secret scan` all `success`, `weaver_evolution` `skipped`). → **Arkadia
BLOCKED**; its remaining work is human merge plus the four pair resolutions below.

**1. Supersession re-derived at the current base — pulse 03's measurement re-executed, not quoted.**

All 741 `refs/pull/*/head` were fetched and the 68 open heads diffed against `main` `2790f3f7`:

| Result | Count |
|---|---|
| head is an ancestor of `main` (`ahead=0`) | **0** |
| content fully present in `main` (`files=0`) | **0** |

The oracle was validated against two hand-checked cases before its aggregate was trusted (pulse 03's
recorded failure mode): `#753` → **1** file, matching `pulls/753`'s `changed_files: 1`; `#686` → **6**
files, matching `pulls/686`'s `changed_files: 6`. **No open PR is closable as already-landed on this
evidence.**

**2. The contention graph grew, and the conflict set did not.**

| Base | Contended paths | Pairs | Clean | Conflict |
|---|---|---|---|---|
| `8f746f9e` (pulse 03) | 16 | 18 | 14 | 4 |
| `2790f3f7` (this pulse) | **16** | **21** | **14** | **4** |

The three new pairs are all clean (`#701+#711`, `#682+#684`, `#717+#721` territory), and the four
conflicting pairs are **exactly the four already recorded** — `#681+#687`
(`tests/test_gate2_production_observation.py`), `#684+#747`
(`docs/control-plane/parallel-ui/lane-state.json`), `#689+#728`
(`.github/workflows/canonical-render-browser-smoke.yml`), `#702+#752`
(`tests/test_ci_gate_trigger_coverage.py`). Measured with `git merge-tree --write-tree`, which reports
conflicts by file without a worktree.

**3. The four pairs are blocked on *authority*, not on a missing content decision.**

Pulse 13 measured each pair in both directions: the second merge conflicts either way, so ordering
cannot resolve them. This pulse adds the missing half of that argument. A conflict-free reconciliation
has exactly two shapes, and neither is agent-legal here:

| Remedy | Why it is out of bounds |
|---|---|
| rebase the later side onto the earlier | needs a **force-push** — forbidden by directive §14 and by the repository contract |
| merge one sibling into the other, close the loser | imports another PR's content into a reviewed diff and requires a **closure decision** on another author's PR |

So the pairs are `HUMAN_DECISION_REQUIRED`. This is a sharper statement than "content decision": the
content is a union in each case (verified for `#702+#752`, whose only overlap is one module-docstring
region), and what is actually missing is an authority that may force-push or consolidate.

**4. The `api/main.py` budget was re-composed at the current base, and its gate gap re-verified.**

| Tree | Lines (budget 2600) |
|---|---|
| `main` `2790f3f7` | **2597** |
| #701 alone | 2593 |
| #711 alone | 2597 |
| #717 alone | 2592 |
| #729 alone | 2598 |
| all four composed (701→711→717→729) | **2589** |

Reproduces pulse 03's composed figure of 2589 exactly; the composition is conflict-free and **under
budget**, so no single merge breaches the invariant.

The *enforcement* gap is still open at the current base, and re-derived rather than assumed:
`grep -rln "tests/architecture" .github/workflows/` → **`provider-routing.yml` only**; its `paths`
filter names `tests/architecture/**` and **no** `api/main.py` and no `api/**`; and the three workflows
that do name `api/main.py` (`n-atlas-developer-lab.yml`, `openapi-security-metadata.yml`,
`executive-office-identity-governance.yml`) run no architecture suite. A commit that only grows
`api/main.py` therefore runs the budget assertion **nowhere** — 3 lines of headroom with four drafts
changing the file. This is #752's own defect and #752 repairs it, so it is **owned**; no new PR was
opened for it.

**5. New live staleness found on `main`, recorded not repaired.**

`docs/control-plane/parallel-ui/lane-state.json` on `main` lists **#669** under `unassigned_open_prs`
as an open draft, while `pulls/669` is `state=closed`, `merged=true`, closed
`2026-11-20T06:22:32Z`. `scripts/lane_state.py --check` exits **0** on `2790f3f7` because that field is
written and printed but **judged nowhere** (the same write-only-field class recorded earlier for
`head_sha`). The data is stale, the guard cannot see it, and the file is owned by **two** open drafts
(#684, #747) — a third concurrent edit is exactly the conflict pulse 13 recorded for a third S3 edit.
Recorded, not repaired.

**Not done, deliberately:** no merge, no draft converted to ready, no branch created or deleted, no
force-push, no rebase, no consolidation of any pair, no edit of `lane-state.json`, no deployment, no
acceptance, no device claim. `api/main.py` was not modified.

**Next legal action:** the four pairs need an authority that may force-push or consolidate (or an
owner-side content edit on one branch); then draft→ready for the 68 and human merge under GOV-04.
`#686` needs only human review at `d3a15c06`; `#755` remains the first merge in the #755→#754 order.

**Method note (cheap to reuse):** `git merge-tree --write-tree <a> <b>` answers "does this pair
conflict, and on which file" without a worktree, so 21 pairs cost seconds instead of 21 checkouts. It
reports the *tree*, not a commit — a follow-on merge of a third branch needs a real worktree, as the
`api/main.py` composition above did.

### Pulse 16 — 2026-12-01T04:06Z– (fresh reconstruction; fairness clocks re-measured)

**Selection: Arkadia.** The fairness clocks were re-measured live, and pulse 15's table is corrected here
rather than inherited: it read FSN's clock from `#31` (`10:14:43Z`) alone and therefore omitted FSN `#25`
(`2026-12-01T00:17:48Z`, pulse 12's own work) and Arkadia `#686` (`2026-12-01T02:23:19Z`, pulse 14's repair).

| Repository | Newest open-PR `updated_at` (portfolio-documentation PRs excluded) | Source |
|---|---|---|
| Sonata | `2026-11-30T18:18:12Z` | #16 |
| FSN | `2026-12-01T00:17:48Z` | #25 |
| Arkadia | `2026-12-01T02:23:19Z` | #686 |

Sonata is oldest, so the rule selects Sonata first. It was **re-derived, not inherited**: 9 open drafts and
**1** open issue (`#1`, the mission statement — not a task). Its only recorded-unowned item is the normalizer
defect #16 named in its own "Not covered" section (`2000 people` → `20 hundred people`). That judgement was
**corroborated at source, not accepted**: the year rule is a context-free substitution —
`TextNormalizer.kt:372`, `t.replace(Regex("(?<![\\d.])(19[0-9]{2}|20[0-9]{2})(?![\\d.])"))` — with no preceding
or following word check, so *every* 1900–2099 quantity is spoken as a year. A repair needs a year-context signal
the pipeline does not carry, and the file is owned by #15/#16 whose adjacent rules already required a
composed-tree execution. → **Sonata BLOCKED for this item; rotation.**

FSN is next and also **BLOCKED**, re-derived: 16 open drafts and 11 open issues, and every issue is referenced
by at least one open draft (`#34→#35`, `#32→#33`, `#30→#25`, `#28→#29/#30`, `#26→#27`, `#24→#25`, `#22→#23`,
`#20→#21`, `#13→#14`, `#11→#12/#20/#21`, `#9→#10/#11`). The four recorded human decisions are unchanged.

→ **Arkadia selected** for one bounded reconciliation task.

**Work performed — duplicate-repair detection in the open-PR queue (new; pulse 15 recorded the opposite).**

Pulse 15 recorded the `api/main.py` budget enforcement gap as "#752's own defect and #752 repairs it, so it is
**owned**; no new PR was opened for it". That is incomplete. **Two open drafts repair the same defect by
different means**, and they touch disjoint files, so nothing prevents both from landing.

| PR | Head | Files | Means |
|---|---|---|---|
| #752 `gate-hygiene/api-main-budget-input-selection-01` | `832bab4dac0e0d44f4b4c9b44c7be627d33d452d` | 3 | adds `api/main.py` and the guard to `provider-routing.yml`'s `paths` filter — a job that already runs `pytest tests/architecture -q` |
| #696 `gate10/architecture-budget-ci-wiring-01` | `0de1cf3aea7928f261adac794964e771cd4300a7` | 4 | adds a **new** `.github/workflows/architecture-budget.yml` selecting `api/**` and `tests/architecture/**` |

Measured this pulse at `main` `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e`:

- `pytest tests/architecture -q` on `main` → **11 passed in 1.74s**, so the architecture step that #752 makes
  `api/main.py`-only commits run is already green on `main`.
- Composed #752 then #696 in a detached worktree from `main`: **zero unmerged files**, composed tree
  `5b73e5eaaa9ea450da12ad87819f77e9762155b7`, 7 paths against `main`.
- On that composed tree, `pytest tests/architecture tests/test_ci_gate_trigger_coverage.py
  tests/test_architecture_budget_ci_wiring.py -q -rEf` → **158 passed in 3.59s**.
- `grep -rl "tests/architecture" .github/workflows/` on the composed tree → **two** workflows:
  `architecture-budget.yml` and `provider-routing.yml`.

So neither PR's guard detects the duplication, both are green together, and the composed tree carries **two
gates for one invariant**. Either PR alone closes the defect.

**One of #696's recorded premises no longer holds, measured not argued.** #696's workflow comment defers to
`tests/test_ci_gate_trigger_coverage.py`'s note that widening `provider-routing.yml` "would turn every API pull
request red with debt it did not introduce". At `2790f3f7` that is false: `provider-routing.yml` judges the
candidate suite against a **merge-base baseline** (`scripts/provider_routing_gate.py --baseline baseline.json
--candidate candidate.log`), so pre-existing failing nodes cannot redden it, and its architecture step is green
on `main` (11 passed). What survives of #696's case is **cost**, not redness: the dedicated gate runs one
~2-second stdlib suite, while `provider-routing` runs the whole suite twice.

**Ordering inputs for #752, re-measured.** `#740` also edits `provider-routing.yml`'s `paths` filter and
composes with #752 cleanly (`git merge-tree --write-tree` → rc 0, no conflicted file), so the GOV-04 input line
and the budget input line can land in either order. The recorded `#702`+`#752` conflict on
`tests/test_ci_gate_trigger_coverage.py` **still reproduces** (`git merge-tree --write-tree` → rc 1, two stages
for that path).

**Not done, deliberately:** neither PR was closed, neither was claimed to supersede the other, nothing was
force-pushed or rebased, no draft converted to ready, no merge, no deployment, no acceptance. **This is a
recommendation, not a closure** — choosing "one dedicated narrow gate" over "one existing broad gate" is a
gate-design decision for the owner, and the directive forbids closing work to reduce a count.

**Not done for other reasons:** the stale `unassigned_open_prs` entry recorded by pulse 15 was not repaired —
its file is still owned by #684 and #747, and a third concurrent edit is the recorded conflict hazard.

**CI on this pulse's head `0c1fec51`** (read 2026-12-01T04:12Z, 6 check-runs): `Full-history secret scan`,
`provider-forensics` and `beta-beta-01-english` **success**; `native-arkadia-golden-workflow` **skipped**;
`beta-beta-02-hausa` and `bundle-beta-evidence` **fail**. Classified **environmental, by contrast**: this head is
docs-only, and on the previous head `a8401f15` the *opposite* beta job failed (`beta-beta-01-english`) while
`beta-beta-02-hausa` passed — the same pair alternating on the same tree shape, which is not attributable to a
documentation change. The failing job's own log records
`"reason": "external runtime did not return usable inference"`, and `bundle-beta-evidence` exists only to require
both language evidence files; it is derived from that same external runtime.

Then, three minutes later on this pulse's next head `4f5d1d07` (the same docs-only change plus this paragraph),
**all three of those checks pass** — `beta-beta-01-english`, `beta-beta-02-hausa` and `bundle-beta-evidence` —
while `Full-history secret scan` and `provider-forensics` stay `success` and `native-arkadia-golden-workflow`
alone remains pending. A pair that fails and then recovers within three minutes on a tree whose only delta is a
markdown append is the same external runtime, and it is not attributable to the change.

---

### Pulse 17 — 2026-12-01T05:06Z– (fresh reconstruction; pulse 16's Sonata BLOCKED refuted at source)

**Selection: Sonata — the oldest clock, and the "BLOCKED" verdict did not survive re-derivation.**

| Repository | Newest open-PR `updated_at` (portfolio-documentation PRs excluded) | Source |
|---|---|---|
| Sonata | `2026-11-30T18:18:12Z` | #16 |
| FSN | `2026-12-01T00:17:48Z` | #25 |
| Arkadia | `2026-12-01T04:13:22Z` | #752 (and #696, same minute) |

Live counts re-measured, not inherited: Arkadia **68** open PRs / **10** issues; Sonata **9** / **1**;
FSN **16** / **11**. Base SHAs unchanged since their last observation — Arkadia `2790f3f7`,
Sonata `7c4e6a64`, FSN `18c72973`.

**The refuted verdict.** Pulse 16 declared Sonata BLOCKED on its only recorded-unowned item, the
`2000 people` → `20 hundred people` reading, on the reasoning that *"a repair needs a year-context
signal the pipeline does not carry"*. That reasoning is correct for `1950` (year "nineteen fifty" vs
quantity "one thousand nine hundred fifty") and **wrong for `2000`**. "Twenty hundred" is not how a
person says that number in *either* reading, so both readings converge on "two thousand" and no
context is needed. The rule is bounded to 1900–2099 (`TextNormalizer.kt:408`), so 1900 and 2000 are
the only double-zero years it can meet.

The recorded item was also **not** an orphan: it sits in #16's own "Not covered" section, and #16 is
the owning, oldest-clock PR. Continuing the owner is the directive's first preference, so this is a
commit on #16's branch, not a tenth Sonata draft.

**Work performed — one bounded S1 repair.** Base `35d957f` (`#16` head), branch
`fix/currency-unit-follows-amount-01`, new head `4537f9b5a8189774be485c491c3f1f11af608953`.

| Input | Before | After |
|---|---|---|
| `2000` (year context) | `20 hundred` | `two thousand` |
| `2000 people` (quantity) | `20 hundred people` | `two thousand people` |
| `1900`, `1900 people` | `19 hundred…` | unchanged |
| `2026`, `1999`, `3.2026`, `12026` | — | unchanged |

**Two existing assertions pinned the defect as intended behaviour**, which is why this was a
test-correcting change and not only a source change: `a year ending in double zero is said as
hundred` asserted `"20 hundred"` for `"2000"`, and the `a bare year is still split` *control* carried
the same expectation. Both were corrected; fixing one and leaving the other would have left the class
in place. The first test is renamed to describe the corrected behaviour (its old name described the
bug). One node is added for the bare-quantity case.

**Measured with the tracked harness, not asserted** (`ci/run-ci.sh --check`, JDK 17 + kotlinc 1.9.24
+ the nine classpath jars, all resolved from `repo1.maven.org` / `dl.google.com` and preflight-verified
as real zips):

| Tree | Result |
|---|---|
| base `35d957f` | `total_tests=451 job1_exit=0 job2_exit=0` |
| branch `4537f9b` | `total_tests=452 job1_exit=0 job2_exit=0` |

**Negative control** — source reverted alone, corrected tests kept, then restored byte-identically:
`Tests run: 23, Failures: 3`, and exactly the three corrected/added assertions redden, each with
`expected:<[two thousan]d> but was:<[20 hundre]d>`. Nothing else in the class moves, so the repair is
bound to the defect rather than to the surrounding year rules.

**CI on `4537f9b`.** First read at 2026-12-01T05:17Z: `JVM verification (app core + narration core)`
→ `completed/success` (the CI execution of the same harness, on the same sources), `Sonata CI` push →
`completed/success`, and both `Build Sonata APK` runs `in_progress` — recorded then as **NOT CLAIMED**
rather than green. Re-read at 2026-12-01T05:24Z, **all five check-runs and all three runs are
`completed/success`**: `JVM verification`, `Instrumented tests (API 34 emulator)` ×2, `Build Release
APK` ×2; runs `Build Sonata APK` (`pull_request` and `push`) and `Sonata CI` (`push`). The earlier
pending reading is **superseded** — an `in_progress` job is a snapshot, not a verdict, and this pulse
would have carried a false negative had it stopped at 05:17Z.

A green APK job is still **not** device validation: it compiles and packages, it does not run on a
physical device. Narration on a real engine and the directive's device observations remain
**UNVERIFIED**.

**Not done, deliberately:** no merge, no draft→ready (Sonata's 9 drafts and FSN's 16 remain drafts),
no branch deleted, no force-push, no rebase, no deployment, no acceptance, no device claim. Nothing was
written to FSN or Arkadia source this pulse; the only other write is this ledger.

**Next legal action:** human review of #16 at `4537f9b`. Sonata's remaining recorded gaps are `1950`
(needs a real context model), S2 (model licensing) and S5 (unverified contract) — all human or
unowned. FSN and Arkadia remain blocked on the human decisions recorded in their pulse-16 rows.

---

### Pulse 18 — 2026-12-01T06:06Z– (fresh reconstruction; FSN's inherited BLOCKED verdict refuted by measurement)

**Selection: Family Safety Network — the oldest clock, and the blocking reason did not survive re-derivation.**

| Repository | Newest open-PR `updated_at` (portfolio-documentation PRs excluded) | Source |
|---|---|---|
| FSN | `2026-12-01T00:17:48Z` | #25 |
| Arkadia | `2026-12-01T04:13:24Z` | #696 (and #752, same minute) |
| Sonata | `2026-12-01T05:13:20Z` | #16 (pulse 17's own push) |

Arkadia's `2026-12-01T05:19:58Z` (#753, this ledger) is excluded by the standing convention: a
portfolio-documentation push is not engineering progress in the repository it lands in. Live counts
re-measured, not inherited: Arkadia **68** open PRs / **10** issues, Sonata **9** / **1**, FSN **16**
/ **11**. Base SHAs unchanged: Arkadia `2790f3f7`, Sonata `7c4e6a64`, FSN `18c72973`.

**The refuted verdict.** Pulses 13, 16 and 17 carried FSN as *"BLOCKED for implementation — all 11
open issues map to an open draft"*. That test is true and incomplete: it asks whether every **issue**
has an owner, not whether every **recorded residual** does. FSN #16's own record carries one:

> "The budget is charged **before** the authorization decision on these routes […] The four
> pre-existing read call sites charge *after* `require_membership`; aligning them is a separate
> bounded change and is not done here."

That is a recorded, unowned, agent-legal defect on the oldest-clock PR — the same shape pulse 17 used
to refute Sonata's BLOCKED verdict. Continuing the owner is the directive's first preference, so this
is a commit on #16's branch, not a seventeenth FSN draft.

**The recorded count was also wrong.** Measured at `main` @ `18c72973`, read call sites charging after
`require_membership` number **two** — `member_location` and `device_last_location`. The other two read
sites the record named (`list_members`, `list_sharing`) were *added* by #16 and already charge first.
The "four" was a miscount; corrected in the doc, the PR body and here.

**Work performed — one bounded F1/F2 repair.** Base `977d6f4b` (#16 head), branch
`fsn/route-rate-limit-coverage-01`, new head `4810482d7c00cd3fdc79b51eeece75a248bae51d`.

| Path | Change |
|---|---|
| `backend/app/routes.py` | both read routes charge `read` before the lookup and the authorization decision |
| `backend/tests/test_route_rate_limit_coverage.py` | ordering invariant derived from source at test time + its detector control + three behaviour tests |
| `documentation/security/RATE-LIMIT-COVERAGE.md` | count corrected, invariant recorded, measured results |

Why it is a defect and not a style preference: `require_membership` answers `404` for another family,
so a charge placed *after* it is never reached on a refusal. A caller holding a compromised token
could therefore enumerate family, member and device ids without spending any budget — the exact F2
risk ("a compromised token could enumerate or flood") the PR exists to close.

**Measured** (PostgreSQL 15 + PostGIS 3.3 in Docker, `alembic upgrade head`, `pytest tests/ -q -rEf`,
a clean database per measurement):

| Tree | Result |
|---|---|
| `main` @ `18c72973` (re-measured on a fresh `fsn_main` database) | **61 passed** |
| branch before this pulse (`977d6f4b`) | **74 passed** |
| branch now (`4810482d`) | **79 passed** |

`74 + 5 = 79`; the five are exactly the added nodes. `alembic check` → *No new upgrade operations
detected*; `app.openapi()` → 18 paths, 18 schemas (unchanged).

**Negative control** — source reverted (`backend/app/routes.py` only), tests kept, then restored
byte-identically: `5 failed, 13 passed`. The two probe tests fail with `assert 404 == 429` — the
refusal is returned and the budget is never charged. The ordering invariant and its detector control
also redden (the control edits the repaired source, so it cannot run on the reverted tree). The
thirteen that pass are the pre-existing twelve plus the refusal-code control, so the file is not
failing wholesale.

**CI on `4810482d`.** First read at 06:16Z: both `FSN CI` runs `in_progress`, recorded as **NOT CLAIMED**.
Re-read at 06:18Z: run `46588723684` (`pull_request`) and run `46588717718` (`push`) both
`completed/success`, all three jobs each (`Backend tests (PostgreSQL + PostGIS)`, `Android build`,
`Secret scan`). The pending reading is superseded, not restated.

**Not done, deliberately:** no merge, no draft→ready, no branch deleted, no force-push, no rebase, no
deployment, no acceptance, no device claim. Nothing was written to Arkadia or Sonata source this
pulse; the only other write is this ledger.

**Next legal action:** human review of FSN #16 at `4810482d`. Two FSN residuals stay **not** repaired
and are not agent-legal as written: `GET /v1/health` running `SELECT 1` and `SELECT PostGIS_Version()`
on every unauthenticated call (caching the version or splitting readiness changes probe semantics),
and F8's process-local limiter (store choice). Issue #30's schema choice, the F1 identity-provider
replacement, and Defects A/B remain human decisions.

**Lesson.** *"Every issue is owned"* is not *"no legal task remains"*. A repository's remaining work
also lives in the **"not covered" sections of its own open PRs**, and those are the cheapest legal
continuations because the owner, the base and the harness already exist. Re-deriving blocked-ness
means reading the owning PR's residual list, not only the issue queue — and re-counting any figure
that list asserts, because a miscount inside a "recorded, not repaired" note will be inherited as
fact by every later pulse that quotes it.

---

### Pulse 19 — 2026-12-01T07:06Z– (fresh reconstruction; the #696/#752 duplicate pair re-measured, not inherited)

**Selection: Arkadia — the oldest clock, re-measured.**

| Repository | Newest open-PR `updated_at` (portfolio-documentation PRs excluded) | Source |
|---|---|---|
| Arkadia | `2026-12-01T04:13:24Z` | #696 |
| Sonata | `2026-12-01T05:13:20Z` | #16 (pulse 17's own push) |
| FSN | `2026-12-01T06:13:12Z` | #16 (pulse 18's own push) |

Live counts re-measured, not inherited: Arkadia **68** open PRs, Sonata **9**, FSN **16**. Base SHAs
re-observed and unchanged: Arkadia `2790f3f7`, Sonata `7c4e6a64`, FSN `18c72973`. Default branches:
Arkadia `main`, Sonata `feature/sonata-tts-app`, FSN `main`.

**Task: re-derive the #696/#752 duplicate-repair pair that pulses 16 and 17 recorded but did not
re-measure.** Pulse 17 marked it *"inherited, not re-measured"*; pulse 16's verdict was *"choose one of
#696 / #752 (do not land both — the composed tree holds two gates and no guard objects)"*. Neither had
measured the composition.

**The defect is real and unowned on `main` `2790f3f7`:**

```
$ wc -l api/main.py                        -> 2597   (budget 2600, headroom 3)
$ provider-routing.yml pull_request.paths  -> no "api/main.py" entry
```

**Measured** (each tree a detached worktree; `PYTHONPATH=archive/legacy_python`):

| Measurement | Result |
|---|---|
| #696 (`0de1cf3a`) merged onto `main` `2790f3f7` | clean, **0** unmerged files |
| #752 (`832bab4d`) merged onto `main` `2790f3f7` | clean, **0** unmerged files |
| #696 + #752 composed, #752 into #696 | **0** unmerged files; both guards + `tests/architecture` **158 passed** |
| #696 + #752 composed, #696 into #752 | **0** unmerged files; **158 passed** (order-symmetric) |
| #696's guard on its own tree | **11 passed** |
| #752's guard on its own tree | **132 passed** |
| **#696's guard on #752's tree** (no `architecture-budget.yml`) | **10 passed** |
| **#752's guard on #696's tree** (provider-routing unchanged) | **1 failed** |
| #696 control: delete `architecture-budget.yml` | **1 failed** (`test_a_gate_selects_api_changes_and_executes_the_suite`) |
| #752 control: remove `api/main.py` from `paths` | **1 failed** (`test_architecture_budget_input_is_selected_by_the_gate_that_reads_it[provider-routing.yml]`) |

**The relationship is asymmetric, and both guards are sound.**

- #752 alone satisfies #696's invariant 2 ("some workflow both executes the suite and is selected by
  `api/main.py`"), because the widened `provider-routing.yml` *is* that workflow. The 11 -> 10 node drop
  is `test_a_mention_is_an_execution` parametrized over workflows that **exist**; a parametrization with
  no candidate is not a failure. So #696's dedicated workflow is **not necessary** to repair the defect
  as both PRs define it.
- #696 alone does **not** satisfy #752's invariant, which names the workflow that actually executes the
  architecture suite and requires it to select the file the budget assertion reads.
- Both guards bite on removal of their own repair, so neither is decoration.

**Cost, measured on the same tree:** `tests/architecture` alone **1.79s** (11 tests) versus the whole
suite **18.72s to collect alone** (2934 tests, 99 collection errors from absent app dependencies) before
a single test runs. #696 is therefore a *fast dedicated gate*, not a duplicate of #752's coverage.

**Supersedes pulse 16's guidance.** Pulse 16's "do not land both" rested on an unmeasured premise that
composing them is harmful. Measured, the composition is clean in either order and both guards pass; the
duplication is two gates over one suite, which is a **cost** (the architecture suite runs twice on an
`api/main.py` change) rather than a defect. Revised recommendation, advisory only: **#752 closes the
invariant; #696 is justified independently as the fast gate.** The choice is the human's.

**Recorded on the owning PRs** (evidence comments, no state change): #696 `issuecomment-7303755061`,
#752 `issuecomment-7303757255`.

**Not done, deliberately:** no merge, no draft→ready, no PR closure, no branch deletion, no force-push,
no rebase, no deployment, no acceptance. No source file was written this pulse; the only writes are the
two comments and this ledger.

**Next legal action:** human choice between the measured options — merge #752 (sufficient), and keep or
close #696 on its own merit. #755 remains the first merge in the #755→#754 order; #686 needs only human
review at `d3a15c06`. The four authority-bound conflicting pairs and draft→ready for 68 drafts remain
human decisions.

**Clock note — this pulse's own writes moved Arkadia's `updated_at`.** Posting the two evidence
comments advanced `#696` and `#752` `updated_at` to ~`2026-12-01T07:2xZ`, so the next pulse will read
Arkadia as the *most recently* progressed repository unless it excludes a pulse's own commentary. The
`last_verified_progress` recorded above (`04:13:24Z`) is the last **engineering** push, not the comment.
This is the same self-reading trap already recorded for `pushed_at` (pulse 02/03): a comment is not
progress, and the fairness clock must be measured from engineering writes.

**Lesson.** *"Duplicate"* is a claim about coverage, and it can be measured in both directions. Running
each PR's guard against the *other* PR's tree turns an inherited "choose one, do not land both" into a
measured asymmetry: one repair implies the other's invariant, the other does not imply its own, and the
redundant one still carries an independent cost argument. Re-measuring an inherited duplicate verdict is
cheap; inheriting it is what lets a queue carry two PRs whose relationship nobody can state.

### Pulse 20 — 2026-12-01T09:06Z– (fresh reconstruction; the closure question decided for all 68 drafts by content, not by narrative)

**Selection: Arkadia — the oldest clock, re-measured from head commits, not `updated_at`.**

A head-commit date cannot be moved by a comment, so it is the strongest available fairness clock. Measured
from `refs/pull/*/head` committer dates across all three repositories:

| Repository | Newest open-PR head commit (portfolio-documentation PRs excluded) | Source |
|---|---|---|
| **Arkadia** | **2026-12-01T02:11:05Z** | #686 |
| Sonata | 2026-12-01T05:12:58Z | #16 (pulse 17's own push) |
| FSN | 2026-12-01T06:12:50Z | #16 (pulse 18's own push) |

Excluded as portfolio documentation: Arkadia #753 (`07:13:11Z`, this ledger) and Sonata #17 (`08:25:51Z`,
`docs/queue-composition-8-drafts-01`). Base SHAs re-observed and unchanged: Arkadia `2790f3f7`
(2026-11-30T18:14:33Z), Sonata `7c4e6a64` (2026-11-26T17:52:36Z), FSN `18c72973` (2026-11-26T08:22:34Z).
Live counts re-measured: Arkadia **68**, Sonata **9**, FSN **16** open PRs; every one a draft.

**Arkadia has no unowned code defect, measured rather than inherited.**

| Guard | Result on `main` `2790f3f7` |
|---|---|
| `tests/test_m02a_ci_gate_integrity.py` (CP10 completeness over `git ls-files`) | **76 passed** |
| `tests/architecture` (incl. `test_api_main_line_count_within_budget`) | **11 passed** |
| `api/main.py` | **2597** lines (budget 2600) |

The full suite on this tree reports 146 failed / 2720 passed / 23 skipped / 145 errors, and the red set is
**environmental**: `tests/test_economic_seam_engine.py` fails on `ModuleNotFoundError: No module named
'requests'`, and the `test_console_endpoint_registry_contract.py` cluster imports the FastAPI app. This is
the recorded dependency-delta class, not repository debt; it is not comparable to a CI count.

**Task: decide the closure question for the whole queue by content, at the current base.**

Issue #732 asks for "decision classification … with evidence … explicit unknowns", and the cheapest form of
queue reduction is closing a draft whose work already landed by another route. Pulse 03 recorded *"PR content
fully present in `main`: 0"* at `8f746f9e` without naming its method. This pulse executed the owning
instrument — `scripts/pr_integration_oracle.py` (PR #750), which compares each changed path's head blob sha
against the blob at the base head — on the live queue:

```
$ cd <worktree at refs/pull/750/head>
$ python scripts/pr_integration_oracle.py
68 open PRs  |  CONTRIBUTES=68
$ python scripts/pr_integration_oracle.py --json
base_rev 2790f3f7cee4  rows 68  verdicts Counter({'CONTRIBUTES': 68})
```

**Zero of the 68 open drafts is `INTEGRATED` or `PARTIAL` at `main` `2790f3f7`.** Closure-by-supersession is
therefore *not* available for any of them on this evidence: the human's remaining path is review and merge,
not closure. This is a measurement about an instant and a base — a later merge or a new PR invalidates it.

**Base staleness, measured across the same 68** (`git rev-list --count <merge-base>..origin/main`):

| Commits behind `main` | PRs |
|---|---|
| 0 (at `main`) | 1 |
| 1–5 | 7 |
| 6–25 | 60 (maximum observed: **11**, at base `034d8879`) |
| 26–100 / >100 | 0 / 0 |
| unresolvable | 0 |

No draft is stale enough that its `mergeable` field is meaningless, and no head was unresolvable — so the
`mergeable=true` readings in this ledger remain interpretable. The queue's problem is review throughput, not
divergence.

**A correction to this pulse's own first reading, kept visible.** `scripts/open_pr_inventory.py` exists on
`main` (blob `f0d0d14e`, landed in `7a675645`, PR #386) and #694's head carries a **different** blob
(`ccf1094e`). The first reading of that difference as "#694 has already landed" was wrong, and
`git diff pr/694:… origin/main:…` shows why: the direction is `-108` lines *from #694 to main*, i.e. **#694
adds** the `--conflicts` merge-tree composition capability to a script that predates it. A differing blob is
a difference, not a verdict; only the direction of the diff decides which side is newer. #694 is
`CONTRIBUTES`, consistent with the oracle.

**The recon cluster, measured for overlap rather than assumed to be a swarm.** Issue #732 requires reuse of
existing detectors "rather than adding another disconnected detector". Four recon PRs are open and **none is
stacked on another** (`git merge-base --is-ancestor` → false for #694 against #733/#736/#750; bases
`bb19aabd` / `fd0a4fdc` / `fd0a4fdc` / `8f746f9e`):

| PR | Adds | Composes the shared inventory? |
|---|---|---|
| #694 | `--conflicts` matrix on `scripts/open_pr_inventory.py` (already on `main`) | is the shared module |
| #733 | `scripts/pr_batch_reconcile.py` (439 lines) | **no** — re-implements `_token`/`_get`/`inventory` |
| #736 | `scripts/pr_wave_dry_run.py` (317 lines) | **no** — re-implements `_token`/`_get`/`open_pulls` |
| #750 | `scripts/pr_integration_oracle.py` (319 lines) | **no** — re-implements `_token`/`_get`/`list_open_prs` |

Each answers a *different* question (can it land / do they compose / has it landed / what does it depend on),
so this is not duplicate work — but three of the four carry their own copy of the GitHub fetch plumbing
instead of importing the module that already exists on `main`. That is a **composition** defect against
#732's own constraint, and it is the one agent-legal repair the cluster offers. It was **not** performed:
repairing it means editing three separate open drafts, which is the scope expansion the directive forbids in
a single pulse. Recorded as a separate bounded proposal for the owner.

**Not done, deliberately:** no merge, no draft→ready, no PR closure, no branch deletion, no force-push, no
rebase, no deployment, no acceptance, no new PR. No source file was written this pulse.

**Next legal action:** the queue is human-gated on review, with closure ruled out for all 68 by measurement.
The measured ordering recommendation stands unchanged: **#755 first, then #754**; #752 closes the
architecture-budget selection invariant and #696 is justified independently as the fast gate (pulse 19);
#686 needs only human review at `d3a15c06`. Draft→ready for 68 drafts and merge execution (GOV-04) remain
the human's.

**Lesson.** *"Has this already landed?"* is a question about **content at a base**, and it is answerable in
one command — so it should never be answered by narrative, by a PR title, or by a blob that merely *differs*.
The queue carried 68 drafts whose closure status nobody had measured at the current base; the instrument to
measure it has been open as a draft since 2026-11-28. Run the instrument before recommending a closure, and
read the diff's **direction** before calling a differing blob "already landed".

### Pulse 21 — 2026-12-01T10:06Z– (fresh reconstruction; Arkadia's "no unowned defect" verdict refuted from the queue's own recorded residuals)

**Selection: Arkadia — the oldest clock, re-measured from head commits, and it held a legal, unowned defect.**

| Repository | Newest open-PR head commit (portfolio-documentation PRs excluded) | Source |
|---|---|---|
| **Arkadia** | **2026-12-01T02:11:05Z** | #686 |
| Sonata | 2026-12-01T05:12:58Z | #16 (pulse 17's own push) |
| FSN | 2026-12-01T06:12:50Z | #16 (pulse 18's own push) |

Excluded as portfolio documentation: Arkadia #753 (`09:18:28Z`, this ledger) and Sonata #17
(`08:25:51Z`, `docs/queue-composition-8-drafts-01`). Base SHAs re-observed and unchanged:
Arkadia `2790f3f7` (2026-11-30T18:14:33Z), Sonata `7c4e6a64` (2026-11-26T17:52:36Z), FSN
`18c72973` (2026-11-26T08:22:34Z). Live counts re-measured: Arkadia **68** open PRs / **10**
issues, Sonata **9** / **1**, FSN **16** / **11**.

**Pulse 20's "Arkadia has no unowned code defect" is corrected.** That verdict was measured on
three guards (`m02a`, `tests/architecture`, the `api/main.py` budget) and is true of them; it is
not a statement about the queue. All **68** PR bodies were read for observations their own
authors recorded and declined, and each was then mapped to an owner **by file**:

| Recorded by | Residual | Owner, by file |
|---|---|---|
| #693 | `GET /api/codex/github-tree` → 502, upstream error echoed to anonymous callers | **#701** (`api/main.py` + the corpus reader) |
| #714 | `research/oversoul_prism_144/test_substrate.py` calls an unimported `transform_node` | **#720** (the file is in its diff) |
| #685 | `data/engineering_lab/agent_events.jsonl` stageable | **#688** (`.gitignore` + the hygiene guard) |
| #713 | five further detector offenders | **#712** (`api/lab_routes.py`), **#718** (`api/economic_seam_routes.py`), **#745** (`api/plan_routes.py`) |
| #734 | `check_ui()` skips a missing UI path | **#734** (same file, recorded as its own bounded decision) |
| #731 | `GET /api/dashboard/loops` secret-in-URL | human — API-shape change in `api/main.py`, which four PRs already touch |

One residual was **unowned**, and it is a credential-exposure hazard rather than a cosmetic one.

**Work performed — one bounded security-hygiene repair (new PR; no open PR owned it).**

`data/` holds a family of credential-bearing runtime stores. `.gitignore` admitted **two** of the
three API key stores and omitted three siblings, measured on `main` `2790f3f7`:

| path | `git check-ignore` | writer |
|---|---|---|
| `data/tts_keys.json` | **NOT-IGNORED** | `api/tts_key_manager.py:26` — TTS/ElevenLabs keys |
| `data/source_connections.json` | **NOT-IGNORED** | `api/source_connections.py:24` — declared fields include `token` |
| `data/google_workspace_connections.json` | **NOT-IGNORED** | `api/google_workspace_store.py:8` — encrypted per-user tokens |
| `data/api_keys.json` / `data/provider_keys.json` | IGNORED | — |

`git ls-files` → **0** for all three, so nothing is committed; the defect is that a `git add -A`
would have been — the class already recorded for `data/solspire_projects.db*` (a 357 KB journal
reached `0bb4a18`), `data/economic_seams.db*` and `data/engineering_lab/`. It is an **incomplete
inventory**, not a deliberate exclusion: `docs/control-plane/evidence/gate02-07-pr94-95-composability/EVIDENCE.md:159`
already groups `api_keys.json`, `provider_keys.json` and `tts_keys.json` as one family.

Draft **#756** (`gate-hygiene/credential-store-ignore-family-01`, head `5a57c0d6`, 3 files,
**+198 / −0**): the three rules in the existing credential block, and ten pins in
`tests/test_repo_hygiene_gitignore.py` — ignored / not tracked / **each pin bound to the module
attribute that writes the file** / a scope control that keeps `data/transmissions.json` (tracked
canonical content) un-ignored.

Measured: hygiene guard **16 → 26 passed**; `git check-ignore` **IGNORED** on all three;
`git ls-files` **0**; CP10 `--judge` on the changed paths **PASS** (exit 0);
`tests/architecture` **11 passed**.

**Live negative control on the real `.gitignore`** — the three rules deleted from the working
tree: `3 failed, 23 passed`, and the three red nodes are exactly
`test_credential_store_is_never_stageable[…]`. Restored byte-identically (`sha256 874d8785…`) →
**26 passed**. The not-tracked, producer-bound and scope-control nodes stay green, which is the
correct discrimination: removing a rule changes stageability, not the writer or the blast radius.

**Composition measured, not assumed.** #688 edits the same two files (it inserts
`data/engineering_lab/` immediately above the credential block). `git merge-tree --write-tree` →
exit **0**; a real `git merge` in a detached worktree → **0** unmerged files; the composed tree
runs `pytest tests/test_repo_hygiene_gitignore.py tests/test_m02a_ci_gate_integrity.py -q` →
**97 passed**. Recommended order: #688 first, then #756.

**Not done, deliberately:** no merge, no draft→ready, no branch deleted, no force-push, no rebase,
no deployment, no acceptance, no device claim. No product code, workflow, governance record or
deployment configuration was touched. No credential value was read, printed or stored.

**Next legal action:** human review of #756 (after #688, which owns the neighbouring block).
Arkadia's remaining queue work is unchanged and human: the four authority-bound conflicting pairs,
draft→ready for the 68 drafts, and merge execution under GOV-04.

**Lesson.** *"No unowned defect"* is a claim about a **scan**, and its scope must be named. Pulse 20
measured three guards and reported a repository-level verdict; the residuals were sitting in the
bodies of the same 68 PRs. Reading a queue's own "recorded, not repaired" notes is cheap, and
mapping each note to an owner **by file** is what distinguishes a genuine unowned defect from one a
sibling draft already carries — three of the six candidates here would have been duplicates had the
ownership check been skipped.

### R1 / R2 / R3 — superseding fields (pulse 21)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T10:07Z; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Last verified progress | 2026-12-01T10:16:42Z — #756 head `5a57c0d6` (this pulse's repair). Supersedes pulse 20's `02:11:05Z` (#686) |
| Arkadia | Last execution | 2026-12-01T10:06Z– (pulse 21: three repositories reconstructed; all 68 Arkadia PR bodies scanned for recorded-unrepaired residuals and mapped to owners by file; one unowned credential-store ignore gap repaired) |
| Arkadia | Active task ID | `arkadia/credential-store-ignore-family-21` (pulse 21) — `arkadia/duplicate-repair-pair-696-752-19` (pulse 19) stays recorded |
| Arkadia | Active branch | `gate-hygiene/credential-store-ignore-family-01` (#756); `docs/portfolio-weaver-ledger-01` (#753) carries this ledger |
| Arkadia | Active PR | #756 (draft) https://github.com/Arkadia-Oversoul-Prism/Arkadia/pull/756 |
| Arkadia | Latest tested SHA | #756 head `5a57c0d6` — hygiene guard **26 passed**, CP10 `--judge` **PASS**, architecture **11 passed**, composed with #688 **97 passed**; live negative control reddens exactly the three family members |
| Arkadia | Open PR inventory | **68** at pulse start (re-measured 2026-12-01T10:07Z); **69** after #756 was opened by this pulse. All drafts |
| Arkadia | Blockers | unchanged: the four authority-bound conflicting pairs (#681/#687, #689/#728, #684/#747, #702/#752); draft→ready for the queue |
| Arkadia | Required human decisions | the four pair resolutions; draft→ready; merge execution (GOV-04). #756 is new and needs review |
| Arkadia | Next legal action | human review of #688 then #756; the four pair resolutions; draft→ready + human merge. #755 first, then #754; #686 needs only human review at `d3a15c06` |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T10:07Z on `feature/sonata-tts-app`; unchanged since 2026-11-26) |
| Sonata | Status | **not selected this pulse.** 9 open drafts, 1 open issue (#1, the mission). Pulse 17's #16 repair (`4537f9b`) is the newest Sonata progress and was not re-measured here |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T10:07Z; unchanged since 2026-11-26) |
| FSN | Status | **not selected this pulse.** 16 open drafts, 11 open issues. Pulse 18's #16 repair (`4810482d`) is the newest FSN progress and was not re-measured here |
| FSN | Next legal action | human review of FSN #16 at `4810482d`; then #25 / #21 in either order |

**Not re-measured this pulse, and not presented as this pulse's observation:** the 21-pair
contention graph, the four conflicting pairs, the composed `api/main.py` budget (2589/2600), the
`lane_state.py` `unassigned_open_prs` finding, the #696/#752 duplicate-pair measurement, and pulses
17/18's Sonata/FSN CI results. They were measured at the same base SHAs, which have not moved.

---

## R1 — Arkadia

| Field | Value |
|---|---|
| Repository | `Arkadia-Oversoul-Prism/Arkadia` |
| Canonical branch | `main` |
| Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (observed 2026-11-30T19:07Z). Supersedes `8f746f9eab6df51733f6d43c8bab26af63eb6471`, which this row carried from 11:07Z: a human merged **#680** at 18:14:33Z and `main` moved to `2790f3f7` (that commit is the merge commit) |
| Active trajectory | Residual recovery / governed engineering / PR reconciliation |
| Current phase | Residuals revalidated as landed (pulse 03); open-PR reconciliation measured |
| Last verified progress | 2026-11-30T16:57:10Z (#754, `feat/mie-android` — opened 16:54:43Z, after pulse 08 closed). Supersedes the 08:21:14Z (#744) reading recorded by pulse 03 |
| Last execution | 2026-11-30T17:07Z–17:35Z (pulse 09: CP10 omission measured on #754's tree, repaired in #755, composed and controlled) |
| Active task ID | `arkadia/cp10-mie-android-surface-01` (pulse 09) — `arkadia/open-pr-reconciliation-measurement-03` (pulse 03) stays recorded |
| Active branch | `gate-hygiene/cp10-mie-android-surface-01` (#755); `docs/portfolio-weaver-ledger-01` carries this ledger only |
| Active PR | #755 (draft) https://github.com/Arkadia-Oversoul-Prism/Arkadia/pull/755 — ledger PR #753 also open |
| Latest tested SHA | `8f746f9e` (`main`) + composed artefacts (see pulse 03); ledger branch docs-only |
| CI state | head `584e7c45` (pulse 07): **6/6 check-runs success** at 15:31Z — `Full-history secret scan`, `provider-forensics`, `beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence`, `native-arkadia-golden-workflow`. Historical, superseded as the current head: head `a8401f15`:
| Open PR inventory | **68** open PRs, **all drafts** (observed 2026-11-30T19:07Z). Pulse 10 recorded **69** at 18:10Z; the delta is **#680 merging** at 18:14:33Z, not a miscount — verified `pulls/680` → `merged: true`, merge commit `2790f3f7`. Earlier readings: **68** at 17:07Z (pulse 09), **67** at 11:07Z (pulse 03). Pulse 09's 68 was stale by one: #755 was created at 17:12:21Z, five minutes after that count. Pulse 03's composition measurement (0 already-landed, 16 contended paths, 18 pairs = 14 clean / 4 conflict) was not re-derived this pulse |
| Open issues | **10** open issues (2026-11-30T11:07Z): #748, #732, #590, #453, #402, #345, #269, #209, #77, #7. `GET /issues?state=open` returns 77 = 67 PRs + 10 issues; the issue-only count is 10 |
| Blockers | 67 drafts awaiting owner draft→ready and human merge; 4 pairs need a merge-order decision; Sonata/FSN unaffected this pulse |
| Required human decisions | merge order for the 4 conflicting pairs; draft→ready conversion for 67 PRs; merge execution (GOV-04) |
| Next legal action | pulse 09 changed this: #755 repairs the CP10 omission that #754 introduced, so Arkadia now holds a concrete, reviewed-ready unit. Human review of #755; if accepted, merge **#755 first, then #754**. The 4 conflicting pairs still need an owner ordering decision and the 68 drafts need draft→ready + human merge. Pulse 05's finding that no *other* unowned defect exists among the drafts was not re-derived this pulse |

**Residual workstreams — revalidated 2026-11-30T11:07Z, none missing:**
- R482 history-depth test coverage — `tests/test_history_depth_ci_wiring.py`
  **17 passed**.
- R572 shallow-clone detection — `clone_is_shallow` present in both
  `scripts/lane_state.py` and `scripts/baseline_preflight.py` with callers;
  `tests/test_baseline_preflight.py` **16 passed**,
  `tests/test_lane_instruction_doc_currency.py` **66 passed**.
- R499 `merged_acceptance_pending` — vocabulary present and guarded
  (**17 / 14 / 6 passed**); the *acceptance-authority* interpretation remains a
  human decision, so no implementation was attempted.

**Governance in force:** ADR-016 single canonical deployment (Render origin);
GOV-04 bounded merge delegation (designated operator, fail-closed); CP10
mutation boundary admits `docs/control-plane/portfolio/…` (verified
`--judge` exit 0 at `8f746f9e`).

---

### R1 — superseding fields (pulse 13)

| Field | Value |
|---|---|
| Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T01:10Z; unchanged since 2026-11-30T18:14:33Z) |
| Last verified progress | 2026-11-30T18:14:33Z (`main` advanced by the human merge of #680). No agent progress since; #755 (17:19:26Z) is the newest open head |
| Last execution | 2026-12-01T01:06Z– (pulse 13: 68/68 drafts tested against `main`, full queue composed, composed tree gated) |
| Active task ID | `arkadia/open-pr-queue-composition-01` (pulse 13) — `arkadia/cp10-mie-android-surface-01` (pulse 09) stays recorded |
| Latest tested SHA | composed tree of 63 clean merges on `main` `2790f3f7` (artefact, not a branch): architecture **11 passed**, governance guards **229 passed**, CP10 **PASS**, `py_compile` OK, `api/main.py` **2589** |
| Open PR inventory | **68** open drafts (re-measured 2026-12-01T01:10Z). **67 merge cleanly onto `main` individually; #686 does not** |
| Blockers | #686 stale base (`fd0a4fdc`, 8 behind, `mergeable: false`/`dirty`, conflicts on `AGENTS.md`); four sibling pairs conflict in **both** orders; 68 drafts await owner draft→ready + human merge |
| Required human decisions | per-pair content resolution for (#681,#687), (#689,#728), (#684,#747), (#702,#752); #686 rebase or `main` merge; draft→ready for the queue; merge execution (GOV-04) |
| Next legal action | #686 owner-side rebase; then the four content resolutions; then draft→ready + human merge for the remaining 63. No agent merge, rebase (force-push), or draft→ready |

**Residual workstreams — unchanged from pulse 03, not re-derived this pulse:** R482 / R572 /
R499 were revalidated by execution at pulse 03 (136 passed, 0 failed); nothing was
reimplemented.

### R1 — superseding fields (pulse 14)

| Field | Value |
|---|---|
| Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T02:08Z; unchanged since 2026-11-30T18:14:33Z) |
| Last verified progress | 2026-11-30T18:14:33Z (`main` advanced by the human merge of #680). No new Arkadia PR since #755 (2026-11-30T17:19:26Z); pulse 14 produced a **commit on an existing branch** (#686 → `d3a15c06`), not a new PR |
| Last execution | 2026-12-01T02:06Z–02:50Z (pulse 14: #686's stale base resolved, two-directional proof, audit + 4 gate suites, CI polled to 16/16) |
| Active task ID | `arkadia/pr686-stale-base-resolution-01` (pulse 14) — `arkadia/open-pr-queue-composition-01` (pulse 13) stays recorded |
| Active branch | `security/weaver-recon-remote-userinfo-redaction-01` (#686, head `d3a15c06`); `docs/portfolio-weaver-ledger-01` carries this ledger only |
| Active PR | #686 (draft) https://github.com/Arkadia-Oversoul-Prism/Arkadia/pull/686 — ledger PR #753 also open |
| Latest tested SHA | #686 head `d3a15c06` — redaction **18 passed**, adjudication **21 passed/2 skipped**, architecture **11 passed**, CP10 **PASS**, audit `alterations=0`, `py_compile` OK; CI **16/16 `completed/success`** |
| CI state | #686 `d3a15c06`: **16/16 check-runs `completed/success`** (2026-12-01T02:47Z), including `lab-security-contract`, `validate`, `test`, `boot-syntax`, `provider-routing`, `Full-history secret scan` |
| Open PR inventory | **68** open PRs, **all drafts** (re-measured 2026-12-01T02:08Z). **All 68 are now individually mergeable onto `main`** — #686 was the sole exception and is repaired |
| Open issues | **10** open issues (unchanged): #748, #732, #590, #453, #402, #345, #269, #209, #77, #7 |
| Blockers | four sibling pairs need **content** resolution (#681/#687, #689/#728, #684/#747, #702/#752 — ordering cannot resolve them, measured at pulse 13); 68 drafts await owner draft→ready + human merge |
| Required human decisions | per-pair content resolution for those four; draft→ready for the queue; merge execution (GOV-04) |
| Next legal action | the four content resolutions by their owners; then draft→ready + human merge. #686 now only needs human review at `d3a15c06`. No agent merge, force-push, or draft→ready |
### R1 / R2 / R3 — superseding fields (pulse 15)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T03:07Z; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Last verified progress | 2026-11-30T18:14:33Z (human merge of #680). No new Arkadia PR and no new commit on any Arkadia branch this pulse — the only write is this ledger |
| Arkadia | Last execution | 2026-12-01T03:06Z– (pulse 15: full reconstruction of three repositories, supersession + contention + budget re-derived at the current base) |
| Arkadia | Active task ID | `arkadia/open-pr-reconciliation-measurement-15` (pulse 15, reconciliation only) — `arkadia/pr686-stale-base-resolution-01` (pulse 14) stays recorded |
| Arkadia | Active branch | `docs/portfolio-weaver-ledger-01` (#753) only; no implementation branch was opened this pulse |
| Arkadia | Latest tested SHA | `main` `2790f3f7` — 68 heads diffed (0 superseded), 21 pairs composed (14 clean / 4 conflict), `api/main.py` composed **2589/2600**, `lane_state.py --check` exit **0** |
| Arkadia | Open PR inventory | **68**, all drafts (re-measured 2026-12-01T03:07Z). Contended paths **16**, pairs **21** — the pair count grew from 18 at `8f746f9e` while the conflict set stayed the same four |
| Arkadia | Blockers | the four pairs are blocked on **authority** (force-push or consolidation), not on a missing content decision — see pulse 15 §3; 68 drafts await owner draft→ready + human merge |
| Arkadia | Next legal action | an authority that may force-push/consolidate resolves a pair, or an owner edits one side; then draft→ready + human merge. #686 needs only human review at `d3a15c06`; #755 first, then #754 |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T03:07Z; unchanged since 2026-11-26) |
| Sonata | Status | **BLOCKED for implementation**, re-derived: 9 open drafts, 1 open issue (#1, the mission); S2 licensing and S5's contract are human decisions. No Sonata write this pulse |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T03:07Z; unchanged since 2026-11-26) |
| FSN | Status | **BLOCKED for implementation**, re-derived from the 11 issues against the 16 open drafts; the four recorded human decisions are unchanged. No FSN write this pulse |
| FSN | Next legal action | human review of #25 at `57651e2`; merge order #25 and #21 either order, then #16, then #15 |

**New finding this pulse (recorded, not repaired):** `main`'s `lane-state.json` lists **merged** #669
as an open draft in `unassigned_open_prs`, and `lane_state.py --check` cannot see it because the field
is judged nowhere. The file is owned by #684 and #747, so a third edit was not made.

---

### R1 / R2 / R3 — superseding fields (pulse 16)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T04:07Z; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Last verified progress | 2026-12-01T02:23:19Z (#686, pulse 14's repair). Supersedes pulse 15's `18:14:33Z`, which was the #680 merge and omitted the newer #686 write |
| Arkadia | Last execution | 2026-12-01T04:06Z– (pulse 16: fairness clocks corrected, Sonata's `2000 people` item corroborated at source, duplicate-repair detection across the open queue) |
| Arkadia | Active task ID | `arkadia/open-pr-reconciliation-duplicate-repair-16` (pulse 16, reconciliation only) — `arkadia/open-pr-reconciliation-measurement-15` stays recorded |
| Arkadia | Active branch | `docs/portfolio-weaver-ledger-01` (#753) only; no implementation branch opened this pulse |
| Arkadia | Latest tested SHA | `main` `2790f3f7` (`tests/architecture` **11 passed**) and composed `5b73e5ea` (#752+#696, **158 passed**) |
| Arkadia | Open PR inventory | **68**, all drafts (re-measured 2026-12-01T04:07Z). New this pulse: **#696 and #752 are a duplicate-repair pair** for the `api/main.py` budget enforcement gap |
| Arkadia | Blockers | the four recorded conflicting pairs (authority-bound), plus the new #696/#752 gate-design choice; 68 drafts await owner draft→ready and human merge |
| Arkadia | Required human decisions | choose **one** of #696 / #752 (do not land both — the composed tree holds two gates and no guard objects); the four pair resolutions; draft→ready for the queue; merge execution (GOV-04) |
| Arkadia | Next legal action | owner picks the #696 or #752 design, then draft→ready + human merge; #755 remains the first merge in the #755→#754 order; #686 needs only human review at `d3a15c06` |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T04:12Z on default branch `feature/sonata-tts-app`; unchanged since 2026-11-26) |
| Sonata | Status | **BLOCKED**, re-derived: 9 open drafts, 1 open issue (#1, the mission). The `2000 people` defect is now **source-corroborated** at `TextNormalizer.kt:372` (context-free year regex) rather than merely inherited from #16's note; the file is owned by #15/#16 |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T04:12Z; unchanged since 2026-11-26) |
| FSN | Status | **BLOCKED**, re-derived by enumerating all 11 issues against the 16 open drafts (every issue referenced by ≥1 draft); four recorded human decisions unchanged |
| FSN | Next legal action | human review of #25 at `57651e2`; merge order #25 and #21 either order, then #16, then #15 |

### R1 / R2 / R3 — superseding fields (pulse 17)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T05:07Z; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Last verified progress | 2026-12-01T04:13:22Z (#752). No Arkadia source written this pulse — the only Arkadia write is this ledger |
| Arkadia | Last execution | 2026-12-01T05:06Z– (pulse 17: three repositories reconstructed, fairness clocks re-measured, Sonata selected) |
| Arkadia | Active task ID | `arkadia/open-pr-reconciliation-pulse-17` (pulse 17, reconciliation only) — `arkadia/open-pr-reconciliation-duplicate-repair-16` stays recorded |
| Arkadia | Open PR inventory | **68**, all drafts (re-measured 2026-12-01T05:07Z); **10** open issues. Pulse 16's duplicate-repair finding (#696 / #752) is **not** re-measured this pulse — it is inherited and marked as such |
| Arkadia | Blockers | unchanged: four authority-bound conflicting pairs; the #696/#752 gate-design choice; 68 drafts awaiting owner draft→ready + human merge |
| Arkadia | Next legal action | owner picks the #696 or #752 design; the four pair resolutions; draft→ready + human merge (GOV-04). #755 first, then #754; #686 needs only human review at `d3a15c06` |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T05:07Z on default branch `feature/sonata-tts-app`; unchanged since 2026-11-26) |
| Sonata | Last verified progress | **2026-12-01T05:16Z** — #16 head advanced `35d957f` → `4537f9b` by this pulse's repair. Supersedes `2026-11-30T18:18:12Z` |
| Sonata | Active task ID | `sonata/double-zero-year-is-thousands-01` (pulse 17) — `sonata/quantity-is-not-a-year-01` (pulse 10) stays recorded |
| Sonata | Active PR | #16 (draft) https://github.com/Arkadia-Oversoul-Prism/sonata/pull/16 — head `4537f9b`, body updated with the continuation and its stale "Not covered" bullet superseded |
| Sonata | Latest tested SHA | #16 head `4537f9b` — `ci/run-ci.sh --check` **452 tests, job1 0, job2 0**; negative control 3 failures on exactly the corrected nodes |
| Sonata | CI state | `4537f9b` at 05:24Z: **5/5 check-runs `completed/success`** (`JVM verification`, `Instrumented tests (API 34 emulator)` ×2, `Build Release APK` ×2) and **3/3 runs `completed/success`** (`Build Sonata APK` ×2, `Sonata CI`). Physical-device narration remains **UNVERIFIED** |
| Sonata | Status | **not blocked for this item** — pulse 16's BLOCKED verdict refuted at source (see pulse 17). Remaining: `1950` (needs a context model), S2 licensing (human), S5 contract (unverified) |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T05:07Z; unchanged since 2026-11-26) |
| FSN | Status | **BLOCKED**, re-derived: 16 open drafts, 11 open issues. The four recorded human decisions are unchanged. No FSN write this pulse |
| FSN | Next legal action | human review of #25 at `57651e2`; merge order #25 and #21 either order, then #16, then #15 |

**Correction of record:** pulse 16's Sonata row read *"`2000 people` … the file is owned by #15/#16"* and
drew BLOCKED from it. Ownership was not the obstacle — continuing #16 is the preferred shape — and the
decidability claim was wrong. Both are corrected here rather than reconciled.

**Inherited, not re-measured this pulse:** Arkadia's 21-pair contention graph, the four conflicting pairs,
the `api/main.py` composed budget (2589), and the #696/#752 duplication. Pulse 15/16 measured them at the
same base SHA `2790f3f7`, which has not moved, but this pulse did not re-execute them and does not present
them as its own observation.

---

### R1 / R2 / R3 — superseding fields (pulse 19)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T07:06Z; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Last verified progress | 2026-12-01T04:13:24Z (#696). No Arkadia source written this pulse — the only writes are two PR comments and this ledger |
| Arkadia | Last execution | 2026-12-01T07:06Z– (pulse 19: three repositories reconstructed, fairness clocks re-measured, the #696/#752 duplicate pair re-measured instead of inherited) |
| Arkadia | Active task ID | `arkadia/duplicate-repair-pair-696-752-19` (pulse 19, reconciliation only) — `arkadia/open-pr-reconciliation-pulse-17` stays recorded |
| Arkadia | Active branch | `docs/portfolio-weaver-ledger-01` (#753) only; no implementation branch opened this pulse |
| Arkadia | Latest tested SHA | `main` `2790f3f7` (`tests/architecture` **11 passed**, 1.79s) plus four detached compositions: #696 alone, #752 alone, #752→#696, #696→#752 (both compositions **158 passed**) |
| Arkadia | Open PR inventory | **68**, all drafts (re-measured 2026-12-01T07:06Z); **10** open issues. **#696 and #752 re-measured, not inherited**: both merge cleanly onto `main`, both compose cleanly in either order, and the relationship is asymmetric |
| Arkadia | Blockers | the four authority-bound conflicting pairs; draft→ready for 68 drafts. **The #696/#752 gate-design choice is no longer a blocker** — it is now a measured, presented choice |
| Arkadia | Required human decisions | **merge #752 (sufficient for the invariant) and keep or close #696 on its own merit as the fast gate** — supersedes pulse 16's "choose one, do not land both"; the four pair resolutions; draft→ready for the queue; merge execution (GOV-04) |
| Arkadia | Next legal action | human choice between the measured #696/#752 options; then draft→ready + human merge. #755 first, then #754; #686 needs only human review at `d3a15c06` |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T07:06Z on default branch `feature/sonata-tts-app`; unchanged since 2026-11-26) |
| Sonata | Status | **not selected this pulse.** 9 open drafts, 1 open issue (#1, the mission). Pulse 17's repair to #16 (`4537f9b`) is the newest Sonata progress and was not re-measured here |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T07:06Z; unchanged since 2026-11-26) |
| FSN | Status | **not selected this pulse.** 16 open drafts, 11 open issues. Pulse 18's repair to #16 (`4810482d`) is the newest FSN progress and was not re-measured here |
| FSN | Next legal action | human review of FSN #16 at `4810482d`; then #25 / #21 in either order |

**Not re-measured this pulse, and not presented as this pulse's observation:** the 21-pair contention
graph, the four conflicting pairs, the composed `api/main.py` budget (2589/2600), the `lane_state.py`
`unassigned_open_prs` finding, and pulse 18's FSN `4810482d` CI result. They were measured at the same
base SHAs, which have not moved, but only the #696/#752 pair was re-executed here.

### R1 — superseding fields (pulse 20)

| Repo | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T09:06Z; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Last verified progress | 2026-12-01T02:11:05Z (#686 head commit — the newest **engineering** push, measured from `refs/pull/*/head` committer dates). Supersedes the 04:13:24Z reading recorded by pulse 19, which was an `updated_at` and therefore comment-movable |
| Arkadia | Last execution | 2026-12-01T09:06Z– (pulse 20: three repositories reconstructed; Arkadia guards re-executed on `main`; the closure question decided for all 68 drafts by content at the current base) |
| Arkadia | Active task ID | `arkadia/queue-closure-decision-20` (pulse 20, measurement only) — `arkadia/duplicate-repair-pair-696-752-19` stays recorded |
| Arkadia | Active branch | `docs/portfolio-weaver-ledger-01` (#753) only; no implementation branch opened this pulse |
| Arkadia | Latest tested SHA | `main` `2790f3f7` — `tests/test_m02a_ci_gate_integrity.py` **76 passed**, `tests/architecture` **11 passed**, `api/main.py` **2597** lines. Plus one executed instrument at `refs/pull/750/head` over the live queue |
| Arkadia | Open PR inventory | **68**, all drafts (re-measured 2026-12-01T09:06Z); **10** open issues. **0 of 68 is `INTEGRATED`/`PARTIAL`** at `2790f3f7`; **0** is more than 11 commits behind `main`; **0** heads unresolvable |
| Arkadia | Blockers | draft→ready for 68 drafts and human merge execution (GOV-04); the four authority-bound conflicting pairs. **Closure-by-supersession is ruled out for all 68** — the cheapest queue-reduction path is measured unavailable, so review throughput is the binding constraint |
| Arkadia | Required human decisions | draft→ready for the queue; merge execution (GOV-04); the four pair resolutions; the #696/#752 choice as measured by pulse 19 |
| Arkadia | Next legal action | human review of the queue; ordering recommendation unchanged: **#755 first, then #754**; #752 closes the architecture-budget invariant, #696 justified as the fast gate; #686 needs only human review at `d3a15c06` |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T09:06Z on `feature/sonata-tts-app`; unchanged since 2026-11-26) |
| Sonata | Status | **not selected this pulse.** 9 open drafts, 1 open issue (#1, the mission). Newest engineering push is #16 at `2026-12-01T05:12:58Z` (pulse 17's repair); not re-measured here |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T09:06Z; unchanged since 2026-11-26) |
| FSN | Status | **not selected this pulse.** 16 open drafts, 11 open issues. Newest engineering push is #16 at `2026-12-01T06:12:50Z` (pulse 18's repair); not re-measured here |
| FSN | Next legal action | human review of FSN #16 at `4810482d`; then #25 / #21 in either order |

**Not re-measured this pulse, and not presented as this pulse's observation:** the 21-pair contention
graph, the four conflicting pairs, the composed `api/main.py` budget (2589/2600), the #696/#752
asymmetry, and the `lane_state.py` `unassigned_open_prs` finding. They were measured at the same base
SHAs, which have not moved, but nothing in them was re-executed here.

---

## R2 — Sonata

| Field | Value |
|---|---|
| Repository | `Arkadia-Oversoul-Prism/sonata` |
| Canonical branch | `feature/sonata-tts-app` (repository default; discovered, not assumed) |
| Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-11-30T12:07Z; unchanged since 2026-11-26) |
| Active trajectory | Bounded recursive evolution (Issue #1) — S1…S7 |
| Current phase | S1 (playback truth, text correctness) and S3/S4 in open drafts |
| Last verified progress | 2026-11-30T18:18:12Z (#16 `updated_at`; the head `35d957f` was pushed by pulse 10 at 18:45Z). Supersedes the 16:19Z pulse 08 push to #15 recorded below |
| Last execution | 2026-11-30T18:06Z–18:45Z (pulse 10: baseline 448 re-measured, year-rule ordering + currency guard, two negative controls, 451 tests) |
| Active task ID | `sonata/quantity-is-not-a-year-01` (pulse 10) — `sonata/slash-initialism-pair-01` (pulse 08) and `sonata/composed-tree-execution-01` (pulse 07) stay recorded |
| Active branch | `fix/normalizer-punctuation-truth-01` (#15) |
| Active PR | #16 (draft) https://github.com/Arkadia-Oversoul-Prism/sonata/pull/16 — #15 and #17 also open and green |
| Latest tested SHA | #16 head `35d957f` (**451 tests**, both jobs exit 0). #16 head `a0a798e` re-measured 448 this pulse; #15 head `49dd264` measured 459; composed eight-draft tree `8ce4bcb` measured **585 tests** (artefact, not a branch); base `7c4e6a6` re-measured 441 |
| CI state | #16 head `35d957f`: **5/5 check-runs `completed/success`** at 2026-11-30T19:05Z, re-read at 2026-11-30T19:40Z as **3/3 workflow runs `completed/success`** (`Sonata CI`, and `Build Sonata APK` on both `push` and `pull_request`) (JVM + APK + emulator on both events). Historical: #15 head `49dd264`: **5/5 check-runs `completed/success`** at 2026-11-30T16:29Z — `JVM verification (app core + narration core)`, and `Build Release APK` + `Instrumented tests (API 34 emulator)` on both `push` and `pull_request`. The APK job compiled the changed tree; the emulator job ran the instrumented suite. CI evidence about the tree, not a device acceptance claim. #17 head `825470f` was 5/5 at 15:31Z (superseded as the current head) |
| Open PR inventory | **9** open drafts (#9,#10,#11,#12,#13,#14,#15,#16,#17) — all 9 rollups SUCCESS at 15:05Z |
| Open issues | 1 (#1 — mission) |
| Blockers | S2 neural voice blocked on model licensing (human decision); S5 STT blocked on an unverified contract; device validation needs hardware |
| Required human decisions | model/licence choice for S2; merge of the 8 green drafts (human-only) |
| Next legal action | #16 is a draft awaiting owner action and human merge; its CI on `35d957f` is 5/5 green (read 2026-11-30T19:05Z). The composed tree's **only** unverified artefact is still `MainActivity.kt` (needs the Android SDK on a composed branch no open PR owns — owner-authorized). No other S1 text observation is unrepaired: `TCP/IP` repaired on #15, `$1,250` word order and the currency range/prefix on #16, and the quantity-as-year class on #16 this pulse; `I/O` → `I or O` is the deliberate single-letter boundary, not a defect |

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

**Task record — `sonata/currency-unit-order-01`:**

| Field | Value |
|---|---|
| Originating directive | PORTFOLIO-WEAVER-2026-11-26-01 §6 S1 (text normalization); observation recorded by #15 |
| Exact missing behavior | `$1,250` → `dollars 1250`, i.e. the unit spoken before the amount, for all four currency symbols |
| Acceptance criteria | The amount precedes its unit; a symbol with no amount still speaks its unit; no space before a following full stop; `1,250` still reaches `normaliseNumbers` as one number |
| Base SHA | `7c4e6a64…` |
| Head SHA | `128906a1e57809e2e6dedc3090460b6d56ddb0b3` |
| Changed files | `TextNormalizer.kt`; `TextNormalizerNumbersTest.kt`; new `docs/evidence/currency-unit-order-01.md` |
| Tests executed | `ci/run-ci.sh --check` → 445 pass, both jobs exit 0; composed with #15 → 455 pass |
| Tests not executed | Android Gradle build (no SDK); device run (no hardware); APK/emulator CI jobs still pending at 12:17Z |
| Evidence refs | `docs/evidence/currency-unit-order-01.md` |
| PR state | #16, draft, MERGEABLE/UNSTABLE, base `feature/sonata-tts-app` |
| Review state | none requested (draft) |
| Merge eligibility | NOT CLAIMED — human-only for Sonata |
| Remaining work | human review/merge; currency ranges (`$5-$10`) and prefixed forms (`US$5`) are recorded, not repaired |
| Next action | read #16's APK/emulator CI result; leave the draft for owner action |

**Task record — `sonata/currency-range-and-prefix-01`:**

| Field | Value |
|---|---|
| Originating directive | PORTFOLIO-WEAVER-2026-11-26-01 §6 S1 (text normalization); the two shapes #16 recorded as unrepaired |
| Exact missing behavior | `$5-$10` → `5 dollars-10 dollars` (hyphen spoken as nothing/"dash"); `US$5` → `US5 dollars` (prefix glued to the number, read as the word "us") |
| Acceptance criteria | A range is spoken `A to B <unit>` with the unit once; a currency prefix is spoken after the amount as part of the unit (`5 US dollars`); an ordinary word before a price is not captured as a prefix; all prior single-amount behaviour unchanged |
| Base SHA | `7c4e6a64…` (branch base); continuation head was `128906a` |
| Head SHA | `a0a798e49ecedaa53b9d365b5eb6027dc6a68dae` |
| Changed files | `TextNormalizer.kt`; `TextNormalizerNumbersTest.kt`; new `docs/evidence/currency-range-and-prefix-01.md` |
| Tests executed | `ci/run-ci.sh --check` → **448 pass**, both jobs exit 0 (was 445, +3) |
| Tests not executed | Android Gradle build (no SDK); device run (no hardware) |
| Evidence refs | `docs/evidence/currency-range-and-prefix-01.md` |
| PR state | #16, draft, MERGEABLE/UNSTABLE, base `feature/sonata-tts-app`, head `a0a798e` |
| Review state | none requested (draft) |
| Merge eligibility | NOT CLAIMED — human-only for Sonata |
| Remaining work | human review/merge; `TCP/IP` still `Tcp or ip`; `$2,000` → `20 hundred dollars` is pre-existing `normaliseNumbers` (year rule) |
| Next action | read #16's `a0a798e` CI; leave the draft for owner action |

**Task record — `sonata/slash-initialism-pair-01`:**

| Field | Value |
|---|---|
| Originating directive | PORTFOLIO-WEAVER-2026-11-26-01 §6 S1 (acronym and punctuation normalisation) |
| Exact missing behavior | A slash between initialisms was spoken as a choice (`TCP/IP` → `TCP or IP`) and a shouted line lowercased both halves (`TCP/IP` → `Tcp or ip`); the same rule mangled `AC/DC` and `Y/N` |
| Acceptance criteria | A multi-letter initialism pair is one name spoken with a pause; a shouted line keeps its case; a single-letter pair (`A/B`, `Y/N`) stays a choice and keeps `or`; `his/her`, `and/or`, `24/7` unchanged; the heading case rule still fires on a genuine shouted line |
| Base SHA | `3e84c00be6edaa0957036152537a1a5f5d2d1e60` (#15 head) |
| Head SHA | `49dd2649b80ab23d1df95cc02783d866bd7d706b` |
| Changed files | `TextNormalizer.kt`; `TextNormalizerPunctuationTest.kt`; new `docs/evidence/slash-initialism-pair-01.md` |
| Tests executed | `ci/run-ci.sh --check` → **459 pass**, both jobs exit 0 (was 451); punctuation class 18 nodes (was 10) |
| Tests not executed | Android Gradle build, lint, instrumented device tests (`android_sdk=ABSENT`); physical-device run |
| Evidence refs | `docs/evidence/slash-initialism-pair-01.md`; PR #15 body |
| PR state | #15, draft, base `feature/sonata-tts-app`, head `49dd264`; title and body updated for the added scope |
| Review state | none requested (draft) |
| Merge eligibility | NOT CLAIMED — human-only for Sonata |
| Remaining work | human review/merge; `I/O` → `I or O` is the recorded single-letter boundary |
| Next action | read #15's APK/emulator CI result; leave the draft for owner action |


**Task record — `sonata/quantity-is-not-a-year-01`:**

| Field | Value |
|---|---|
| Originating directive | PORTFOLIO-WEAVER-2026-11-26-01 §6 S1 (text normalization); the observation recorded by #16's `currency-range-and-prefix-01.md` and left unrepaired |
| Exact missing behavior | A four-digit quantity in 1900–2099 is read as a year: `$2,000` → `20 hundred dollars`, `1,950 units` → `19 50 units` |
| Acceptance criteria | A comma-written quantity is not split; a currency amount is not split with or without a separator; a bare year still splits (`2026` → `20 26`, `2000` → `20 hundred`, `1900` → `19 hundred`, `1999` → `19 99`); `3.2026` and `12026` unchanged |
| Base SHA | `7c4e6a64…` (branch base); continuation head was `a0a798e` |
| Head SHA | `35d957f` |
| Changed files | `TextNormalizer.kt`; `TextNormalizerNumbersTest.kt`; new `docs/evidence/currency-amount-is-not-a-year-01.md` |
| Tests executed | `ci/run-ci.sh --check` → **451 pass**, both jobs exit 0 (was 448, +3) |
| Tests not executed | Android Gradle build, lint, instrumented tests (`android_sdk=ABSENT`); physical-device run |
| Evidence refs | `docs/evidence/currency-amount-is-not-a-year-01.md`; PR #16 body |
| PR state | #16, draft, base `feature/sonata-tts-app`, head `35d957f`; title and body updated for the added scope |
| Review state | none requested (draft) |
| Merge eligibility | NOT CLAIMED — human-only for Sonata |
| Remaining work | human review/merge; `2000 people` (bare, unseparated, non-currency) still reads `20 hundred people` and needs a quantity-versus-year context model |
| Next action | read #16's APK/emulator CI on `35d957f`; leave the draft for owner action |

**Verified local test evidence (pulse 04):**
- Baseline `7c4e6a6`: `total_tests=441`, both jobs exit 0 (re-measured, not inherited).
- #16 head: `total_tests=445`, both jobs exit 0 (+4 new nodes).
- Composed with #15 (`86d88d0`): `total_tests=455`, both jobs exit 0, zero conflicted files.
- Negative controls: reordering removed → 4 failures; spacing lookahead removed → 1 failure; restored byte-identically (`sha256 a352cc24…`).

**Recorded observations, not repaired (separate scope):** `TCP/IP` on a
standalone line sentence-cases to `Tcp or ip`, and inside a sentence reads
`TCP or IP` — still unrepaired after pulse 05, and the remaining S1 observation
from #15. The `$1,250` word-order observation recorded here by pulse 01 is
repaired in pulse 04 (PR #16). The currency range (`$5-$10`) and prefixed form
(`US$5`) observations recorded by pulse 04 are repaired in pulse 05 (same PR #16,
head `a0a798e`). `$2,000` reading `20 hundred dollars` is pre-existing
`normaliseNumbers` year handling and is recorded, not repaired. Each line is kept
rather than deleted so the history stays reconstructable.

---

## R3 — Family Safety Network

| Field | Value |
|---|---|
| Repository | `Arkadia-Oversoul-Prism/family-safety-network` (private) |
| Canonical branch | `main` (repository default; discovered) |
| Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (observed 2026-11-30T10:07Z; unchanged since 2026-11-26) |
| Active trajectory | F0 integration/CI → F1 security → F2 privacy → F3 device → F4 deployment → F5/F6 |
| Current phase | F0 closed out by measurement this pulse; F1/F2/F4/F5/F6 work sits in 16 open drafts |
| Last verified progress | **2026-11-30T19:40Z** (pulse 11 push to #25, head `e432abc`). Supersedes `2026-11-30T10:14:43Z` (#31), which had not moved since pulse 02 |
| Last execution | 2026-11-30T19:06Z–19:45Z (pulse 11: THREAT-MODEL F1/F3/F4/§5.5 measured against source, corrected on #25, guarded, controlled, composed with #16/#21, CI read) |
| Active task ID | `fsn/threat-model-currency-01` (pulse 11) — `fsn/f0-composed-tree-execution-01` (pulse 02) stays recorded |
| Active branch | `fsn/f4-release-gate-checklist-01` (#25) |
| Active PR | #25 (draft) https://github.com/Arkadia-Oversoul-Prism/family-safety-network/pull/25 — #31 also open |
| Latest tested SHA | **`e432abc7e760404ed99765b7e8666c2e0e85c5f6`** (#25 head; 15 passed locally, CI `completed/success`). `e9bbe38e49310f23540de7df30a16d5ac61a4815` (composed 16-draft tree, **artefact** — not a branch) stays recorded for pulse 02 |
| CI state | **Measured, not `UNKNOWN`** — corrected at 2026-11-30T19:40Z. `GET /commits/<sha>/check-runs` still returns **403 `Resource not accessible by integration`**, but `GET /actions/runs?head_sha=<full sha>` answers: `main` `18c7297` → `FSN CI` push **`completed/success`** (2026-11-26T08:22:37Z), and #25 head `e432abc` → `pull_request` run **`46492971245` `completed/success`** (`Backend tests (PostgreSQL + PostGIS)`, `Secret scan`, `Android build`); the `push` run `46492956217` was `in_progress` at observation and is not claimed. The `UNKNOWN` recorded at 15:08Z was a property of the endpoint queried, not of the repository. The prior read (`FSN CI` completed/success at `35ec9383`, pulse 05) is a historical observation this pulse could not corroborate, and is not restated as current |
| Open PR inventory | **16** open drafts (corrected from pulse 01's 17) |
| Open issues | 11 open issues, every one owned by an open draft |
| Blockers | 16 drafts awaiting owner draft→ready and human merge; Defect A (two migration heads) and Defect B (#15 vs #21 contract text) need an owner decision |
| Required human decisions | merge order and the #12/#27 chain direction; the #15/#21 authorization-semantics contradiction; merge of the 16 green drafts |
| Next legal action | pulse 11 changed this: FSN **did** hold an unowned bounded continuation (the THREAT-MODEL rows four PR bodies recorded and deferred), and it is now repaired and guarded on #25 head `e432abc`. Human review of #25. Merge order for the model editors: #25 and #21 in either order, then #16 with its four-row resolution, then #15 with Defect B's. Still not agent-legal: issue #30 (schema choice, `HUMAN_DECISION_REQUIRED`), the `GET /v1/health` probe-semantics change, and the F1 identity-provider replacement. Re-verified 2026-11-30T15:08Z: all 11 issues map to an open draft, all 7 README "Not implemented" items are owned or gated. F1's shared rate-limit store is a design change (store choice) — scope it and mark `HUMAN_DECISION_REQUIRED` before implementing. Separately, FSN CI state cannot be read with this credential, so any green claim about FSN needs a reader who has `checks:read` on the private repo |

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


### R3 — superseding fields (pulse 12)

| Field | Value |
|---|---|
| Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-measured 2026-12-01T00:20Z; unchanged since 2026-11-26) |
| Last verified progress | 2026-12-01T00:14Z (#25 head `57651e2`, pulse 12's own push). Supersedes `19:14:24Z` (pulse 11's push to #25) |
| Last execution | 2026-12-01T00:07Z–00:40Z (pulse 12: §5.2 purpose claim corrected, F9 recorded, guard made bidirectional, 15 → 20 tests) |
| Active task ID | `fsn/read-audit-purpose-claim-01` (pulse 12) — `fsn/threat-model-currency-01` (pulse 11) stays recorded |
| Active PR | #25 (draft) https://github.com/Arkadia-Oversoul-Prism/family-safety-network/pull/25 |
| Latest tested SHA | #25 head `57651e2` — 20 passed locally for the two doc modules; CI backend job `81 passed` |
| CI state | head `57651e2`: runs `46543506310` (`pull_request`) and the paired `push` run both `completed/success` (three jobs each). The pulse-11 `UNKNOWN` was an endpoint property, not a repository property — `actions/runs?head_sha=<full sha>` answers normally |
| Open PR inventory | **16** open drafts (re-measured 2026-12-01T00:20Z) |
| Open issues | **11** open issues (issue-only count; `GET /issues?state=open` also returns the 16 PRs = 27) |
| Blockers | 16 drafts awaiting owner draft→ready and human merge; Defect A (two migration heads) and Defect B (#15 vs #21 contract text) need an owner decision; F9's code repair is sequenced behind #16 and #21 |
| Required human decisions | merge order for the threat-model editors; the #12/#27 chain direction; the #15/#21 authorization-semantics contradiction; the F1 identity-provider replacement; issue #30's schema choice |
| Next legal action | human review of #25 at head `57651e2`. Merge order unchanged: #25 and #21 in either order, then #16 with its four-row resolution, then #15 with Defect B's. The F9 code repair (write the covering session into the `location.read` row) is a separate bounded change, sequenced after #16 and #21, and is **not** authorized by this pulse |

### R2 / R3 — superseding fields (pulse 13)

| Repository | Field | Value |
|---|---|---|
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T01:15Z; unchanged since 2026-11-26) |
| Sonata | Last verified progress | 2026-11-30T18:18:12Z (#16). No agent progress this pulse; Sonata was not selected |
| Sonata | Status | **BLOCKED for implementation.** 9 open drafts; 1 open issue (#1, the mission, not a task); S1 text work is complete on #15/#16; S3/S4 sit in open drafts #12/#13/#10, so a third concurrent S3 edit would conflict as FSN's F9 did; S2 blocked on model licensing (human), S5 on an unverified contract |
| Sonata | New S0 finding (pulse 13) | `app/src/debug/AndroidManifest.xml` declares `INTERNET` by design; `app/src/main/AndroidManifest.xml` declares none and `R11` fails the build if it returns. A release APK from this tree **cannot** open a socket, so the directive's observed "online neural voice" / `UnknownHostException` implies a **debug** build or a different tree. Repository/installed-build discrepancy, not a repo defect |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-measured 2026-12-01T01:12Z; unchanged since 2026-11-26) |
| FSN | Status | **BLOCKED for implementation**, re-measured not inherited. 16 open drafts; all **11** open issues map to an open draft (#30 → #29 spot-verified); F9 recorded-not-repaired and sequenced behind #16 and #21, both still open; F1/F7/F8 human-gated or credential-blocked |
| FSN | CI state | `main` `18c7297` → `FSN CI` `push` **`completed/success`** (2026-11-26T08:22:37Z) via `actions/runs?head_sha=<full sha>`; `commits/<sha>/check-runs` still `403` |
| FSN | Next legal action | human review of #25 at `57651e2`; unchanged merge order (#25 and #21 either order, then #16, then #15) |

### R3 — superseding fields (pulse 18)

| Field | Value |
|---|---|
| Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T06:10Z; unchanged since 2026-11-26) |
| Last verified progress | 2026-12-01T06:13Z (#16 head `4810482d`, pulse 18's own push). Supersedes `2026-12-01T00:14Z` (#25, pulse 12) |
| Last execution | 2026-12-01T06:06Z– (pulse 18: read-budget ordering repaired on #16, ordering invariant + detector control added, count corrected, full backend suite executed on a clean PostGIS database, negative control run) |
| Active task ID | `fsn/read-budget-ordering-01` (pulse 18) — `fsn/read-audit-purpose-claim-01` (pulse 12) and `fsn/threat-model-currency-01` (pulse 11) stay recorded |
| Active PR | #16 (draft) https://github.com/Arkadia-Oversoul-Prism/family-safety-network/pull/16 |
| Latest tested SHA | `4810482d7c00cd3fdc79b51eeece75a248bae51d` (#16 head) — **79 passed** on a clean database; `main` @ `18c72973` re-measured at **61 passed** on its own clean database |
| CI state | Read via `actions/runs?head_sha=<full sha>` (the `check-runs` endpoint still answers `403 Resource not accessible by integration` for this credential). At 2026-12-01T06:16Z both runs (`pull_request`, `push`) were `in_progress` and were recorded as **NOT CLAIMED**; re-read at 2026-12-01T06:18Z, **both runs are `completed/success`** (run `46588723684` `pull_request`, run `46588717718` `push`), each with all three jobs green: `Backend tests (PostgreSQL + PostGIS)`, `Android build`, `Secret scan`. The pending reading is superseded — an `in_progress` job is a snapshot, not a verdict |
| Open PR inventory | **16** open drafts (re-measured 2026-12-01T06:10Z) |
| Open issues | **11** (issue-only; `GET /issues?state=open` returns the 16 PRs too = 27) |
| Blockers | 16 drafts awaiting owner draft→ready and human merge; Defect A (two migration heads) and Defect B (#15 vs #21 contract text) need an owner decision; F9's code repair is sequenced behind #16 and #21 |
| Required human decisions | merge order for the threat-model editors; the #12/#27 chain direction; the #15/#21 authorization-semantics contradiction; the F1 identity-provider replacement; issue #30's schema choice |
| Next legal action | human review of #16 at `4810482d`. Merge order unchanged: #25 and #21 in either order, then #16 with its four-row resolution, then #15 with Defect B's. **Not** agent-legal: `GET /v1/health` probe semantics, F8's limiter store, issue #30's schema choice, the F1 identity-provider replacement |
| Correction carried forward | The FSN status lines in the pulse-13 block say FSN is "BLOCKED for implementation" because all 11 issues map to a draft. That test is true and insufficient — see pulse 18. The status is **continuation available on #16**, not blocked |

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
- **A scripted `git diff` oracle can fail silently into the answer you expect.**
  Pulse 03's first classification passed `"main..."` and the PR ref as two
  arguments (`git diff --name-only main... refs/remotes/pr/N`), which git reads
  as `main...HEAD` limited to a *path* — every PR returned `files=0` and the run
  printed `content_fully_in_main=0`, which looks like a clean, plausible result.
  The three-dot range must be a single argument (`"main..." + ref`). Verify a
  new oracle against one hand-checked case (here `#753`, 1 file / 217
  insertions) before trusting its aggregate.
- **Fairness needs the clock minus the pulse's own writes, measured per
  repository.** At 11:06Z raw `pushed_at` (Sonata `09:14Z` < Arkadia `10:14Z` <
  FSN `10:14Z`) selects Sonata; excluding portfolio-documentation pushes gives
  Arkadia `08:21Z` < Sonata `09:14Z` < FSN `10:14Z`. The same clock cannot be
  both the input and the output of the rule.
- **Composition evidence is per pair and per order.** 18 contended pairs were
  composed from `main`; 4 conflict on a single file each. A clean merge proves
  the hunks land, never that the composed tree works, and no pair was executed
  as a composed tree in pulse 03.
- **A `contains()` assertion can be true while the behaviour is wrong.** The
  currency defect passed every existing test because they asserted that the unit
  was spoken (`out.contains("dollars")`) and never where. Strengthening an
  assertion to the exact expected sentence is a *stronger* guard, not a weakened
  one — and it is the only change in this pulse that touches an existing node.
- **Composing two PRs that edit one file needs the composed tree executed.** #15
  and #16 edit adjacent rules in `TextNormalizer.kt`; the merge was conflict-free
  and the composed harness still had to run (455 tests, both jobs exit 0). A
  clean merge is evidence about hunks, never about behaviour.
- **"Oldest clock" is the entry condition, not the verdict.** The rule selects the
  oldest *eligible* repository; a repository whose remaining work is a human
  decision is BLOCKED and the rule rotates past it rather than starving the
  others. Pulse 05's oldest clock was Arkadia (`08:21Z`), but its only legal next
  step is owner action on 67 drafts and 4 merge orders, so the pulse rotated to
  Sonata, which held a genuine continuation. Recording the rotation reason is
  what keeps the rule from reading its own output.
- **A red check on a docs-only PR can be owned by a different draft.** #716 is a
  docs-only tree whose `Build MIE / Sonata debug APK` check is red; that gate is
  exactly what #719 repairs (`mie-android-build.yml`, `build.gradle.kts`,
  `test_android_unit_test_classpath.py`). Before calling a red an "unowned
  defect", check whether another open draft owns the fix — otherwise the queue is
  inflated with a duplicate.
- **A "not covered" note in a PR body is a task the same PR can still own.** #16
  listed the currency range and prefix as out of scope; the next pulse repaired
  them on #16's own branch instead of opening a ninth Sonata draft. Continuation
  of the owning PR is the directive's first preference and avoids accumulation.
- **Assert the exact sentence, not a substring, or the test cannot see order.**
  The range/prefix tests assert full sentences (`"It costs 5 to 10 dollars
  today."`), so a rule that produces the right tokens in the wrong order fails.
  The original `contains("dollars")` form is what let a whole word-order defect
  through.
- **A green harness result says nothing about the file the merge actually
  conflicted on, if that file is outside the harness's scope.** `ci/run-ci.sh`
  compiles the Android-independent sources only; `ci/scope.py` reports
  `MainActivity.kt` as `OUT`. The eight-draft composed tree therefore passes 585
  tests *and* still passes 585 after #9's four read-outcome fields are deleted
  from that file. Read the scope before reading the verdict, and prove the scope
  with a control that removes real content: a harness that cannot distinguish
  "resolved" from "half-merged" must not be cited as if it had.
- **A check that is red on many heads can be one environmental cause wearing
  three names.** The 23 non-SUCCESS Arkadia rollups decompose into
  `beta-beta-01-english` / `beta-beta-02-hausa`, `bundle-beta-evidence` (derived
  from the other two) and `native-arkadia-golden-workflow` — all the same external
  N-ATLAS runtime. Decompose a red count into check names before calling it a
  defect, and before calling it 23 defects.
- **A private repository's check-runs can be unreadable to a credential that can
  read its pull requests.** FSN returns `403 Resource not accessible by
  integration` on every `check-runs` call while `pulls`, `issues` and `contents`
  answer normally. That makes CI state `UNKNOWN`, not green: a prior pulse's green
  is a historical observation about a different instant, and inheriting it is the
  same error as inventing one.
- **A recorded observation names one instance of a class; fix the class.** The
  ledger and #15's evidence doc both recorded `TCP/IP`. Measurement found the
  same rule mangling `AC/DC` (`Ac or dc`) and `Y/N` (`Y or n`), and the case rule
  corrupting `I/O`. Repairing only the recorded string would have left three
  identical defects in place. Reproduce the recorded case first, then probe the
  shape around it.
- **Two rules can be mutually redundant for the reported input and both still
  load-bearing.** Either the `isShoutedHeading` change or the `sentenceCase`
  change alone keeps bare `TCP/IP` correct, so removing one of them does not
  redden that node. Each has its own discriminating case (`THE TCP/IP STORY`
  needs `sentenceCase`; the predicate needs a direct assertion). Assert each
  directly rather than inferring both from one `clean()` output, and record which
  control discriminates which rule.
- **A tracked evidence log is rewritten by the harness that owns it.**
  `ci-evidence.log` is tracked and `./ci/run-ci.sh` (without `--check`) overwrites
  it, while `--check` deliberately leaves it alone. Running the plain form to read
  failure detail and then deleting the log makes a *tracked* file disappear from
  the tree — `git status` shows `D ci-evidence.log`, which is a deletion of
  evidence, not a cleanup. Restore it (`git checkout -- ci-evidence.log`) and
  stage files explicitly rather than with `git add -A`.
- **A toolchain recipe that names one Maven host is incomplete.** Two of Sonata's
  nine classpath jars (`androidx/room/room-common`, `androidx/annotation/annotation-jvm`)
  are 404 on `repo1.maven.org` and exist only on `dl.google.com/dl/android/maven2`.
  The harness's own preflight catches the consequence (`RESULT=TOOLCHAIN_BROKEN`)
  instead of reporting a compile failure, which is the behaviour to keep.
- **An ordering fault reads like a pattern fault, and the repair is a move, not a
  regex.** The year rule "treated `20xx` as a year" was true of the pattern and
  false of the cause: the rule was correct and ran *after* the separators had
  been stripped, so `2,000` and `2000` were indistinguishable by the time it saw
  them. Read the order of the stages before rewriting a pattern. The tell is that
  the defect affects a *class* the recorded case only sampled — `$2,000` was the
  report, and every comma-written quantity in 1900–2099 was broken.
- **A BLOCKED verdict that omits a recorded observation is a wrong verdict, not a
  conservative one.** Pulse 09 called Sonata blocked and listed four remaining
  items; it left out the `$2,000` observation that #16's own evidence doc had
  recorded and that #16 therefore owned. Re-deriving "is there a legal task" means
  re-reading the owning PR's own *remaining work* line, not only the issue list.
- **A `BLOCKED` verdict is a claim about an instant, and a PR opened between
  pulses invalidates it.** Pulse 08 recorded Arkadia as BLOCKED with "no unowned
  defect among the 67 drafts" at 16:29Z. PR #754 was opened at **16:54:43Z** —
  twenty-five minutes later — carrying a tracked `mie-android/` tree the CP10
  boundary did not admit, which is exactly an unowned, agent-legal defect. The
  pulse-08 verdict was true when measured and false when inherited. Re-derive the
  blocking reason from the live queue every pulse; never rotate on a stored
  verdict, only on a re-measured one.
- **A content-derived guard domain is validated by the composition, not by the
  branch that adds the member.** `tests/test_m02a_ci_gate_integrity.py` asserts
  over `git ls-files`, so #754 could not observe its own omission unless the
  guard ran on its tree. It did not: the CP10 gate is path-filtered, and #754
  touches neither `tests/**` nor any named trigger path. Reproducing the defect
  therefore meant checking out `refs/pull/754/head` in a worktree and running the
  guard **there** — 3 failed / 73 passed — not on `main`, where the surface does
  not exist. Same class as the recorded console-contract and economic-seam
  domains.
- **The repair is the boundary, not the PR — and the negative control must be
  run where the surface exists.** Deleting the new `LEGIT` entry on `main`
  reddens only the three pins that reference it; the three *completeness*
  invariants stay green because `mie-android/` is not tracked there. Reporting
  "6 nodes red" from a `main`-side control would have been a fabricated stronger
  result. State which tree each control ran on.

---

### Pulse 22 — 2026-12-01T11:06Z– (fresh reconstruction; Sonata selected on the oldest clock, and an unowned defect found in the function #15 owns)

**Selection: Sonata — the oldest engineering clock, re-measured from head commits.**

| Repository | Newest open-PR head commit (portfolio-documentation PRs excluded) | Source |
|---|---|---|
| **Sonata** | **2026-12-01T05:12:58Z** | #16 (pulse 17's own repair) |
| FSN | 2026-12-01T06:12:50Z | #16 (pulse 18's own repair) |
| Arkadia | 2026-12-01T10:16:42Z | #756 (pulse 21's own repair) |

Excluded as portfolio documentation: Arkadia #753 (`10:18:30Z`, this ledger) and Sonata #17 (`08:25:51Z`, `docs/queue-composition-8-drafts-01`). A head-commit date cannot be moved by a comment, so it remains the strongest available fairness clock (pulse 20's method).

Live state re-measured, not inherited. All three repositories are accessible to this credential (`gh api user` -> `Arkadia-Oversoul-Prism`):

| Repository | Default branch | Base SHA | Open PRs | Open issues |
|---|---|---|---|---:|---:|
| Arkadia | `main` | `2790f3f7` (unchanged since 2026-11-30T18:14:33Z) | **69** | **10** |
| Sonata | `feature/sonata-tts-app` | `7c4e6a64` (unchanged since 2026-11-26) | **9** | **1** |
| FSN | `main` | `18c72973` (unchanged since 2026-11-26) | **16** | **11** |

All three base SHAs are unchanged from pulse 21, so nothing measured at them has been invalidated by a base move.

**Sonata was not blocked, and the recorded verdicts disagree about why.** Pulses 19 and 20 recorded Sonata as "not selected"; pulses 15 and 16 recorded it **BLOCKED** on S2 (model licensing) and S5 (an unverified contract). Both are statements about the *issue queue* and the *directive phases*, and neither is a statement about the nine open PRs' own residual lists. Per the pulse-18 lesson, the nine bodies were read for observations their own authors recorded and declined.

**A residual that four pulses walked past was measured stale, not inherited.** #9, #10, #11 and #13 each carry the identical "Follow-up recorded, not performed" note: the committed `ci-evidence.log` "now sits at the base bytes". Measured this pulse: **0 of the 9** open PRs touches `ci-evidence.log` in its diff (`pulls/N/files`), which is consistent with the note — the de-collision commits already removed it. So the class is closed and no repair is owed. Recording this stops a future pulse from chasing it a fifth time.

**Work performed — one bounded S1 repair, continuing #15 (no new PR).**

`sentenceCase` exists to fix one of the directive's own device observations — "uppercase headings spoken unnaturally" — by lowercasing an all-caps line. It kept known acronyms verbatim and, after #15's earlier revision, slash-joined initialisms. It had **no category for the first-person pronoun**, which is the one English word that is always capitalised wherever it falls in a sentence.

Reproduced on both #16's head (`4537f9b`) and #15's head (`49dd264`) before any change:

| Input | Before | After |
|---|---|---|
| `THEY SAW ME AND I LEFT` | `They saw me and i left` | `They saw me and I left` |
| `SHE SAID I'D LEFT` | `She said i'd left` | `She said I'd left` |
| `WE KNOW I'LL COME` | `We know i'll come` | `We know I'll come` |
| `PART I` | `Part i` | `Part I` |
| `I AM HERE` (control) | `I am here` | `I am here` |

`I AM HERE` was already correct **only because it is the first word**, which is why the defect survived: the input a reader is most likely to try by hand passes. The last row is the same rule from the other side — the numeral `I` in a part or chapter number is also always capital.

**Owner: #15.** `sentenceCase` is the function #15's diff already modified (its slash/initialism handling lives there), and #15's body describes its own subject as "correct heading, acronym, punctuation, and text normalization". The defect appears in **no** PR body, **no** `SONATA_KNOWN_LIMITATIONS` entry, and **no** test (`grep -rn pronoun` over `*.kt`/`*.md` returns only an unrelated note about `US`). It is therefore unowned, and continuing the owner is the directive's first preference — not a tenth Sonata draft.

**Why the obvious shorthand is wrong, measured rather than argued.** A prefix match ("a word starting with I") reddens `THE ITEM IS HERE` -> `The Item is here` and `I'M SURE IT IS` -> `I'm sure It is`. The repair is an explicit set (`I`, `I'M`, `I'D`, `I'LL`, `I'VE`). It is also **not** an `ACRONYMS` entry, because that set is emitted verbatim and would have produced `I'M` rather than `I'm`.

Head **`038fcf5`**, 3 files, **+196 / -0** — purely additive, no line of #15's existing behaviour rewritten.

**Measured** (`ci/run-ci.sh --check`, JDK 21 + kotlinc 1.9.22 + the nine pinned classpath jars, provisioned fresh this pulse):

| Tree | Result |
|---|---|
| parent `49dd264` | `total_tests=459 job1_exit=0 job2_exit=0` |
| this change `038fcf5` | `total_tests=465 job1_exit=0 job2_exit=0` |

`459 + 6` — the six added nodes, nothing else moved.

**Two negative controls, each reddening only its own nodes, source restored byte-identically (`sha256 2c54c190…`) both times:**

| Control | Reverted | Result |
|---|---|---|
| A | the source change alone, tests kept | `Tests run: 19, Failures: 3` — exactly the three defect assertions (`... and [i] left`, `Part [i]`, `... said [i]'d left`); all three controls pass |
| B | the predicate widened to `startswith("I")` | `Tests run: 19, Failures: 2` — the set-membership control plus one further mid-line case |

The set-membership control was **rejected once for being non-discriminating.** Its first form used `ITEMS ONE` / `ITALY IS FAR`, where the `I`-word is the *first* word — so the pronoun branch and the ordinary branch produce the same output and a prefix match would have passed it. It was rewritten to place its `I`-words mid-line (`THE ITEM IS HERE`, `WE READ INDEX`), which is the only position where the control bites. A control that cannot tell the repair from the bug is not a control.

**Composition measured in both orders, not assumed.** #16 also edits `TextNormalizer.kt`:

| Order | Unmerged files | Composed harness |
|---|---:|---:|---|
| `038fcf5` then #16 | **0** | `total_tests=476 job1_exit=0 job2_exit=0` |
| #16 then `038fcf5` | **0** | `total_tests=476 job1_exit=0 job2_exit=0` |

`476 = 459 + 11 (#16's) + 6 (this)`. Textual cleanliness would have proven only that the hunks land; the composed tree was executed.

**Not done, deliberately:** no merge, no draft->ready (Sonata's 9 drafts remain drafts), no branch deleted, no force-push, no rebase, no deployment, no acceptance, no device claim. Nothing was written to Arkadia or FSN source this pulse; the only other write is this ledger.

**Next legal action:** human review of Sonata #15 at `038fcf5`. Sonata's remaining recorded gaps are `Main St.` -> "Main Saint" (`expandAbbreviations`), `I-95` mid-line, `1950` (a context model), S2 (model licensing) and S5 (an unverified contract) — the last two are human decisions. Arkadia and FSN remain blocked on the human decisions recorded in their pulse-21 rows.

**Lesson.** *"The repository is blocked"* was derived from the directive's phase list and the issue queue, and it was wrong for a defect sitting in the function the oldest-clock PR had already touched. Two cheap habits would have found it sooner: read the **open PR bodies' own residual lists** (pulse 18's lesson, still not applied to Sonata), and probe the **behaviour** rather than reading the source — every defect here is one `clean()` call away, and the one input a reviewer tries by hand (`I AM HERE`) is exactly the input that passes.


### R1 / R2 / R3 — superseding fields (pulse 22)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T11:06Z; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Status | **not selected this pulse.** 69 open PRs (all drafts), 10 open issues. Newest engineering head is #756 at `2026-12-01T10:16:42Z` (pulse 21's repair); not re-measured here |
| Arkadia | Blockers | unchanged: the four authority-bound conflicting pairs (#681/#687, #689/#728, #684/#747, #702/#752); draft->ready for the queue; merge execution (GOV-04) |
| Arkadia | Next legal action | human review of #688 then #756; the four pair resolutions; draft->ready + human merge. #755 first, then #754; #686 needs only human review at `d3a15c06` |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T11:06Z on `feature/sonata-tts-app`; unchanged since 2026-11-26) |
| Sonata | Last verified progress | **2026-12-01T11:2xZ** — #15 head advanced `49dd264` -> `038fcf5` by this pulse's repair. Supersedes `2026-12-01T05:12:58Z` (#16, pulse 17) |
| Sonata | Last execution | 2026-12-01T11:06Z– (pulse 22: three repositories reconstructed; nine Sonata bodies read for residual lists; toolchain re-provisioned; one S1 repair on #15 with two controls and a two-order composition) |
| Sonata | Active task ID | `sonata/shouted-line-pronoun-01` (pulse 22) — `sonata/double-zero-year-is-thousands-01` (pulse 17) stays recorded |
| Sonata | Active branch | `fix/normalizer-punctuation-truth-01` (#15, head `038fcf5`); `docs/queue-composition-8-drafts-01` (#17) is portfolio documentation |
| Sonata | Active PR | #15 (draft) https://github.com/Arkadia-Oversoul-Prism/sonata/pull/15 — body updated with the continuation and its "Not covered" list extended |
| Sonata | Latest tested SHA | #15 head `038fcf5` — `ci/run-ci.sh --check` **465 tests, job1 0, job2 0**; controls A `19/3 failed` and B `19/2 failed`; composed with #16 in both orders **476 tests, both jobs 0** |
| Sonata | CI state | `038fcf5` — read once at 11:17Z as **`in_progress`** (5 check-runs: `JVM verification`, `Build Release APK` x2, `Instrumented tests (API 34 emulator)` x2; 3 runs: `Sonata CI` push, `Build Sonata APK` push + pull_request). Recorded as **NOT CLAIMED** at that reading; an `in_progress` job is a snapshot, not a verdict (pulse 17's lesson) |
| Sonata | Blockers | S2 neural voice blocked on model licensing (human decision); S5 STT blocked on an unverified contract; device validation needs hardware. **No agent-legal implementation blocker remains for S1 text normalisation** — pulse 15/16's BLOCKED verdict is superseded for this class |
| Sonata | Required human decisions | model/licence choice for S2; merge of the 9 green drafts (human-only) |
| Sonata | Next legal action | human review of #15 at `038fcf5`; then #16 at `4537f9b`. Remaining recorded gaps: `Main St.` -> "Main Saint", `I-95` mid-line, `1950`, S2, S5 |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T11:06Z; unchanged since 2026-11-26) |
| FSN | Status | **not selected this pulse.** 16 open PRs, 11 open issues. Newest engineering head is #16 at `2026-12-01T06:12:50Z` (pulse 18's repair); not re-measured here |
| FSN | Next legal action | human review of FSN #16 at `4810482d`; then #25 / #21 in either order |

**Not re-measured this pulse, and not presented as this pulse's observation:** Arkadia's 21-pair contention graph, the four conflicting pairs, the composed `api/main.py` budget (2589/2600), the #696/#752 asymmetry, the `lane_state.py` `unassigned_open_prs` finding, and pulses 17/18's Sonata/FSN CI results. They were measured at base SHAs that have not moved, but nothing in them was re-executed here.

**Toolchain note (re-measured this pulse, cheap to reuse).** `openjdk-21-jdk-headless` is the only JDK in the apt index (`openjdk-17-jdk-headless` is absent), and Kotlin 1.9.22 runs on JRE 21 with `-jvm-target 17`. `kotlin-compiler-1.9.22.zip` must be extracted into a writable directory (`/tmp/tools`, not `/opt/tools`, which is root-owned) and the launcher scripts need `chmod +x` after a Python-based unzip. Of the nine classpath jars, `room-common-2.6.1` and `annotation-jvm-1.7.1` are served **only** by `dl.google.com/dl/android/maven2`; `repo1.maven.org` returns 404 for both. `annotation-jvm-1.7.1.jar` must be saved as `annotation-1.7.1.jar`, the name `ci/run-ci.sh` puts on the classpath. With that, `ci/run-ci.sh --check` reproduces the recorded baselines exactly (459 on #15's parent, 452 on #16's head).

**CI on #15 head `038fcf5` — superseding reading (pulse 22, read 2026-12-01T11:3xZ).** The `NOT CLAIMED` reading recorded in the table above was a snapshot taken while the Android jobs were still running. Re-read to completion: **5/5 check-runs `completed/success`** — `JVM verification (app core + narration core)`, and `Build Release APK` + `Instrumented tests (API 34 emulator)` on **both** `push` and `pull_request`; workflow runs `Sonata CI` (`push`) and `Build Sonata APK` (`push`, `pull_request`) all `completed/success`. `pulls/15` reads `mergeable=true`, `mergeable_state=clean`, `draft=true`, `changed_files=6`, head `038fcf5d`.

The JVM job is the one that compiles and runs the changed source **and the six new nodes**, so the guard executes in CI and not only in this sandbox. The APK job compiled the changed tree against the Android toolchain and the emulator job ran the instrumented suite, neither of which this sandbox can do (`android_sdk=ABSENT`). That is CI evidence about the tree — **not** a physical-device acceptance claim, and emulator tests are not device validation.

Pulse 17 recorded the same lesson and it held again: an `in_progress` job is a snapshot, not a verdict, and stopping at the first reading would have carried a false negative on a tree that is fully green.

---

## Pulse 23 — 2026-12-01T12:06Z–12:5xZ — FSN measured BLOCKED; Arkadia promoted two verified drafts

**Directive:** `PORTFOLIO-WEAVER-2026-12-01-02` (three streams; D1 draft promotion authorized,
D2 independent approval required, D3 rotation preserved).

### Selection, from re-measured clocks

Open-PR `updated_at` with portfolio-documentation pushes excluded:

| Stream | Newest engineering head | Clock |
|---|---|---|
| **FSN** | #16 `4810482d` | **2026-12-01T06:13:12Z** (oldest) |
| Arkadia | #756 `5a57c0d6` | 2026-12-01T10:17:05Z |
| Sonata | #15 `038fcf5d` | 2026-12-01T11:24:48Z |

Base SHAs re-measured live, all unchanged since pulse 22: Arkadia `main`
`2790f3f7cee496e5d87ec2ac255166c2d2c1b71e`, Sonata `feature/sonata-tts-app`
`7c4e6a64e39e34685b06e2e1698cf9eb896b9720`, FSN `main`
`18c729735fd428622ea70b76571aa38e518a9774`.

### FSN — BLOCKED, re-measured rather than inherited

Pulse 18's lesson (read each PR body's own residual list; "every issue has an owner" is not the
same property) was applied to **all sixteen** FSN bodies before the verdict.

| Measurement | Result |
|---|---|
| open drafts | 16 — **all** `MERGEABLE`, **all** `SUCCESS` rollup, **all** draft, **0** approvals |
| open issues | 11 — ten map to an open draft; **#30 is the only unowned one** |
| backend suite on `main` `18c72973`, fresh PostGIS 15-3.3 | **61 passed** (matches the recorded baseline) |
| `GET /v1/health` probe behaviour | 2 statements per unauthenticated call (`SELECT 1`, `SELECT PostGIS_Version()`), unthrottled |
| residual lists read | #16 health probe, #29 → #30 account-path FK violation, #23 deferred rows, #19 `aapt` assertion |

The two residuals that are not owned by a PR are both recorded **not agent-legal** in this
ledger's own pulse-18 row: the `GET /v1/health` probe-semantics change and issue #30's
three-way schema choice. This pulse confirms both, and the behaviour probe shows the health
residual is exactly what was recorded — two queries per unauthenticated call — so there is no
unrecorded defect hiding behind the BLOCKED label. **FSN holds no legal unblocked task** and did
not consume the pulse.

### Arkadia — selected; two drafts verified and promoted

Arkadia's failing rollups were decomposed rather than counted: of the 69 open PRs, the non-success
checks are exactly `beta-beta-01-english` / `beta-beta-02-hausa` / `bundle-beta-evidence` /
`native-arkadia-golden-workflow` (the external N-ATLAS provider, flaking per language across
unrelated revisions) plus `Build MIE / Sonata debug APK` on **#716**, which #719 owns. **No
unowned non-environmental red**, so no repair was attempted and none was needed.

The queue's real constraint is that **all 69 are drafts and none has an approval** (0 approvals
across all 101 open PRs in the three repositories). Under D1 the legal step is promotion, one at a
time, for a PR that is repaired, green on its current head, and conflict-free. Two were verified by
execution against today's `main` and promoted:

| PR | Head | Defect proven live on `main` | Repair on the branch | Checks at head | Composed with `main` |
|---|---|---|---|---|---|
| **#682** Lane 1 advertised-contract control | `ff2cf905` | live loop body replaced with `pass` → **12 passed** (invariant unowned, still true 9 days on) | detector returns reasons; control bites → **1 failed, 11 passed** | **11/11** success | 0 unmerged; 12 passed; lane suites 78; architecture 11; CP10 PASS |
| **#686** weaver remote-userinfo redaction | `d3a15c06` | `git_identity()` on a `https://x-access-token:ghp_…@…` origin returned the **raw token-bearing URL** | returns `https://github.com/acme/private.git`, `remote_redacted: True`; credential-free origin → `False` | **16/16** success | 0 unmerged; 18 passed; architecture 11; `AGENTS.md` Cyrillic 0, `alterations=0` |

Composed **together** on `main`: 0 unmerged files, **119 passed** across five suites,
`scripts/lane_state.py --check` exit 0, `py_compile api/main.py` OK, `api/main.py` **2597/2600**
(neither PR touches it). #682 was additionally composed with its contending sibling **#684**
(both edit `scripts/lane_state_refresh.py`): 0 unmerged files, 108 passed, `--check` exit 0.

### R1 / R2 / R3 — superseding fields (pulse 23)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (re-measured 2026-12-01T12:0xZ; unchanged since 2026-11-30T18:14:33Z) |
| Arkadia | Status | **selected.** 69 open PRs, 10 open issues. **Two promoted to ready for review: #682 and #686** |
| Arkadia | Last verified progress | **2026-12-01T12:4xZ** — #682 and #686 draft→ready, each with re-executed defect proof and composition evidence |
| Arkadia | Active task ID | `arkadia/draft-promotion-queue-01` (pulse 23) |
| Arkadia | Active PR | #682 (ready) and #686 (ready); neither merged, both `reviewDecision: none` |
| Arkadia | Latest tested SHA | `main` `2790f3f7` + #682 `ff2cf905` + #686 `d3a15c06` composed: 119 passed |
| Arkadia | CI state | #682 `ff2cf905` **11/11** success; #686 `d3a15c06` **16/16** success |
| Arkadia | Blockers | independent approval (D2) for any merge; the four authority-bound conflicting pairs (#681/#687, #689/#728, #684/#747, #702/#752); environmental beta flakes |
| Arkadia | Required human decisions | the four pair resolutions; review/approval of the now-ready queue |
| Arkadia | Next legal action | verify and promote the next oldest green drafts (#683, #684, #685, #687); human review of #682 then #686 |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (re-observed 2026-12-01T12:0xZ; unchanged since 2026-11-26) |
| Sonata | Status | **not selected** — newest clock of the three. 9 open PRs, all mergeable/SUCCESS/draft; #15 at `038fcf5d` unchanged |
| Sonata | Next legal action | human review of #15 at `038fcf5d`, then #16 at `4537f9b5`. Remaining recorded gaps: `Main St.` → "Main Saint", `I-95` mid-line, `1950`, S2 licensing, S5 contract |
| FSN | Latest verified base SHA | `18c729735fd428622ea70b76571aa38e518a9774` (re-observed 2026-12-01T12:0xZ; unchanged since 2026-11-26) |
| FSN | Status | **BLOCKED (HUMAN_DECISION_REQUIRED)**, re-measured: 16 drafts all green/mergeable; `main` suite **61 passed**; the only unowned issue (#30) is a schema decision; the health-probe residual is recorded not agent-legal |
| FSN | Next legal action | human review of #16 at `4810482d`; then #25 / #21 in either order |

**Not re-measured this pulse, and not presented as this pulse's observation:** Arkadia's 21-pair
contention graph, the four conflicting pairs' contents, the composed `api/main.py` budget for the
full queue, and pulses 17/18's Sonata/FSN CI results. They were measured at base SHAs that have
not moved, but nothing in them was re-executed here.

### Not done, deliberately

No merge (D2 requires an independent approval and none of the 101 open PRs has one), no approval,
no review request (no reviewer logins configured for this automation), no branch deleted, no
force-push, no rebase, no deployment, no acceptance, no device claim, no new PR. FSN and Sonata
source untouched; Arkadia source untouched beyond the two promoted heads.

### Lesson

**Promotion, not repair, was the legal unit** — and the reason is a measurement, not a preference:
the queue has no unowned red and no approvals, so its binding constraint is the draft bit. Two
habits made the pulse decidable: decomposing a failing rollup into **check names** (which showed
all 36 non-success contexts collapse to four environmental names plus one owned job) instead of
reporting "28 PRs failing", and re-proving each PR's defect **on today's `main`** rather than
inheriting the PR body's base-commit measurement — #682's invariant is still unowned nine days
after it was written, which is the only fact that justifies promoting it now.

### CI on this ledger head `6bde8256` — measured, then classified

`6` check-runs: `Full-history secret scan` success, `provider-forensics` success,
`beta-beta-01-english` success, `native-arkadia-golden-workflow` skipped, and
`beta-beta-02-hausa` **failure** with `bundle-beta-evidence` **failure** derived from it.

Read from the job log rather than assumed: `n-atlas-external-beta.yml` run `46644700310` records `"reason": "external runtime did not return usable inference"`,
and the bundle job's own step only fails because it requires both language evidence files to be
`PASS`. This is the flake class recorded in pulse 04 — the pair fails per language across
unrelated revisions, and the same docs-only change has returned 6/6 success on another head.
**Environmental, not attributable to this branch.** `api/main.py` is untouched by this PR.

The follow-up commit after this one only records this reading.

### Live-state correction — FSN moved during this pulse (measured 2026-12-01T12:3xZ)

The FSN rows above describe the tree as it stood at **12:06Z**. It is superseded by measurement,
not reconciled by argument.

**Seven FSN pull requests were merged between 12:14:28Z and 12:18:21Z** — #10 `e22246e4`,
#12 `87df58d8`, #14 `a20cc0ff`, #15 `0dc2277a`, #16 `ff9e168b`, #17 `f87491a1`, #18 `f2fafe84`.
`family-safety-network/main` therefore moved **`18c72973` → `f2fafe84`** (2026-12-01T12:18:21Z),
and #19 was converted draft→ready at 12:18:55Z. FSN now has **9 open PRs (8 drafts)**, not 16.

| Measurement on merged `main` `f2fafe84` | Result |
|---|---|
| `alembic upgrade head` from a clean database | 3 revisions applied, ending `0003_audit_immu` |
| `alembic heads` | **one** head — the two-heads **Defect A** is resolved by the merge |
| `alembic check` | `No new upgrade operations detected` |
| `pytest tests/ -q` (fresh PostGIS 15-3.3) | **118 passed**, 0 failed (was 61 on the pre-merge `main`) |

So the seven-merge composition is green on a real database — the batch was verified after the
fact, not merely assumed. This pulse did **not** execute any of those merges.

**Governance observation, recorded for the sovereign (not repaired, not judged).** All seven
merges were executed by the account **`Arkadia-Oversoul-Prism`** — the same login this automation
authenticates as — and `pulls/<n>/reviews` returns **empty** for all seven: no approval of any
state is recorded on any of them. Under **D2** ("no PR merges without at least one approval from
an account that is independent of the change") and **GOV-04** (the designated operator merges only
eligible PRs after every gate in the authorization record passes), a merge with no recorded
independent approval is not an eligible merge on the evidence available here. This ledger records
what was observed and by which account; it does not attribute the action to this pulse, and it
does not claim to know who or what invoked it.

---

## Pulse 24 — 2026-12-01T12:23Z– (fresh reconstruction; nine merges without independent approval measured live, two of them landing *during* this pulse)

**Directive:** `PORTFOLIO-WEAVER-2026-12-01-02` (three streams; D1 promotion authorized,
D2 independent approval required, D3 rotation preserved). The header of this file still
names `PORTFOLIO-WEAVER-2026-11-26-01`; that directive is superseded and the header is left
unedited because this ledger is append-only.

**Identity re-verified, not assumed.** `gh api user` -> `Arkadia-Oversoul-Prism`. That is the
login this automation authenticates as, and it is the login named in every finding below.

### Reconstruction (all values measured this pulse)

| Repository | Default branch | Base SHA | Base date | Open PRs | Non-draft |
|---|---|---|---|---:|---:|
| Arkadia | `main` | `5d5e3975d9f39b47a849fd524921c45b4b4777d6` | 2026-12-01T12:25:27Z | 65 | 0 |
| Sonata | `feature/sonata-tts-app` | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` | 2026-11-26T17:52:36Z | 9 | 0 |
| FSN | `main` | `f2fafe84cebf1f53b51dfc88b5bf97d616427d15` | 2026-12-01T12:18:21Z | 9 | 1 (#19) |

Arkadia was `2790f3f7` and held **67** open PRs at 12:23Z; it is `5d5e3975` and **65** at
12:26Z. The two-PR difference is the two merges recorded in §1 below, which landed mid-pulse.

### §1 GOVERNANCE FINDING — nine merges with zero independent approval (measured, not repaired)

**This is the dominant fact of the pulse.** Every merge below was authored by
`Arkadia-Oversoul-Prism` **and** merged by `Arkadia-Oversoul-Prism`, and
`pulls/<n>/reviews` returns **empty** for every one of them. Author == merger is the case
GitHub forbids approving oneself, so under **D2** ("no PR merges without at least one
approval from an account that is independent of the change") none of these is an eligible
merge on the evidence available here. Under **GOV-04** the designated operator merges only
after every gate in the authorization record passes; no approval is recorded, so that
condition is not observable as satisfied.

| Repository | PR | Merged at | Author | Merged by | Reviews |
|---|---|---|---:|---|---:|
| FSN | #10 | 12:14:28Z | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| FSN | #12 | 12:16:19Z | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| FSN | #14 | 12:16:36Z | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| FSN | #15 | 12:16:56Z | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| FSN | #16 | 12:17:50Z | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| FSN | #17 | 12:18:07Z | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| FSN | #18 | 12:18:21Z | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| **Arkadia** | **#682** | **12:25:06Z** | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |
| **Arkadia** | **#686** | **12:25:28Z** | Arkadia-Oversoul-Prism | Arkadia-Oversoul-Prism | 0 |

**Two of these landed while this pulse was reconstructing.** #682 and #686 are the two PRs
pulse 23 promoted draft->ready at ~12:16:39Z / 12:16:49Z. They were merged **~8.5 minutes
later**, without review. The same shape holds across the FSN batch: drafts were made ready,
then merged by the same account with no approval in between.

**The pattern is portfolio-wide and historical, not a one-off.** Querying the last 15 merged
PRs in each repository returns `reviews=0` for **every** entry, back to the earliest PRs in
each repository (FSN #1, Sonata #2, Arkadia #673). No PR in the observable history of these
three repositories carries an independent approval.

**Branch-protection state is UNKNOWN, and must not be reported as absent.** `GET
/branches/main/protection` returns **403 "Resource not accessible by integration"** — a
permission boundary, *not* the 404 that would prove no protection exists. `GET /rulesets`
returns **0**, which is a readable, measured empty set. The observable merges succeeding with
zero reviews are *consistent with* no required-review gate, but this pulse did not prove it
and does not claim it.

**Not repaired, deliberately.** Undoing a merge requires a revert commit or a force-push,
both of which are mutations of authority surfaces this pulse is not authorized to make.
Recording the observation is the whole of the agent-legal action available here. The
disposition is **HUMAN_DECISION_REQUIRED** for the sovereign.

### §2 Consequence — draft promotion is not safe while an unauthorized merger is active

D1 authorizes promotion "as the last step before review". That premise does not hold while a
process merges ready PRs without review: measured here, promotion at ~12:16 was followed by
merge at 12:25 with no intervening approval. **Promoting a draft therefore predictably
produces a D2-violating merge**, so promotion is not agent-legal at this revision, for either
repository. Arkadia's next recorded action in pulse 23 ("promote the next oldest green drafts
#683, #684, #685, #687") is **suspended** on this ground, not on a defect in those PRs.

### §3 Integrity verification of the landed Arkadia tree (the merges were unreviewed, so the tree was measured)

`main` `5d5e3975`, checked out and executed:

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` line budget | **2597 / 2600** |
| `tests/test_repository_remote_redaction.py` + `tests/test_prism_solspire_control_plane.py` (the two merged PRs' own guards) | **30 passed** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `scripts/agents_md_encoding_audit.py` | `alterations=0`, `oracle_reproduced=True`, insertions-only |
| `scripts/lane_state.py --check` | exit **0**, 4 guarded lanes consistent |

So the two unauthorized merges did not break the guards they own, and the `AGENTS.md` append
in #686 stayed inside the insertion-only constraint. That is a statement about the tree, not
a ratification of the merge.

### §4 Selection

Fairness clocks, newest open-PR head commit, portfolio-documentation PRs excluded
(Arkadia #753 ledger, Sonata #17 queue doc):

| Stream | Newest engineering head | Clock |
|---|---|---|
| FSN | #25 | **2026-12-01T00:13:57Z** (oldest) |
| Arkadia | #756 | 2026-12-01T10:16:42Z |
| Sonata | #15 | 2026-12-01T11:22:36Z |

**FSN is oldest and was not selected.** §4.2 applies: FSN holds no legal unblocked agent
task. Pulse 23 measured its merged tree green (**118 passed** on a real PostGIS 15-3.3 at
`f2fafe84`), its only unowned issue (#30) is a schema decision, and it now additionally
carries the §1 finding. Disposition **HUMAN_DECISION_REQUIRED**.

**Arkadia was not selected.** It holds no agent-legal mutating task: merge is human-only and
unapproved, and promotion is unsafe per §2. Disposition **BLOCKED (HUMAN_DECISION_REQUIRED)**.

**Sonata was selected** — the only stream with a legal, unblocked implementation task:
continuing an existing draft PR branch, which is the directive's first preference.

### §5 Work performed — one bounded S1 repair, continuing Sonata #15 (no new PR)

`ABBREVIATIONS` mapped `St.` -> "Saint" unconditionally, so every address was narrated as a
cathedral: `Main St.` -> "Main Saint". The abbreviation has **two** readings and so cannot
live in a table that maps one spelling to one expansion. It is now decided per occurrence:
a following capitalised word names a saint (`St. Louis`), anything else is a street
(`Main St.`).

**Toolchain reproduced from pulse 22's recorded recipe** (this sandbox had no JDK):
`openjdk-21-jdk` — note `openjdk-21-jdk-headless` is **absent** from this apt index but
`openjdk-21-jdk` is present, which is the reverse of the pulse-22 note; kotlinc 1.9.22 into
`/tmp/tools`; the nine jars, with `room-common-2.6.1` and `annotation-jvm-1.7.1` only from
`dl.google.com` and the latter saved as `annotation-1.7.1.jar`.

| Tree | Result |
|---|---|
| parent `038fcf5d` | `total_tests=465 job1_exit=0 job2_exit=0` |
| this change `cda850b4` | `total_tests=473 job1_exit=0 job2_exit=0` |

`473 - 465 = 8`, exactly the added nodes. Two negative controls, source restored
byte-identically after each:

| Control | Mutation | Result |
|---|---|---|
| A | source change reverted, tests kept | 304 run, **4 failures** — exactly the four assertions demanding "Street"; the saint assertions and both controls stay green |
| B | anchor widened to `\bst` (period dropped) | 304 run, **10 failures** — "Stone Street" is corrupted, and pre-existing tests break |

Control B is why the control `Stone Street` exists: a prefix match passes every saint
assertion, so a control that cannot tell the repair from the bug is not a control.

**The abbreviation table had no test at all before this change** — `grep -rn "Saint\|St\."`
over `app/src/test/` returned nothing. That is how the defect survived; the new
`TextNormalizerAbbreviationTest` is the table's first guard.

Head `038fcf5d` -> `cda850b4`, 7 files, draft, `mergeable=true`.

### §6 Not done, deliberately

No merge, no approval, no review request, no draft->ready promotion (§2), no branch deleted,
no force-push, no revert, no rebase, no deployment, no acceptance, no device claim, no new PR.
FSN and Arkadia source untouched. The only writes are the Sonata #15 branch and this ledger.

### §7 R1 / R2 / R3 — superseding fields (pulse 24)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Latest verified base SHA | `5d5e3975d9f39b47a849fd524921c45b4b4777d6` (2026-12-01T12:25:27Z) — **supersedes** `2790f3f7` |
| Arkadia | Status | **BLOCKED (HUMAN_DECISION_REQUIRED).** 65 open PRs, 0 non-draft. Landed tree verified sound (§3) |
| Arkadia | Last verified progress | 2026-12-01T12:26Z — reconstruction + landed-tree verification (read-only) |
| Arkadia | Active task ID | `arkadia/merge-authority-incident-01` (pulse 24) |
| Arkadia | Active PR | none; #682 and #686 were merged mid-pulse by an unauthorized actor, not by this pulse |
| Arkadia | Latest tested SHA | `5d5e3975` — 30 passed (the two merged PRs' guards), `py_compile` OK, 2597/2600, lane `--check` exit 0 |
| Arkadia | Blockers | D2 independent approval (none exists on any PR); the unauthorized-merge pipeline (§1); the four authority-bound conflicting pairs (#681/#687, #689/#728, #684/#747, #702/#752) |
| Arkadia | Required human decisions | **the §1 incident**; the four pair resolutions; who/what may execute merges |
| Arkadia | Next legal action | sovereign disposition of §1; nothing else is agent-legal until the merge pipeline is brought under D2 |
| Sonata | Latest verified base SHA | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` (unchanged since 2026-11-26) |
| Sonata | Status | **selected.** 9 open PRs, all drafts, all `mergeable`/clean |
| Sonata | Last verified progress | 2026-12-01T12:42Z — #15 head `038fcf5d` -> `cda850b4` by this pulse's repair |
| Sonata | Active task ID | `sonata/saint-or-street-abbreviation-01` (pulse 24) |
| Sonata | Active PR | #15 (draft) https://github.com/Arkadia-Oversoul-Prism/sonata/pull/15 |
| Sonata | Latest tested SHA | #15 `cda850b4` — `ci/run-ci.sh --check` **473 tests, job1 0, job2 0**; controls A 4F, B 10F |
| Sonata | CI state | `cda850b4` read at 12:43Z as **queued/in_progress** — recorded **NOT CLAIMED**; an in-progress job is a snapshot, not a verdict |
| Sonata | Blockers | S2 neural voice (model licensing, human); S5 STT (unverified contract, human); device validation needs hardware |
| Sonata | Next legal action | read CI on `cda850b4` to completion; human review of #15; remaining recorded gaps `I-95` mid-line, `1950` |
| FSN | Latest verified base SHA | `f2fafe84cebf1f53b51dfc88b5bf97d616427d15` (2026-12-01T12:18:21Z) |
| FSN | Status | **HUMAN_DECISION_REQUIRED.** 9 open PRs (1 non-draft, #19). Merged tree verified green by pulse 23 (118 passed, real PostGIS); carries the §1 finding on 7 of its merges |
| FSN | Next legal action | sovereign disposition of §1; then human review of #19 |

**Not re-measured this pulse, and not presented as this pulse's observation:** Arkadia's
contention graph beyond the four pairs named in pulse 23, the composed `api/main.py` budget
for the full queue, Sonata's remaining draft bodies, and pulses 17–23's CI results. Nothing
in them was re-executed here.

### Lesson

**The gate that mattered was not a test — it was a query nobody had run.** Twenty-three
pulses measured tests, compositions, budgets and mergeability, and every one of them passed
on trees that were being merged without the approval D2 requires. `pulls/<n>/reviews` is a
single field, it was empty for **every** merge in the observable history of all three
repositories, and no pulse had read it. The instrument was not missing; it was unread.

Two habits follow. **Read the authority field, not only the correctness fields**, on every
pulse that touches a merged PR. And **re-measure the base at the end of the pulse, not only
at the start** — this pulse's own opening inventory said 67 open PRs and `2790f3f7`; both
were stale before it finished, because a merge landed while it was reading.

### CI on Sonata #15 `cda850b4` — superseding reading (pulse 24, read 2026-12-01T12:52Z)

The §7 table records `cda850b4` as **NOT CLAIMED** from a queued/in_progress snapshot. Re-read
to completion, that reading is superseded: **5/5 check-runs `completed/success`** —
`JVM verification (app core + narration core)`, and `Build Release APK` +
`Instrumented tests (API 34 emulator)` on **both** `push` and `pull_request`.

The JVM job is the one that compiles the changed source **and runs the eight new nodes**, so this
repair is executed by CI and not only by this sandbox. The APK and emulator jobs exercise the
Android toolchain and instrumented suite, neither of which this sandbox can run
(`android_sdk=ABSENT`).

That is CI evidence about the tree. It is **not** a physical-device acceptance claim, and emulator
tests are not device validation.

### Portfolio heads re-measured at the end of the pulse (the lesson applied)

Per this pulse's own lesson — re-measure the base at the end, not only at the start:

| Repository | Head at 12:26Z | Head at 12:52Z | Moved? |
|---|---|---|---|
| Arkadia `main` | `5d5e3975` | `5d5e3975` | no |
| Sonata `feature/sonata-tts-app` | `7c4e6a64` | `7c4e6a64` | no |
| FSN `main` | `f2fafe84` | `f2fafe84` | no |

No further merge landed after #686 at 12:25:28Z for the remainder of the pulse.

---

### Pulse 25 — 2026-12-02T15:07Z — directive `PORTFOLIO-WEAVER-MERGE-2026-12-01-03` (D2-AMENDED-2026-12-01-01)

**Identity.** Authenticated as `Arkadia-Oversoul-Prism` (shared org account). Every open PR in all
three repositories is authored by this login, so an approval from it is self-approval and void
(§1.3); §3A is the only waiver path and it covers Arkadia docs/tests only.

**Reconstruction — live, three independent methods per repository** (REST `pulls?state=open`,
`gh pr list --state open --limit 200`, GraphQL `pullRequests(states:[OPEN]){totalCount}`; all three
agree on 0):

| Repository | Default branch | Head SHA | Head committed | Open PRs | Merged | Closed unmerged | Open issues |
|---|---|---|---|---|---|---|---|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0** | 606 | 139 (none among the 100 most recently updated) | 10 |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0** | 16 | 0 | 1 |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0** | 24 | 0 | 2 |

**Disposition: BACKLOG_EXHAUSTED. Zero eligible PRs; zero merges performed this pulse.** No §3A
evaluation was possible because no PR exists to evaluate.

**Reconciliation against pulse 24 (live evidence wins).** Pulse 24 recorded Arkadia "65 open PRs,
0 non-draft" and `BLOCKED`, plus 9 open drafts each in Sonata and FSN. Live state is **0 open in
all three**. Between pulse 24's last measurement (2026-12-01T12:52Z) and this pulse **97 PRs
merged** — Arkadia 72, Sonata 9, FSN 16. The pulse-24 rows are superseded, not wrong when written.

**Governance observation — recorded, not adjudicated.** All 97 merges since 2026-12-01T00:00Z carry
**zero APPROVED reviews** (read per-PR from `pulls/<n>/reviews`). Several are visibly outside §3A's
scope: Arkadia #758 modified `weaver/execution_adapter.py` (the merge/deploy refusal boundary),
`.github/workflows/arkadia-engineering-scheduler.yml` and `pytest.ini`; #759 and #757 modified
`web/arkadia_console/**`. Under this directive those required an independent approval (§3.5) and
could not have used §3A. This describes merges that already landed; it is not an action of this
pulse and no revert was attempted (a revert is a PR-shaped change).

**Landed-tree verification — read-only, Arkadia `5d60092`:**

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` budget | **2589 / 2600** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `tests/test_m02a_ci_gate_integrity.py` | **80 passed** |
| `tests/architecture` + the guards of #758/#759 | **86 passed, 2 xfailed** |
| `tests/test_engineering_scheduler_bootstrap.py` | **13 passed**; `ForbiddenMergeAdapter.merge()` still raises `RuntimeError("merge is human-only")` |
| Full suite `pytest tests/ -q -rEf --continue-on-collection-errors` | **18 failed, 5201 passed, 23 skipped, 2 xfailed, 1 error** (351 s) |

Failing/error node set: **19 nodes**, ids sha256
`0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d`.

Attribution against `5d5e3975` (pulse 24's verified base), same environment, per file:

| Node(s) | At `5d5e3975` | Now | Classification |
|---|---|---|---|
| `test_mission_lifecycle_adapter_contract.py` (10) | 10 failed | 10 failed | pre-existing; environment (needs `web/arkadia_console/node_modules/typescript`) |
| `test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` | failed | failed | pre-existing |
| `test_autonomy.py` (ERROR) | — | error | pre-existing CE-01 module/package collision, sovereign-reserved |
| `test_prism_ui_inventory_currency.py` (2) | file absent | failed | **new** — added by #707 `143b8448` (5 passed at its own commit); reddened when #704 `574969fb` (merged 78 s later) added `/reasomate` and `/signup` to the console router without updating the inventory |
| `test_http_error_contract.py` (2) | file absent | failed | **new** — added by #718 `63aedd93`, already red at its own commit (1 failed) |
| `test_github_webhook_surface_inventory.py` (1) | file absent | failed | **new** — added by #711 `0bbaa879`, already red at its own commit (1 failed) |
| `test_canonical_browser_report.py::test_the_workflow_does_not_decide_the_verdict_itself` | file absent | failed | **new** — added by #689 `dc33e06a` |
| `test_aeas05_canonical_frontend_acceptance.py::test_smoke_scores_the_fallback_and_names_the_deployed_revision` | 12 passed | 1 failed | **new** — #728 `d1f935e0`; both its own nodes are red at its own merge commit |

**CI on the three heads** (full 40-character SHAs):

| Repository | Check-runs |
|---|---|
| Arkadia `5d60092` | 15 success, 1 skipped, **3 failure** — `browser`, `test`, `console-contract` |
| sonata `ad9a2089` | 1 success (`JVM verification`), **4 failure** — `Build Release APK` ×2, `Instrumented tests (API 34 emulator)` ×2 |
| family-safety-network `cd53cf3f` | **NOT OBSERVABLE** — `403 Resource not accessible by integration` |

Arkadia's failing jobs name the same debt measured locally: `test` → `tests/test_http_error_contract.py`
(2 nodes, verbatim match); `console-contract` → `src/pages/SolspireReconciliation.test.tsx` (3 failed,
`window.matchMedia is not a function`); `browser` → the canonical render smoke.

**Branch protection is UNKNOWN, not absent.** `GET /branches/<default>/protection` returns **403
Resource not accessible by integration** in all three repositories; rulesets read **0** for Arkadia
and sonata, and FSN's ruleset API requires GitHub Pro. Condition 10 could not be verified with this
credential even had a PR existed.

**Not done, deliberately:** no PR created (§2 A-NEW-PR), no merge, no approval, no review request, no
draft promotion, no revert, no direct push to `main`, no force-push, no deployment, no acceptance
claim. The only write is this ledger append on the existing `docs/portfolio-weaver-ledger-01` branch,
because the ledger is the mandated durable carrier and a PR opened to carry it is prohibited.

**Next legal action:** none inside this directive — the merge backlog is empty. The highest-value
first work for a directive that authorizes new PRs is the **seven newly-failing nodes** and the
**three red Arkadia CI jobs**; both are PR-shaped changes and outside this directive's scope.

**Current fields (supersede the pulse-24 table):**

| Repository | Field | Value |
|---|---|---|
| Arkadia | Head | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` (2026-12-02T00:18:08Z) |
| Arkadia | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; landed tree verified sound on budget/encoding/boot/CP10; 19-node failing set with 7 nodes new since `5d5e3975`; CI red on 3 jobs |
| Arkadia | Latest tested SHA | `5d60092` — full suite 18F/5201P/23S/2xfail/1E; guards 86P; CP10 80P |
| Sonata | Head | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` (2026-12-01T14:13:09Z) |
| Sonata | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; JVM verification green, APK/emulator jobs red (infrastructure-shaped, not reproduced here) |
| FSN | Head | `cd53cf3fa1811a6900e88b1530fe72c07222d312` (2026-12-01T14:17:35Z) |
| FSN | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; CI state **NOT OBSERVABLE** with this credential |

---

### Pulse 26 — 2026-12-03T03:05Z — directive `PORTFOLIO-WEAVER-MERGE-2026-12-01-03` (D2-AMENDED-2026-12-01-01)

**Identity.** Authenticated as `Arkadia-Oversoul-Prism` (shared org account, `gh auth status` ->
`GH_TOKEN`, `gh api user` -> that login). Every PR in all three repositories is authored by this
login, so an approval from it is self-approval and void (§1.3). §3A is the only waiver path and it
covers Arkadia docs/tests only. No approval was posted.

**Reconstruction — live, three independent methods per repository, all agreeing on 0 open:**

| Repository | Default branch | Head SHA | Head committed | Open PRs (REST / `gh pr list` / GraphQL) | Merged lifetime | Closed unmerged |
|---|---|---|---|---|---|---|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0 / 0 / 0** | 606 | 139 |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0 / 0 / 0** | 16 | 0 |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0 / 0 / 0** | 24 | 0 |

`relational-substrate` (outside §2's three streams) also reads 0 open / 0 merged / 0 closed —
recorded for completeness, not acted on.

**Disposition: BACKLOG_EXHAUSTED. Zero eligible PRs; zero merges performed; zero §3A evaluations.**
No PR exists to evaluate against §3's ten conditions, so the exemption path had no candidate.

**Reconciliation against pulse 25 — no drift.** All three default-branch heads are **byte-identical**
to pulse 25's recorded heads, ~12 h later. No PR was opened, merged, closed or reopened in the
interval; no branch on the three streams moved its default head. The only Arkadia ref movement since
pulse 25 is pulse 25's own ledger push to `docs/portfolio-weaver-ledger-01` (`pushed_at`
2026-12-02T15:21:06Z), which is the recording surface, not engineering progress.

**Independent reproduction of the landed-tree debt (the load-bearing measurement this pulse).**
A fresh sandbox re-derived the failing/error set rather than inheriting it. Full suite at
`5d60092`, `PYTHONPATH=$PWD:$PWD/archive/legacy_python`,
`pytest tests/ -q -rEf --continue-on-collection-errors`:

| Measure | Pulse 25 | Pulse 26 | Match |
|---|---|---|---|
| Outcome line | 18F / 5201P / 23S / 2xfail / 1E | **18F / 5202P / 22S / 2xfail / 1E** (334.90 s) | counts differ by one skipped/passed reclassification |
| Failing/error **node set** | 19 nodes | **19 nodes** | identical |
| Node ids sha256 | `0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d` | `0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d` | **exact** |

The 19 nodes are reproduced by an 8-file targeted run alone, and `comm -23` against the full-suite
set is empty — the debt set is fully covered by
`test_mission_lifecycle_adapter_contract.py` (10), `test_prism_ui_inventory_currency.py` (2),
`test_http_error_contract.py` (2), `test_ais_w2_living_gate_grove_handoff.py` (1),
`test_github_webhook_surface_inventory.py` (1), `test_canonical_browser_report.py` (1),
`test_aeas05_canonical_frontend_acceptance.py` (1) and the `test_autonomy.py` collection ERROR
(CE-01 module/package collision, sovereign-reserved). Counts are environment-dependent; only the
node identity is stable, and it is identical.

**Environment lesson, recorded because it mimics a regression.** Before
`pip install -r requirements.txt`, the same 8-file run reports **5 extra ERRORs**
(`ModuleNotFoundError: fastapi` ×3, `httpx` ×2) — 22 nodes instead of 19. A pulse that skipped the
dependency install and compared only counts would have recorded five new failures that do not exist.
Install first, then attribute by node identity.

**Other landed-tree checks at `5d60092` (read-only):**

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` line budget | **2589 / 2600** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `ForbiddenMergeAdapter().merge(...)` | raises `RuntimeError("merge is human-only")` — the §GOV-03 runtime refusal boundary still holds |
| Working tree after the run | clean (no untracked artifacts staged) |

**CI on the three heads (full 40-character SHAs):**

| Repository | Check-runs |
|---|---|
| Arkadia `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 14 success, 1 skipped, **3 failure** — `browser`, `test`, `console-contract` (identical to pulse 25) |
| sonata `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 1 success (`JVM verification`), **4 failure** — `Build Release APK` ×2, `Instrumented tests (API 34 emulator)` ×2 |
| family-safety-network `cd53cf3fa1811a6900e88b1530fe72c07222d312` | **NOT OBSERVABLE** — `403 Resource not accessible by integration` |

The red Arkadia jobs name debt already in the 19-node set (`test` -> `tests/test_http_error_contract.py`,
`console-contract` -> `src/pages/SolspireReconciliation.test.tsx`, `browser` -> the canonical render
smoke). They are pre-existing at this head, not caused by any PR — there is no open PR.

**Branch protection is UNKNOWN, not absent.** `GET /branches/<default>/protection` returned
`403 Resource not accessible by integration` in all three repositories at pulse 25; condition 10 was
therefore unverifiable then and is unverifiable now. It is moot this pulse because no PR exists, and
it is recorded as UNKNOWN rather than as a satisfied or waived condition.

**Not done, deliberately:** no PR created (§2 A-NEW-PR), no merge, no approval, no review request, no
draft promotion, no revert, no direct push to `main`, no force-push, no deployment, no acceptance
claim, no source edit in any stream. The only write is this ledger append on the existing
`docs/portfolio-weaver-ledger-01` branch, because the ledger is the mandated durable carrier and a
PR opened to carry it is prohibited.

**Next legal action:** none inside this directive — the merge backlog is empty and the trees did not
move. The highest-value first work for a directive that authorizes new PRs remains the **19-node
failing set** and the **three red Arkadia CI jobs**; both are PR-shaped changes and outside this
directive's scope. A pulse that finds 0 open PRs again should spend its budget on reproducing the
node set (cheap, decisive) rather than re-deriving the queue.

**Current fields (supersede the pulse-25 table):**

| Repository | Field | Value |
|---|---|---|
| Arkadia | Head | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` (2026-12-02T00:18:08Z) — unchanged since pulse 25 |
| Arkadia | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; landed tree sound on boot/budget/encoding/refusal boundary; 19-node failing set reproduced exactly |
| Arkadia | Latest tested SHA | `5d60092` — full suite 18F/5202P/22S/2xfail/1E (334.9 s); node ids `0233a9a1…` (19 nodes) |
| Arkadia | CI | 3 red jobs (`browser`, `test`, `console-contract`) — pre-existing debt, no PR to attribute them to |
| sonata | Head | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` (2026-12-01T14:13:09Z) — unchanged since pulse 25 |
| sonata | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; JVM verification green; APK/emulator red (not reproduced in this sandbox — no Android SDK) |
| family-safety-network | Head | `cd53cf3fa1811a6900e88b1530fe72c07222d312` (2026-12-01T14:17:35Z) — unchanged since pulse 25 |
| family-safety-network | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; CI state **NOT OBSERVABLE** with this credential |
| All three | Branch protection | **UNKNOWN** — `403` on the protection API; not verifiable with this credential |

---

### Pulse 27 — 2026-12-03T11:06Z — directive `PORTFOLIO-WEAVER-MERGE-2026-12-01-03` (D2-AMENDED-2026-12-01-01)

**Identity.** `gh auth status` -> `GH_TOKEN`, `gh api user` -> `Arkadia-Oversoul-Prism` (shared org
account). Every PR in all three repositories is authored by this login, so an approval from it is
self-approval and void (§1.3); §3A is the only waiver path and it covers Arkadia docs/tests only.
No approval was posted, no review requested, no draft promoted.

**Reconstruction — three independent methods per repository, all agreeing on 0 open:**

| Repository | Default branch | Head SHA | Head committed | Open PRs (REST / `gh pr list` / GraphQL) | Merged lifetime | Closed unmerged | Open issues (excl PRs) |
|---|---|---|---|---|---|---|---|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0 / 0 / 0** | 606 | 139 | 10 |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0 / 0 / 0** | 16 | 0 | 1 |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0 / 0 / 0** | 24 | 0 | 2 |

Open issues are enumerated, not merged: Arkadia `#748, #732, #590, #453, #402, #345, #269, #209,
#77, #7`; sonata `#1`; FSN `#30, #22`. None is a PR, so none is a merge candidate under this
directive. (`#22`'s subject — a test for the request-time TLS guard — appears to have been repaired
by merged PR #23; the issue is still open. Recording an issue's state is not closing it.)

**Disposition: BACKLOG_EXHAUSTED. Zero eligible PRs; zero merges performed; zero §3A evaluations.**
No PR exists to evaluate against §3's ten conditions, so the exemption path had no candidate.

**Reconciliation against pulse 26 — no drift.** All three default-branch heads are **byte-identical**
to pulse 26's recorded heads ~8 h later. No PR was opened, merged, closed or reopened in the
interval. The only Arkadia ref movement since pulse 26 is pulse 26's own ledger push to
`docs/portfolio-weaver-ledger-01` (`pushed_at` 2026-12-03T03:18:05Z), which is the recording
surface, not engineering progress. `pushed_at` is unchanged at 03:18:05Z as of this pulse.

**Governance observation — re-measured, recorded, not adjudicated.** Pulse 25 recorded the merge
wave that emptied the backlog; this pulse re-derived it rather than inheriting it. The 70 Arkadia
PRs merged between 2026-12-01T12:52Z and 2026-12-02T00:18:08Z carry **0 reviews of any state and 0
APPROVED reviews** (read per-PR from `pulls/<n>/reviews`, 70/70 measured). Classified by changed
file path against §3A **A2/A3 only** (A5/A6 not evaluated): **14** are docs/tests-only, **56** are
outside the exemption's scope — e.g. #758 (`.github/workflows/arkadia-engineering-scheduler.yml`,
`pytest.ini`, `weaver/*`), #759 and #757 (`web/arkadia_console/**`), #755
(`scripts/cp10_mutation_boundary_policy.py`), #754 (`mie-android/**` + two workflows), #756
(`.gitignore`). Under this directive those required an independent approval (§3.5) and could not
have used §3A. This describes merges that already landed; it is not an action of this pulse. No
revert was attempted — a revert is a PR-shaped change (§2 A-NEW-PR).

**Landed-tree verification — read-only, Arkadia `5d60092`:**

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` line budget | **2589 / 2600** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `ForbiddenMergeAdapter().merge(...)` | raises `RuntimeError("merge is human-only")` — the GOV-03 runtime refusal boundary still holds |
| `tests/architecture` + `tests/test_m02a_ci_gate_integrity.py` | **91 passed** |
| `scripts/lane_state.py --check` | exit **0**, 4 guarded lanes consistent |
| Full suite | **18 failed, 5201 passed, 23 skipped, 2 xfailed, 1 error in 353.32 s** |
| Working tree after the run | clean |

**Debt set independently reproduced — exact match.** `PYTHONPATH=$PWD:$PWD/archive/legacy_python
pytest tests/ -q -rEf --continue-on-collection-errors` yields **19** failing/error nodes; sorted
unique `node - reason` lines (prefix stripped, newline-terminated) hash to
`0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d` — **identical** to pulse 26's
recorded value. Composition: `test_mission_lifecycle_adapter_contract.py` (10),
`test_prism_ui_inventory_currency.py` (2), `test_http_error_contract.py` (2),
`test_ais_w2_living_gate_grove_handoff.py` (1), `test_github_webhook_surface_inventory.py` (1),
`test_canonical_browser_report.py` (1), `test_aeas05_canonical_frontend_acceptance.py` (1), and the
`test_autonomy.py` collection ERROR (CE-01 module/package collision, sovereign-reserved).

The outcome line differs from pulse 26 by one node's classification (`5201P/23S` here vs
`5202P/22S` there); only node identity is stable, and it is identical. **Environment note repeated
because it mimics a regression:** before `pip install -r requirements.txt`, `fastapi`/`httpx`/`yaml`
are absent and the same suite reports extra `ERROR`s. Install first, then attribute by node identity.

**CI on the three heads (full 40-character SHAs):**

| Repository | Check-runs |
|---|---|
| Arkadia `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 16 success, 1 skipped, **3 failure** — `browser`, `test`, `console-contract` (unchanged since pulse 25) |
| sonata `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 1 success (`JVM verification`), **4 failure** — `Build Release APK` x2, `Instrumented tests (API 34 emulator)` x2 |
| family-safety-network `cd53cf3fa1811a6900e88b1530fe72c07222d312` | **NOT OBSERVABLE** — `403 Resource not accessible by integration` |

The red Arkadia jobs name debt already inside the 19-node set; they are pre-existing at this head
and cannot be attributed to a PR, because there is no open PR. Branch protection is **UNKNOWN**
(`403` on `branches/<default>/protection` in all three repositories) — not "absent", and not
"satisfied". It is moot this pulse because no PR exists.

**Not done, deliberately:** no PR created (§2 A-NEW-PR), no merge, no approval, no review request,
no draft promotion, no revert, no direct push to `main`, no force-push, no deployment, no acceptance
claim, no source edit in any stream, no issue closed. The only write is this ledger append on the
existing `docs/portfolio-weaver-ledger-01` branch, because the ledger is the mandated durable
carrier and a PR opened to carry it is prohibited.

**Next legal action:** none inside this directive — the merge backlog is empty and the trees did not
move. The highest-value first work for a directive that authorizes new PRs remains the **19-node
failing set** and the **three red Arkadia CI jobs**; both are PR-shaped and outside this directive's
scope.

**Current fields (supersede the pulse-26 table):**

| Repository | Field | Value |
|---|---|---|
| Arkadia | Head | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` (2026-12-02T00:18:08Z) — unchanged since pulse 25 |
| Arkadia | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; landed tree sound on boot/budget/encoding/refusal boundary/lane consistency; 19-node failing set reproduced exactly |
| Arkadia | Latest tested SHA | `5d60092` — full suite 18F/5201P/23S/2xfail/1E (353.32 s); node ids `0233a9a1…` (19 nodes) |
| Arkadia | CI | 3 red jobs (`browser`, `test`, `console-contract`) — pre-existing debt, no PR to attribute them to |
| Arkadia | Governance | 70 PRs merged 2026-12-01T12:52Z–2026-12-02T00:18Z with 0 reviews; 56/70 outside §3A A2/A3 scope (path-only) |
| sonata | Head | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` (2026-12-01T14:13:09Z) — unchanged since pulse 25 |
| sonata | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; JVM verification green; APK/emulator red (not reproduced here — no Android SDK) |
| family-safety-network | Head | `cd53cf3fa1811a6900e88b1530fe72c07222d312` (2026-12-01T14:17:35Z) — unchanged since pulse 25 |
| family-safety-network | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; CI state **NOT OBSERVABLE** with this credential |
| All three | Branch protection | **UNKNOWN** — `403` on the protection API; not verifiable with this credential |

### Pulse 28 — 2026-12-03T12:06Z — directive `PORTFOLIO-WEAVER-MERGE-2026-12-01-03` (D2-AMENDED-2026-12-01-01)

**Identity.** `gh auth status` -> `GH_TOKEN`; `gh api user` -> `Arkadia-Oversoul-Prism` (shared org
account). Every PR in all three repositories is authored by this login, so an approval from it is
self-approval and void (§1.3). §3A is the only waiver path and it covers Arkadia docs/tests only. No
approval was posted, no review requested, no draft promoted, no PR created.

**Reconstruction — three independent methods per repository, all agreeing on 0 open.**

| Repository | Default branch | Head SHA | Head committed | Open PRs (REST / `gh pr list` / search) | Open issues |
|---|---|---|---|---:|---:|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0 / 0 / 0** | 10 |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0 / 0 / 0** | 1 |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0 / 0 / 0** | 2 |

**Disposition: BACKLOG_EXHAUSTED. Zero eligible PRs; zero merges performed; zero §3A evaluations.**
No PR exists to evaluate against §3's ten conditions.

**Reconciliation against pulse 27 — no drift.** All three default-branch heads are **byte-identical**
to pulse 27's recorded heads ~1 h later. No PR was opened, merged, closed or reopened in the
interval. The only Arkadia ref movement is pulse 27's own ledger push (`pushed_at`
2026-12-03T11:17:38Z), which is the recording surface, not engineering progress.

**Correction to pulse 27 — FSN CI *is* observable, and it is failing.** Pulse 27 recorded FSN
"CI state **NOT OBSERVABLE** with this credential". The `/commits/<sha>/check-runs` endpoint does
return `403 Resource not accessible by integration`, but `/actions/runs?branch=main` is readable with
the same credential and returns the workflow conclusions. Live evidence therefore supersedes the
pulse-27 row: **`FSN CI` is `failure` on `cd53cf3f`**, and on six consecutive pushes before it.
Recording "not observable" where a sibling endpoint answers is the same class of error as reading a
`403` as "no branch protection" — the boundary is per-endpoint, not per-credential.

### §1 NEW MEASUREMENT — default-branch gate health across all three streams

Pulses 25–27 measured the **Arkadia Python suite** on the landed tree. They did not measure the
**workflow-level gate health of the default branches**, and that is where this pulse's evidence is.
Measured read-only from `actions/runs` and `commits/<sha>/check-runs` at the heads above:

| Stream | Red workflow at the current head | Classification |
|---|---|---|
| Arkadia | `Prism Console Contract` (`console-contract`) | **real, pre-existing** — jsdom `window.matchMedia is not a function` in `src/pages/SolspireReconciliation.test.tsx` (3 nodes). Red since 2026-12-01T19:14Z, i.e. before #758. |
| Arkadia | `economic-seam-engine` (`test`) | **real, pre-existing** — the 19-node set in §3 (two `test_http_error_contract.py` nodes). |
| Arkadia | `.github/workflows/mie-studio-android.yml` | **environment** — Android toolchain job; no failed-log assertion extractable. |
| Arkadia | `Canonical Render Browser Smoke` (push) | **transient** — `page.goto: Timeout 60000ms exceeded` on `/`, 8/9 routes passed. Superseded: run `47040760275` (`workflow_dispatch`, **same** `head_sha` `5d60092`) is `completed/success` at 2026-12-03T05:11Z. |
| sonata | `Build Sonata APK` (push **and** dispatch) | **real — the canonical branch does not compile.** See §2. |
| family-safety-network | `FSN CI` | **real — divergent migration graph.** See §2. |

### §2 Two canonical branches are broken, both by merge composition

**(a) Sonata `feature/sonata-tts-app` does not compile — merge-loss, proved against both parents.**
`app/src/main/kotlin/com/arkadia/sonata/MainActivity.kt` references `savingNarration`, `saveScope`,
`narrationEngine`, `libraryScope`, `libraryStore`, `unplayablePaths` and `libraryPlayer` and declares
**none** of them; `:app:compileDebugKotlin` fails with 24 `Unresolved reference` errors. The merge
that produced it is a state present in **neither** parent:

| Revision | `savingNarration` mentions | property declarations |
|---|---:|---:|
| parent 1 `f6ca206` (s4 feature) | 4 | **3** |
| parent 2 `86ffa80` (s1 tier-truth, merge of #9) | 0 | 0 |
| merge `80cda8d` (2026-12-01T13:42:12Z) | 3 | **0** |

The resolution kept parent 1's *usages* and took parent 2's *declaration block*. No commit after
`80cda8d` touches the file, so the break has been on the canonical branch since 13:42Z on 2026-12-01.
**`Sonata CI` cannot catch it by construction:** `ci/run-ci.sh` job 1 is documented as "the
Android-independent sources of `app/src`", so `MainActivity.kt` (Android-dependent) is never
compiled by the gate that is green. Only `build-apk.yml` compiles it, and that job is red.

**(b) FSN `main` cannot migrate — two Alembic heads.** `backend/alembic/versions/` contains **two**
`0003` migrations, both branching from `0002_retention_idx`:

| File | `revision` | `down_revision` |
|---|---|---|
| `0003_audit_immutability.py` | `0003_audit_immu` | `0002_retention_idx` |
| `0003_user_erasure_identity.py` | `0003_erasure_identity` | `0002_retention_idx` |

`alembic upgrade head` therefore exits 255 with `Multiple head revisions are present`, and
`Backend tests (PostgreSQL + PostGIS)` fails before running a test. The second head arrived with the
merge of PR **#27** (`475e9ac`, `fsn/f2-erasure-identity-revocation-01`); the first with the F5
append-only-audit work (`cac9e66`). This is a merge-composition defect: each PR was correct against
its own base, and the composition is what has two heads.

### §3 Landed-tree verification — read-only, Arkadia `5d60092`

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` line budget | **2589 / 2600** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `tests/architecture` + `tests/test_m02a_ci_gate_integrity.py` | **91 passed** |
| `scripts/lane_state.py --check` | exit **0**, 4 guarded lanes consistent, 0 deferred |
| Targeted 8-file debt reproduction | **18 failed, 72 passed, 1 error** in 2.20 s |
| Failing/error **node set** | **19 nodes**, ids sha256 `0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d` |

The 19-node fingerprint is an **exact** match to pulses 25, 26 and 27 (`0233a9a1…`), independently
re-derived here by the targeted 8-file run rather than inherited from the ledger. Dependencies were
installed (`pip install -r requirements.txt`) **before** measuring, per pulse 26's recorded lesson
that skipping the install injects five phantom `ModuleNotFoundError` ERRORs.

### §4 Merge-gate integrity — re-measured, recorded, not adjudicated

The merge wave that emptied the backlog continued to land PRs that do not satisfy §3.6. Measured
per-PR at the **exact head SHA** via `commits/<sha>/check-runs`:

| PR | Red checks on its own head at merge |
|---|---|
| #746 | none (all green) |
| #747 | `native-arkadia-golden-workflow` (live external provider) |
| #752 | `console-contract`, `test` |
| #755 | none (all green) |
| #756 | `console-contract`, `test` |
| #757 | `beta-beta-01-english`, `bundle-beta-evidence`, `console-contract` |
| #759 | `console-contract`, `test` |
| #758 | `console-contract`, `test` |

**Five of the last eight merges** carried at least one red check at the head that was merged, and
**#758** — which modified `weaver/execution_adapter.py` (the merge-refusal boundary), `pytest.ini`,
`.github/workflows/arkadia-engineering-scheduler.yml` and `web/arkadia_console/**` — was merged with
`test` and `console-contract` both red, and is outside §3A's scope on A2/A3 alone. This is a
description of merges that already landed, not an action of this pulse; no revert was attempted (a
revert is a PR-shaped change, §2 A-NEW-PR).

### §5 Structural consequence — §3.6 is currently unsatisfiable for two gates

`console-contract` and `test` are red **on `main` itself**, so they cannot be made green by any PR
that is merely correct against its base. A future Arkadia PR touching `web/arkadia_console/**` or
`api/**` therefore cannot satisfy §3.6 for those gates until the landed debt is repaired, and the
last eight merges show the observed response was to merge with them red rather than to repair them.
**Repairing any of the four defects in §1 requires a PR, and §2 A-NEW-PR forbids an agent from
opening one.** The disposition is therefore `HUMAN_DECISION_REQUIRED`, with the four defects named
precisely enough to be repaired without re-deriving them:

| # | Defect | Minimal repair |
|---|---|---|
| 1 | Arkadia `SolspireReconciliation.test.tsx` — `window.matchMedia` absent in jsdom | add a `matchMedia` stub to the console test setup |
| 2 | Arkadia `test_http_error_contract.py` — inventory disagrees with source (`api/lab_routes.py` 5 new, `api/main.py`/`api/plan_routes.py` stale) | update the recorded inventory to the measured disclosures |
| 3 | Sonata `MainActivity.kt` — 3 property declarations lost by merge `80cda8d` | restore the declaration block from parent `f6ca206` |
| 4 | FSN `alembic/versions` — `0003_audit_immu` and `0003_erasure_identity` both from `0002_retention_idx` | add a merge migration, or re-parent one `0003` |

**Next legal action for the next pulse:** re-derive all three heads and the open-PR count (expect
`BACKLOG_EXHAUSTED` again unless a human opens or re-opens a PR). Do **not** open a PR to repair
§5 defects, and do not read a green `Sonata CI` as evidence that Sonata compiles — it does not
compile the Android-dependent sources.

**Not measured this pulse, and not presented as this pulse's observation:** the full Arkadia suite
(the targeted 8-file run reproduces the same 19 nodes and is the cheaper oracle), Sonata's remaining
draft bodies, FSN's issue-level acceptance criteria, and the Vercel/provider boundary.

### Pulse 29 — 2026-12-03T16:11Z — directive `PORTFOLIO-WEAVER-MERGE-2026-12-01-03` (D2-AMENDED-2026-12-01-01)

**Identity.** `gh auth status` -> `GH_TOKEN`; `gh api user` -> `Arkadia-Oversoul-Prism` (shared org
account). Every PR in all three repositories is authored by this login, so an approval from it is
self-approval and void (§1.3). §3A is the only waiver path and it covers Arkadia docs/tests only. No
approval was posted, no review requested, no draft promoted, no PR created.

**Reconstruction — three independent methods per repository, all agreeing on 0 open:**

| Repository | Default branch | Head SHA | Head committed | Open PRs (REST / `gh pr list` / search) | Open issues (excl. PRs) |
|---|---|---|---|---:|---:|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0 / 0 / 0** | 10 |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0 / 0 / 0** | 1 |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0 / 0 / 0** | 2 |

Open issues are enumerated, not merged: Arkadia `#7, #77, #209, #269, #345, #402, #453, #590, #732,
#748`; sonata `#1`; FSN `#22, #30`. None is a PR, so none is a merge candidate under this directive.

**Disposition: BACKLOG_EXHAUSTED. Zero eligible PRs; zero merges performed; zero §3A evaluations.**
§3's ten conditions are vacuous with no PR to evaluate, and the D2 exemption had no candidate, so
its per-pulse cap of four was unused. Nothing was merged, promoted or approved.

**Reconciliation against pulse 28 — no drift over ~4 h.** All three default-branch heads are
**byte-identical** to pulse 28's recorded heads. No PR was opened, merged, closed or reopened in the
interval. The only Arkadia ref movement is pulse 28's own ledger push
(`pushed_at` 2026-12-03T12:15:47Z, branch head `f4a49f99`), which is the recording surface, not
engineering progress.

**Landed-tree verification — read-only, Arkadia `5d60092`:**

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` line budget | **2589 / 2600** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `ForbiddenMergeAdapter().merge(...)` | raises `RuntimeError("merge is human-only")` — the GOV-03/GOV-04 runtime refusal boundary still holds |
| `tests/architecture` + `tests/test_m02a_ci_gate_integrity.py` | **91 passed** in 2.16 s |
| `scripts/lane_state.py --check` | exit **0**, 4 guarded lanes consistent, 0 deferred |
| Targeted 8-file debt reproduction | **18 failed, 72 passed, 1 error** in 2.12 s |
| Failing/error **node set** | **19 nodes**, ids sha256 `0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d` |

The 19-node fingerprint is an **exact** match to pulses 25, 26, 27 and 28, independently re-derived
here rather than inherited. Dependencies were installed (`pip install -r requirements.txt`) **before**
measuring, per pulse 26's recorded lesson that skipping the install injects phantom
`ModuleNotFoundError` ERRORs.

**Fingerprint convention stated, because it changes the hash.** The recorded value is the sha256 of
the **newline-joined, sorted, unique node ids with no trailing newline**. Appending one trailing
newline to the same 19 ids yields `65b5c8a8395824387987a429441654083798048381baefb5654b3dc6a05a2a43`
— a convention difference, not a change in debt. (Measured both this pulse.) Composition unchanged:
`test_mission_lifecycle_adapter_contract.py` (10), `test_prism_ui_inventory_currency.py` (2),
`test_http_error_contract.py` (2), `test_ais_w2_living_gate_grove_handoff.py` (1),
`test_github_webhook_surface_inventory.py` (1), `test_canonical_browser_report.py` (1),
`test_aeas05_canonical_frontend_acceptance.py` (1), and the `test_autonomy.py` collection ERROR
(CE-01 module/package collision, sovereign-reserved).

**Canonical-branch defects re-verified at the live heads — not inherited from pulse 28.**

*(a) Sonata `feature/sonata-tts-app` still does not compile.* Precise declaration scan of
`app/src/main/kotlin/com/arkadia/sonata/MainActivity.kt` at `ad9a2089`, matching
`^\s*(private|internal)?\s*(lateinit\s+)?(val|var)\s+<name>\b`:

| Identifier | References | Declarations |
|---|---:|---:|
| `savingNarration` | 3 | **0** |
| `saveScope` | 2 | **0** |
| `narrationEngine` | 4 | **0** |
| `libraryScope` | 2 | **0** |
| `libraryStore` | 2 | **0** |
| `unplayablePaths` | 2 | **0** |
| `libraryPlayer` | 3 | **0** |

*(b) FSN `main` still cannot migrate — two Alembic heads.* `backend/alembic/versions/` at
`cd53cf3f` holds `0003_audit_immutability.py` (`revision = "0003_audit_immu"`,
`down_revision = "0002_retention_idx"`) and `0003_user_erasure_identity.py`
(`revision = "0003_erasure_identity"`, `down_revision = "0002_retention_idx"`). Two revisions share
one parent, so `alembic upgrade head` has multiple heads.

**CI at the three heads (full 40-character SHAs):**

| Repository | Check-runs |
|---|---|
| Arkadia `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 16 success, 1 skipped, **3 failure** — `browser`, `test`, `console-contract` |
| sonata `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 1 success (`JVM verification`), **4 failure** — `Build Release APK` x2, `Instrumented tests (API 34 emulator)` x2 |
| family-safety-network `cd53cf3fa1811a6900e88b1530fe72c07222d312` | **`FSN CI` failure**, and failure on the six consecutive pushes before it (`09c4560e`, `6e29c0d6`, `67d1c00b`, `8bb3b080`, `475e9ac7`), read from `/actions/runs?branch=main`; `/commits/<sha>/check-runs` still returns `403 Resource not accessible by integration` |

The Arkadia red jobs name debt already inside the 19-node set; they are pre-existing at this head
and cannot be attributed to a PR, because there is no open PR.

**Governance spot-check — re-measured, not re-adjudicated.** PR #758 merged 2026-12-02T00:18:08Z
from head `1fb93793979c432ad3a3cf86c1cd17eab07ba5b8` carries **0 reviews** and, at that exact head,
both `console-contract` and `test` were **red**. This reproduces the pulse-27/28 finding on one PR
rather than inheriting the aggregate; the full 70-PR sweep was not re-run this pulse.

**Branch protection.** `branches/<default>/protection` returns `403 Resource not accessible by
integration` in all three repositories — **UNKNOWN**, not "absent" and not "satisfied". Repository
rulesets are readable for Arkadia (**0**) and sonata (**0**); FSN's endpoint returns `403` (private
repository, plan limit). Moot this pulse because no PR exists.

**Merge-gate consequence, recorded not repaired.** §3.6 remains unsatisfiable for `console-contract`
and `test` while they are red on `main` itself: a future PR cannot make them green merely by being
correct against its base. Repairing that, or either canonical-branch defect, requires a PR, and
§2 A-NEW-PR forbids an agent from opening one. Disposition for those four defects is
`HUMAN_DECISION_REQUIRED`; their minimal repairs were named in pulse 28 §5 and did not change.

**Not done, deliberately:** no PR created (§2 A-NEW-PR), no merge, no approval, no review request,
no draft promotion, no revert, no direct push to `main`, no force-push, no deployment, no acceptance
claim, no source edit in any stream, no issue closed. The only write is this ledger append on the
existing `docs/portfolio-weaver-ledger-01` branch, because the ledger is the mandated durable
carrier and a PR opened to carry it is prohibited.

**Not measured this pulse, and not presented as this pulse's observation:** the full Arkadia suite
(the targeted 8-file run reproduces the identical 19 nodes and is the cheaper oracle), Sonata's
draft bodies, FSN's issue-level acceptance criteria, and the provider/deployment boundary.

**Next legal action:** none inside this directive — the merge backlog is empty and no tree moved.
A later pulse re-derives the three heads and the open-PR count (expect `BACKLOG_EXHAUSTED` until a
human opens or re-opens a PR), and does not open a repair PR.

**Current fields (supersede the pulse-28 table):**

| Repository | Field | Value |
|---|---|---|
| Arkadia | Head | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` (2026-12-02T00:18:08Z) — unchanged since pulse 25 |
| Arkadia | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; boot/budget/encoding/refusal-boundary/lane checks sound; 19-node failing set reproduced exactly (`0233a9a1…`) |
| Arkadia | CI | 3 red jobs (`browser`, `test`, `console-contract`) — pre-existing debt, no PR to attribute them to |
| sonata | Head | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` (2026-12-01T14:13:09Z) — unchanged since pulse 25 |
| sonata | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; canonical branch does not compile (7 identifiers, 0 declarations); `Build Release APK` and `Instrumented tests` red |
| family-safety-network | Head | `cd53cf3fa1811a6900e88b1530fe72c07222d312` (2026-12-01T14:17:35Z) — unchanged since pulse 25 |
| family-safety-network | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; `FSN CI` red (dual Alembic heads); `check-runs` 403 but `actions/runs` observable |
| All three | Branch protection | **UNKNOWN** — `403` on the protection API; rulesets 0 / 0 / 403 |
| All three | Merges this pulse | **0** — no PR existed to evaluate |

**Addendum to pulse 29 — canonical runtime revision measured after the entry above was written
(2026-12-03T16:13Z).** The entry's "not measured" list named the provider/deployment boundary; a
read-only probe was then taken, so that item is superseded by this measurement:

| Probe | Result |
|---|---|
| `GET https://arkadia-qzu4.onrender.com/api/version` | HTTP **200**, `schema arkadia.version/v1` |
| `source_revision` | **`5d60092ab235e49fe59600d9c121b6f2a62c2eba`** — identical to `main` |
| `revision_source` / `revision_conflict` | `RENDER_GIT_COMMIT` / **false** |
| `canonical_deployment` | `one_reconciled_deployment` (ADR-016) |

Source-to-runtime consistency therefore **holds at this revision**. It is recorded as an
`OBSERVED` read-only revision match and nothing more: the endpoint's own `verification_note` states
that revision metadata is necessary evidence, not proof of correct application behaviour, and this
pulse performed **no** browser or UI verification, so production acceptance remains **NOT CLAIMED**.

---

### Pulse 30 — 2026-12-03T17:06Z — directive `PORTFOLIO-WEAVER-MERGE-2026-12-01-03` (D2-AMENDED-2026-12-01-01)

**Identity.** `gh auth status` -> `GH_TOKEN`; `gh api user` -> `Arkadia-Oversoul-Prism` (shared org
account). Every PR in all three repositories is authored by this login, so an approval from it is
self-approval and void (§1.3); §3A is the only waiver path and it covers Arkadia docs/tests only. No
approval was posted, no review requested, no draft promoted, no PR created.

**Reconstruction — three independent methods per repository, all agreeing on 0 open:**

| Repository | Default branch | Head SHA | Head committed | Open PRs (REST / `gh pr list` / GraphQL) | Merged lifetime | Closed unmerged | Open issues (excl. PRs) |
|---|---|---|---|---|---:|---:|---:|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0 / 0 / 0** | 606 | 139 | 10 |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0 / 0 / 0** | 16 | 0 | 1 |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0 / 0 / 0** | 24 | 0 | 2 |

Open issues are enumerated, not merged: Arkadia `#7, #77, #209, #269, #345, #402, #453, #590, #732,
#748`; sonata `#1`; FSN `#22, #30`. None is a PR, so none is a merge candidate under this directive.
The 139 Arkadia closed-unmerged PRs are historical: the most recently **closed** unmerged one is
`#567` at **2026-10-27T09:21:04Z**, more than five weeks before the merge wave that emptied the queue.
There is therefore no recently-blocked PR to revisit under §0.

**Disposition: BACKLOG_EXHAUSTED. Zero eligible PRs; zero merges performed; zero §3A evaluations.**
§3's ten conditions are vacuous with no PR to evaluate, and the D2 exemption had no candidate, so its
per-pulse cap of four was unused. Nothing was merged, promoted or approved.

**Reconciliation against pulse 29 — no drift over ~1 h.** All three default-branch heads are
**byte-identical** to pulse 29's recorded heads. No PR was opened, merged, closed or reopened in the
interval. The only Arkadia ref movement is pulse 29's own ledger push (`426fc02e`, 2026-12-03T16:13:30Z),
which is what Arkadia's `pushed_at` `2026-12-03T16:13:31Z` names — the recording surface, not
engineering progress.

*Correction to this pulse's own first reading.* The unexplained `pushed_at` was first attributed to
the two `evidence/eden-ops-02-orphan-*` tags. Enumerating **all 801** branch tips by committed date
(one GraphQL sweep) shows the newest tip is `docs/portfolio-weaver-ledger-01` itself at
2026-12-03T16:13:30Z, and the next is `main` at 2026-12-02T00:18:08Z; the tags point at 2026-09-28
commits documented in `docs/architecture/EDEN-OPS-02_IMPLEMENTATION.md`. The branch push explains the
timestamp and the tag hypothesis does not. No unreferenced engineering branch was pushed today.

**Landed-tree verification — read-only, Arkadia `5d60092`:**

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` line budget | **2589 / 2600** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `tests/architecture` + `tests/test_m02a_ci_gate_integrity.py` | **91 passed** in 2.18 s |
| `scripts/lane_state.py --check` | exit **0**, 4 guarded lanes consistent, 0 deferred |
| `ForbiddenMergeAdapter().merge(...)` | raises `RuntimeError("merge is human-only")` — the GOV-03/GOV-04 runtime refusal boundary still holds |
| Targeted 8-file debt reproduction | **18 failed, 72 passed, 1 error** in 2.15 s |
| Failing/error **node set** | **19 nodes**, ids sha256 `0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d` |

The 19-node fingerprint is an **exact** match to pulses 25, 26, 27, 28 and 29, independently
re-derived here rather than inherited. Dependencies were installed (`pip install -r requirements.txt`)
**before** measuring, per pulse 26's recorded lesson that skipping the install injects phantom
`ModuleNotFoundError` ERRORs. Fingerprint convention unchanged: sha256 of the newline-joined, sorted,
unique node ids with **no** trailing newline (the same 19 ids with one trailing newline hash to
`65b5c8a8…`, reproduced again this pulse). Composition unchanged:
`test_mission_lifecycle_adapter_contract.py` (10), `test_prism_ui_inventory_currency.py` (2),
`test_http_error_contract.py` (2), `test_ais_w2_living_gate_grove_handoff.py` (1),
`test_github_webhook_surface_inventory.py` (1), `test_canonical_browser_report.py` (1),
`test_aeas05_canonical_frontend_acceptance.py` (1), and the `test_autonomy.py` collection ERROR
(CE-01 module/package collision, sovereign-reserved).

**Canonical-branch defects re-verified at the live heads — not inherited from pulse 29.**

*(a) Sonata `feature/sonata-tts-app` still does not compile.* Declaration scan of
`app/src/main/kotlin/com/arkadia/sonata/MainActivity.kt` at `ad9a2089` (1128 lines), matching
`^\s*(private|internal)?\s*(lateinit\s+)?(val|var)\s+<name>\b`:

| Identifier | References | Declarations |
|---|---:|---:|
| `savingNarration` | 3 | **0** |
| `saveScope` | 2 | **0** |
| `narrationEngine` | 4 | **0** |
| `libraryScope` | 2 | **0** |
| `libraryStore` | 2 | **0** |
| `unplayablePaths` | 2 | **0** |
| `libraryPlayer` | 3 | **0** |

*(b) FSN `main` still cannot migrate — two Alembic heads.* `backend/alembic/versions/` at `cd53cf3f`
holds `0003_audit_immutability.py` (`revision = "0003_audit_immu"`,
`down_revision = "0002_retention_idx"`) and `0003_user_erasure_identity.py`
(`revision = "0003_erasure_identity"`, `down_revision = "0002_retention_idx"`). Two revisions share one
parent, so `alembic upgrade head` has multiple heads.

**CI at the three heads (full 40-character SHAs):**

| Repository | Check-runs |
|---|---|
| Arkadia `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | **16 success, 1 skipped, 3 failure** — `browser`, `test`, `console-contract` |
| sonata `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | **1 success** (`JVM verification`), **4 failure** — `Build Release APK` x2, `Instrumented tests (API 34 emulator)` x2 |
| family-safety-network `cd53cf3fa1811a6900e88b1530fe72c07222d312` | **`FSN CI` failure**, and failure on the three consecutive pushes before it (`09c4560e`, `6e29c0d6`, `67d1c00b`), read from `/actions/runs?branch=main`; `/commits/<sha>/check-runs` still returns `403 Resource not accessible by integration` |

The Arkadia red jobs name debt already inside the 19-node set; they are pre-existing at this head and
cannot be attributed to a PR, because there is no open PR.

**Governance spot-check — re-measured, not re-adjudicated.** PR `#758` was merged
2026-12-02T00:18:08Z by `Arkadia-Oversoul-Prism` from head `1fb93793979c432ad3a3cf86c1cd17eab07ba5b8`
and carries **0 reviews and 0 APPROVED reviews**. At that exact head, `test` and `console-contract`
were both **red**. This reproduces the pulse-27/28/29 finding on one PR rather than inheriting the
aggregate; the full 70-PR sweep was not re-run this pulse. No revert was attempted — a revert is a
PR-shaped change (§2 A-NEW-PR).

**Branch protection.** `branches/<default>/protection` returns **403 Resource not accessible by
integration** in all three repositories — **UNKNOWN**, not "absent" and not "satisfied". Rulesets read
**0** for Arkadia and sonata; FSN's ruleset endpoint returns `403` (private repository, plan limit).
Moot this pulse because no PR exists.

**Production runtime — OBSERVED revision match, acceptance NOT CLAIMED.** Read-only
`GET https://arkadia-qzu4.onrender.com/api/version` -> HTTP **200**, `schema arkadia.version/v1`,
`canonical_deployment one_reconciled_deployment`, `source_revision
5d60092ab235e49fe59600d9c121b6f2a62c2eba` (identical to `main`), `revision_source
RENDER_GIT_COMMIT`, `revision_conflict false`. Source-to-runtime consistency holds at this revision.
The endpoint's own `verification_note` states that revision metadata is necessary evidence, not proof
of correct application behaviour; this pulse performed **no** browser or UI verification, so
production acceptance remains **NOT CLAIMED**.

**Merge-gate consequence, recorded not repaired.** §3.6 remains unsatisfiable for `console-contract`
and `test` while they are red on `main` itself: a future PR cannot make them green merely by being
correct against its base. Repairing that, or either canonical-branch defect, requires a PR, and
§2 A-NEW-PR forbids an agent from opening one. Disposition for those four defects is
`HUMAN_DECISION_REQUIRED`; their minimal repairs were named in pulse 28 §5 and did not change:

| # | Defect | Minimal repair |
|---|---|---|
| 1 | Arkadia `SolspireReconciliation.test.tsx` — `window.matchMedia` absent in jsdom | add a `matchMedia` stub to the console test setup |
| 2 | Arkadia `test_http_error_contract.py` — inventory disagrees with source (`api/lab_routes.py` 5 new, `api/main.py`/`api/plan_routes.py` stale) | update the recorded inventory to the measured disclosures |
| 3 | Sonata `MainActivity.kt` — 3 property declarations lost by merge `80cda8d` | restore the declaration block from parent `f6ca206` |
| 4 | FSN `alembic/versions` — `0003_audit_immu` and `0003_erasure_identity` both from `0002_retention_idx` | add a merge migration, or re-parent one `0003` |

**Not done, deliberately:** no PR created (§2 A-NEW-PR), no merge, no approval, no review request, no
draft promotion, no revert, no direct push to `main`, no force-push, no deployment, no acceptance
claim, no source edit in any stream, no issue closed. The only write is this ledger append on the
existing `docs/portfolio-weaver-ledger-01` branch, because the ledger is the mandated durable carrier
and a PR opened to carry it is prohibited.

**Not measured this pulse, and not presented as this pulse's observation:** the full Arkadia suite
(the targeted 8-file run reproduces the identical 19 nodes and is the cheaper oracle), Sonata's draft
bodies, FSN's issue-level acceptance criteria, and any UI/browser rendering of the canonical origin.

**Next legal action:** none inside this directive — the merge backlog is empty and no tree moved. A
later pulse re-derives the three heads and the open-PR count (expect `BACKLOG_EXHAUSTED` until a human
opens or re-opens a PR), and does not open a repair PR.

**Current fields (supersede the pulse-29 table):**

| Repository | Field | Value |
|---|---|---|
| Arkadia | Head | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` (2026-12-02T00:18:08Z) — unchanged since pulse 25 |
| Arkadia | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; boot/budget/encoding/refusal-boundary/lane checks sound; 19-node failing set reproduced exactly (`0233a9a1…`) |
| Arkadia | CI | 3 red jobs (`browser`, `test`, `console-contract`) — pre-existing debt, no PR to attribute them to |
| Arkadia | Runtime | `/api/version` **OBSERVED** `source_revision == main`; production acceptance **NOT CLAIMED** |
| sonata | Head | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` (2026-12-01T14:13:09Z) — unchanged since pulse 25 |
| sonata | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; canonical branch does not compile (7 identifiers, 0 declarations); `Build Release APK` and `Instrumented tests` red |
| family-safety-network | Head | `cd53cf3fa1811a6900e88b1530fe72c07222d312` (2026-12-01T14:17:35Z) — unchanged since pulse 25 |
| family-safety-network | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; `FSN CI` red (dual Alembic heads); `check-runs` 403 but `actions/runs` observable |
| All three | Branch protection | **UNKNOWN** — `403` on the protection API; rulesets 0 / 0 / 403 |
| All three | Merges this pulse | **0** — no PR existed to evaluate |

---

### Pulse 31 — 2026-12-03T18:05Z — directive `PORTFOLIO-WEAVER-MERGE-2026-12-01-03` (D2-AMENDED-2026-12-01-01)

**Identity.** `gh api user` -> `Arkadia-Oversoul-Prism` (shared org account); no other login was
used. Every PR in all three repositories is authored by this login, so an approval from it would be
self-approval and void (§1.3). No approval was posted, no review requested, no draft promoted, no PR
created, no merge executed, no branch protection touched.

**Reconstruction — three independent enumerations per repository, all agreeing on 0 open:**

| Repository | Default branch | Head SHA | Head committed | Open PRs (REST / `gh pr list` / GraphQL) | Merged lifetime | Closed unmerged | Open issues (excl. PRs) |
|---|---|---|---|---|---:|---:|---:|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0 / 0 / 0** | 606 | 139 | 10 |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0 / 0 / 0** | 16 | 0 | 1 |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0 / 0 / 0** | 24 | 0 | 2 |

Open issues are enumerated rather than counted: Arkadia `#7, #77, #209, #269, #345, #402, #453,
#590, #732, #748`; sonata `#1`; FSN `#22, #30`. None is a pull request, so none is a merge candidate
under this directive. `relational-substrate` — a fourth visible repository, outside §2's three
streams — also holds **0** open PRs.

*Correction to pulse 30's own sentence.* It named `#567` (closed 2026-10-27T09:21:04Z) as "the most
recently **closed** unmerged" Arkadia PR. `#567` is the most recently *updated*; the most recently
*closed* unmerged PR is **`#576`, closed 2026-10-27T10:30:12Z**. The conclusion is unchanged — the
newest closed-unmerged PR is still more than five weeks older than the 2026-12-01/02 merge wave — but
the number was wrong and is corrected here rather than inherited.

**Disposition: BACKLOG_EXHAUSTED. Zero eligible PRs; zero merges; zero §3A evaluations.** §3's ten
conditions are vacuous with no PR to evaluate, and the D2 cap of four was unused. There is no
recently-blocked open PR to revisit under §0: every PR in all three repositories is merged or closed,
and no PR was opened in the ~1 h since pulse 30.

**Reconciliation against pulse 30 — no drift.** All three default-branch heads are **byte-identical**
to pulse 30's recorded heads. The only ref movement is pulse 30's own ledger push `faaef447`
(2026-12-03T17:16:12Z) on `docs/portfolio-weaver-ledger-01`; a full **801-branch** sweep by committed
date (one GraphQL pass) shows it is the newest tip, the next being `main` at 2026-12-02T00:18:08Z. No
unreferenced engineering branch was pushed between pulses.

**Landed-tree verification — read-only, re-derived at Arkadia `5d60092` this pulse (not inherited):**

| Check | Result |
|---|---|
| `python -m py_compile api/main.py` | OK |
| `api/main.py` line budget | **2589 / 2600** |
| `AGENTS.md` Cyrillic codepoints | **0** |
| `tests/architecture` + `tests/test_m02a_ci_gate_integrity.py` | **91 passed** in 2.13 s |
| `scripts/lane_state.py --check` | exit **0**; 4 guarded lanes consistent, 0 deferred; snapshot base `bb19aabd` vs current `5d60092a` |
| `ForbiddenMergeAdapter().merge()` | raises `RuntimeError("merge is human-only")` — runtime refusal boundary holds |
| Targeted 8-file debt reproduction | **18 failed, 72 passed, 1 error** in 2.15 s |
| Failing/error **node set** | **19 nodes**, ids sha256 `0233a9a1fb6ffa985149d6b60fe52077f8d6f7dd7d37fa794a49856a6afd759d` |

The 19-node fingerprint is an **exact** match to pulses 25–30, re-derived here rather than inherited.
Dependencies were installed (`pip install -r requirements.txt`; pytest 9.2.0, PyYAML present)
**before** measuring, per pulse 26's recorded lesson. Fingerprint convention unchanged: sha256 of the
newline-joined, sorted, unique node ids with **no** trailing newline. Composition unchanged:
`test_mission_lifecycle_adapter_contract.py` (10), `test_prism_ui_inventory_currency.py` (2),
`test_http_error_contract.py` (2), `test_ais_w2_living_gate_grove_handoff.py` (1),
`test_github_webhook_surface_inventory.py` (1), `test_canonical_browser_report.py` (1),
`test_aeas05_canonical_frontend_acceptance.py` (1), and the `test_autonomy.py` collection ERROR
(CE-01 module/package collision, sovereign-reserved).

**Canonical-branch defects re-verified at the live heads this pulse.**

*(a) Sonata `feature/sonata-tts-app` `ad9a2089` still does not compile.* Declaration scan of
`app/src/main/kotlin/com/arkadia/sonata/MainActivity.kt` (**1129** lines by `count("\n")+1`; pulse 30
recorded 1128 by a different counting convention), matching
`^\s*(private|internal)?\s*(lateinit\s+)?(val|var)\s+<name>\b`:

| Identifier | References | Declarations |
|---|---:|---:|
| `savingNarration` | 3 | **0** |
| `saveScope` | 2 | **0** |
| `narrationEngine` | 4 | **0** |
| `libraryScope` | 2 | **0** |
| `libraryStore` | 2 | **0** |
| `unplayablePaths` | 2 | **0** |
| `libraryPlayer` | 3 | **0** |

*(b) FSN `main` `cd53cf3f` still cannot migrate — two Alembic heads.* The version graph was re-parsed
from the live contents API: `0001_initial` (down `None`), `0002_retention_idx` (down
`0001_initial`), `0003_audit_immu` (down `0002_retention_idx`), `0003_erasure_identity` (down
`0002_retention_idx`). Two revisions share one parent, so `alembic upgrade head` has multiple heads.

**CI at the three heads (full 40-character SHAs):**

| Repository | Check-runs |
|---|---|
| Arkadia `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | **16 success, 1 skipped, 3 failure** — `browser`, `test`, `console-contract` |
| sonata `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | **1 success** (`JVM verification`), **4 failure** — `Build Release APK` x2, `Instrumented tests (API 34 emulator)` x2 |
| family-safety-network `cd53cf3fa1811a6900e88b1530fe72c07222d312` | `check-runs` **403 Resource not accessible by integration**; `/actions/runs?branch=main` shows `FSN CI` **failure** at `cd53cf3f` and at the four preceding pushes (`09c4560e`, `6e29c0d6`, `67d1c00b`, `8bb3b080`) |

The Arkadia red jobs name debt already inside the 19-node set; they are pre-existing at this head and
cannot be attributed to a PR, because there is no open PR.

**Governance spot-check — re-measured, not re-adjudicated.** PR `#758` was merged
2026-12-02T00:18:08Z by `Arkadia-Oversoul-Prism`, merge commit `5d60092ab2` (== `main`), head
`1fb9379397`, base `a257562f8c`, and carries **0 reviews and 0 APPROVED reviews**. At that exact head
`test` and `console-contract` were both red. This reproduces the pulse-27–30 finding on one PR; the
full 70-PR sweep was not re-run this pulse. No revert was attempted — a revert is a PR-shaped change
(§2 A-NEW-PR).

**Branch protection.** `branches/<default>/protection` returns **403 Resource not accessible by
integration** in all three repositories — **UNKNOWN**, not "absent" and not "satisfied". Rulesets read
**0** for Arkadia and **0** for sonata; FSN's endpoint returns **403** ("Upgrade to GitHub Pro or make
this repository public"). Moot this pulse because no PR exists.

**Production runtime — OBSERVED revision match, acceptance NOT CLAIMED.** Read-only
`GET https://arkadia-qzu4.onrender.com/api/version` -> HTTP **200** (2026-12-03T18:10:19Z,
`server: cloudflare`, `x-render-origin-server: uvicorn`), `schema arkadia.version/v1`,
`canonical_deployment one_reconciled_deployment`, `source_revision
5d60092ab235e49fe59600d9c121b6f2a62c2eba` (identical to `main`), `revision_source
RENDER_GIT_COMMIT`, `revision_conflict false`. Source-to-runtime consistency therefore holds at this
revision. The endpoint's own `verification_note` states that revision metadata is "necessary evidence
of source-to-runtime consistency; it is not proof of correct application behaviour and is not
deployment acceptance"; this pulse performed **no** browser or UI verification, so production
acceptance remains **NOT CLAIMED**. (A first fetch in this pulse returned an empty body and was
discarded rather than reported; the recorded result is the one whose headers and payload were both
read.)

**Merge-gate consequence, recorded not repaired.** §3.6 remains unsatisfiable for `console-contract`
and `test` while they are red on `main` itself: a future PR cannot make them green merely by being
correct against its base. Repairing that, or either canonical-branch defect, requires a PR, and §2
A-NEW-PR forbids an agent from opening one. Disposition for those four defects is
`HUMAN_DECISION_REQUIRED`; their minimal repairs were named in pulse 28 §5 and did not change:

| # | Defect | Minimal repair |
|---|---|---|
| 1 | Arkadia `SolspireReconciliation.test.tsx` — `window.matchMedia` absent in jsdom | add a `matchMedia` stub to the console test setup |
| 2 | Arkadia `test_http_error_contract.py` — inventory disagrees with source (`api/lab_routes.py` 5 new, `api/main.py`/`api/plan_routes.py` stale) | update the recorded inventory to the measured disclosures |
| 3 | Sonata `MainActivity.kt` — 3 property declarations lost by merge `80cda8d` | restore the declaration block from parent `f6ca206` |
| 4 | FSN `alembic/versions` — `0003_audit_immu` and `0003_erasure_identity` both from `0002_retention_idx` | add a merge migration, or re-parent one `0003` |

**Not done, deliberately:** no PR created (§2 A-NEW-PR), no merge, no approval, no review request, no
draft promotion, no revert, no direct push to `main`, no force-push, no deployment, no acceptance
claim, no source edit in any stream, no issue closed. The only write is this ledger append on the
existing `docs/portfolio-weaver-ledger-01` branch, because the ledger is the mandated durable carrier
and a PR opened to carry it is prohibited.

**Not measured this pulse, and not presented as this pulse's observation:** the full Arkadia suite
(the targeted 8-file run reproduces the identical 19 nodes and is the cheaper oracle), Sonata's draft
bodies, FSN's issue-level acceptance criteria, and any UI/browser rendering of the canonical origin.

**Next legal action:** none inside this directive — the merge backlog is empty and no tree moved. A
later pulse re-derives the three heads and the open-PR count (expect `BACKLOG_EXHAUSTED` until a human
opens or re-opens a PR), and does not open a repair PR.

**Current fields (supersede the pulse-30 table):**

| Repository | Field | Value |
|---|---|---|
| Arkadia | Head | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` (2026-12-02T00:18:08Z) — unchanged since pulse 25 |
| Arkadia | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; boot/budget/encoding/refusal-boundary/lane checks sound; 19-node failing set reproduced exactly (`0233a9a1…`) |
| Arkadia | CI | 3 red jobs (`browser`, `test`, `console-contract`) — pre-existing debt, no PR to attribute them to |
| Arkadia | Runtime | `/api/version` **OBSERVED** `source_revision == main`; production acceptance **NOT CLAIMED** |
| sonata | Head | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` (2026-12-01T14:13:09Z) — unchanged since pulse 25 |
| sonata | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; canonical branch does not compile (7 identifiers, 0 declarations); `Build Release APK` and `Instrumented tests` red |
| family-safety-network | Head | `cd53cf3fa1811a6900e88b1530fe72c07222d312` (2026-12-01T14:17:35Z) — unchanged since pulse 25 |
| family-safety-network | Status | **BACKLOG_EXHAUSTED.** 0 open PRs; `FSN CI` red (dual Alembic heads); `check-runs` 403 but `actions/runs` observable |
| All three | Branch protection | **UNKNOWN** — `403` on the protection API; rulesets 0 / 0 / 403 |
| All three | Merges this pulse | **0** — no PR existed to evaluate |

---

### Pulse 32 — 2026-12-03T19:05Z–19:20Z (fresh-sandbox reconstruction)

**Directive:** `PORTFOLIO-WEAVER-MERGE-2026-12-01-03`, `D2_AMENDMENT := D2-AMENDED-2026-12-01-01`.
**Identity actually used:** `Arkadia-Oversoul-Prism` (`gh api user` → that login; `GITHUB_TOKEN`,
40-char OAuth). It is also the author of every PR in all three repositories, so no approval this
pulse could have posted would be independent (§1.3).

#### §1 Reconstruction — three independent queries for the one number that matters

| Repository | Default branch | Head | Head committed | Open PRs |
|---|---|---|---|---|
| Arkadia | `main` | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` | 2026-12-02T00:18:08Z | **0** |
| sonata | `feature/sonata-tts-app` | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` | 2026-12-01T14:13:09Z | **0** |
| family-safety-network | `main` | `cd53cf3fa1811a6900e88b1530fe72c07222d312` | 2026-12-01T14:17:35Z | **0** |

`0` was not accepted from one source. Measured three ways: `GET /pulls?state=open` → `0` per
repository; `search/issues q=repo:<r> type:pr state:open` → `0` per repository; org-wide
`search/issues q=org:Arkadia-Oversoul-Prism type:pr state:open` → **0**. `relational-substrate`
(a fourth repository the account owns, outside the directive's three streams) also carries **0** open
PRs. All 25 most recently updated closed PRs in Arkadia are `merged_at != null`; no PR was closed
unmerged and left recoverable.

**Merge work this pulse: none was possible.** There is no open PR in any stream, so §3 had no subject
and §0's grant has nothing to execute. Status **BACKLOG_EXHAUSTED**, re-derived, not inherited.

#### §2 A reconstruction hazard this pulse actually hit (new, measured)

`EXECUTION_MODEL := FRESH_SANDBOX_RECONSTRUCTION`, but **the durable ledger is not on `main`.**
Measured: `main`'s `docs/control-plane/portfolio/PORTFOLIO_LEDGER.md` is **2832** lines and ends at
pulse 24, recording "65 open PRs, 0 non-draft" and base `5d5e3975`; the branch
`docs/portfolio-weaver-ledger-01` carries **3768** lines through pulse 31 (last write
2026-12-03T18:12:32Z, `80b4c8b7`). A default checkout therefore presents a **two-day-stale** ledger
whose headline number (65) is wrong by 65. This pulse read `main`'s copy first and briefly held that
stale state before finding the branch; that is the trap, recorded so the next sandbox fetches
`refs/heads/docs/portfolio-weaver-ledger-01` **before** trusting any count. Durability currently
depends on an operator remembering a branch name, which is not a property of the carrier.

#### §3 One of the three "red" Arkadia jobs is not a stable red — corrected by measurement

Pulse 31 recorded "3 red jobs (`browser`, `test`, `console-contract`)". Re-measured per check-run at
`5d60092a`, the three are **not** the same kind of red:

| Check | Check-runs at `5d60092a` | Classification |
|---|---|---|
| `browser` | **1 failure** (2026-12-02T00:22:08Z) **+ 2 success** (2026-12-02T06:13:41Z, 2026-12-03T05:12:48Z) + this pulse's dispatch | **INTERMITTENT** |
| `console-contract` | 1 run, failure (2026-12-02T00:18:34Z) | deterministic observation; not locally re-executed |
| `test` | 1 run, failure (2026-12-02T00:18:51Z) | deterministic, independently reproduced (§4) |

**Positive control for the intermittent class, run this pulse.** The workflow is dispatchable
(`workflow_dispatch` is declared), so it was dispatched at `ref=main` — a read-only observation, no
repository mutation: run **`47182591062`**, created 2026-12-03T19:13:28Z, `completed/success`.
Its verdict: `routes 9  passed 9  failed 0`, `source revision
5d60092ab235e49fe59600d9c121b6f2a62c2eba`, `PASS /`, `RESULT: PASS`, revision matched on attempt 1.
The failing run had `/` alone failing with `page.goto: Timeout 60000ms exceeded` while the other 8
routes passed; three later runs at the identical SHA render `/` fine. The `/` failure is a cold-start
timeout, not an application defect — consistent with this pulse's own cold read of `/api/version`
(38.3 s to first 200) versus `/` afterwards (200, 0.18 s, 1256 bytes). `browser` should not be carried
forward as a stable red.

#### §4 The `test` red is deterministic and was reproduced without the full suite (new)

`tests/test_http_error_contract.py` was executed in isolation by importing the module with a minimal
`pytest` stub and calling its **own** `module_disclosures()` — the same detector the assertions use,
so this is not a re-implementation:

| Module | Measured | Recorded | Verdict |
|---|---:|---:|---|
| `api/lab_routes.py` | **5** | 2 | **growth** (3 undisclosed sites) |
| `api/main.py` | **0** | 6 | **stale record** |
| `api/plan_routes.py` | **0** | 1 | **stale record** |
| `api/source_routes.py` | 1 | 2 | shrinking — allowed by the ratchet |
| `api/arkana_signal_routes.py` / `api/ceo_chat_routes.py` / `api/ims_products.py` | 2 / 1 / 1 | 2 / 1 / 1 | match |

This reproduces CI's two failing nodes exactly (`new exception-text disclosures:
{'api/lab_routes.py': 5}`; `recorded modules with no remaining disclosure: ['api/main.py',
'api/plan_routes.py']`). Attribution by blame, not by narrative: the five `api/lab_routes.py` sites
are `str(exc)` / `f"…{exc}"` handlers dated **2026-10-03, 2026-10-07 and 2026-11-26** — all older than
the record that undercounts them, so the record never described the source; the `api/main.py` and
`api/plan_routes.py` repairs landed as **#729** (2026-12-01T19:09:23Z) and **#745**
(2026-12-01T19:14:06Z) without shrinking the record. `git log -L` on the record block shows it was
last written by **#718** (`63aedd93`, 2026-12-01T18:38:33Z) and never updated since.

Two facts worth keeping separate: the **record** is stale (a test-maintenance defect), and
`api/lab_routes.py` really does return caught-exception text from **5** 5xx sites (a copy/security
defect on an authority surface in `tests/architecture/LAYER_MAP.py`, whose repair is sovereign-gated).
Fixing only the record would make the gate green while leaving the disclosure in place.

Last green main run of the `test` gate: `24b4d13e`, 2026-12-01T13:15:53Z — but the guard file itself
arrived at 18:38Z (#718), so the gate was born failing rather than regressing from a green state.

#### §5 `console-contract` — cause read from source, not re-executed

CI: `src/pages/SolspireReconciliation.test.tsx`, 3 of 8 nodes fail, `Test Files 1 failed | 10 passed`,
with `TypeError: window.matchMedia is not a function` raised in `<WorkspaceShell>`. Source read:
`web/arkadia_console/src/components/workspace/WorkspaceShell.tsx:41,44` call `window.matchMedia`
unguarded beyond `typeof window === "undefined"`; `vitest.config.ts` declares **no** `setupFiles`, so
jsdom (which does not implement `matchMedia`) supplies no stub. `SolSpirePage.tsx` was rewritten by
**#757** (`a257562f`, 2026-12-01T21:29:50Z), which is the first main run where this file fails — the
19:17 run failed a *different* step (`Verify the console contract guards`, Python-side) while its
React tests passed `10/10`.

**Not locally reproduced**: the console suite needs `pnpm install`; this pulse did not install it.
Classification: **OBSERVED-IN-CI + SOURCE-CAUSED**, not locally executed. Do not upgrade it to
"reproduced" without running vitest.

#### §6 Canonical-branch defects at the two non-Arkadia heads (re-measured, unchanged)

| Repository | Check-runs at head | Reading |
|---|---|---|
| sonata `ad9a2089` | `JVM verification` **1 success**; `Build Release APK` **2 failure**; `Instrumented tests (API 34 emulator)` **2 failure** | unchanged since pulse 25 |
| family-safety-network `cd53cf3f` | commit `check-runs` → **403**; `actions/runs?branch=main` → `FSN CI` **failure** at `cd53cf3f` and at the five preceding pushes | unchanged; observable through runs, not check-runs |

Pulse 31's canonical-branch findings (sonata `MainActivity.kt` 7 identifiers with 0 declarations; FSN
dual Alembic heads `0003_audit_immu` and `0003_erasure_identity`) were **not re-derived this pulse**
and are not restated as this pulse's observation.

#### §7 Production — revision observed, routes rendered, acceptance still NOT CLAIMED

`GET /api/version` → HTTP **200** after **38.29 s** (cold), `source_revision
5d60092ab235e49fe59600d9c121b6f2a62c2eba` (== `main`), `revision_source RENDER_GIT_COMMIT`,
`revision_conflict false`. `GET /` with a browser `Accept` → HTTP **200**, 0.18 s, 1256 bytes of SPA
shell. The dispatched smoke (§3) then rendered **9/9 routes** at that revision. This is the first
pulse in the 27–32 sequence to perform a **UI/runtime observation** rather than a revision probe
only; it still does not constitute production acceptance, because rendering is not acceptance.

#### §8 Branch inventory (informational; not a merge backlog)

`git fetch origin '+refs/heads/*:refs/remotes/origin/*'` then `rev-list --count origin/main..<ref>`
→ **537** remote branches carry commits not on `main` (largest: 144
`integration/eaa-dispatch-readonly-evidence-current-main`). **Ahead is not unmerged content** — many
are squash-merged or superseded, and the content-addressed oracle
(`scripts/pr_integration_oracle.py`) was **not** run this pulse. Recorded only so a future pulse does
not mistake a branch count for a queue.

#### §9 Merge-gate consequence (recorded, not repaired)

§3.6 remains unsatisfiable for `test` and `console-contract` while they are red on `main` itself: a
future PR cannot make them green by being correct against its base. Every repair needs a change:
`test` needs the record reconciled **and** the `api/lab_routes.py` disclosures addressed (authority
surface → sovereign); `console-contract` needs a `matchMedia` stub in the console test setup.
§2 A-NEW-PR forbids an agent from opening one, and no open PR exists to attach the change to, so both
are **HUMAN_DECISION_REQUIRED**. Branch protection stayed **UNKNOWN** this pulse —
`branches/<default>/protection` → **403 Resource not accessible by integration** in all three
repositories; Arkadia and sonata rulesets `0`, FSN rulesets `403`. UNKNOWN is not "absent" and is not
"satisfied".

#### §10 Not done, deliberately

No merge, no approval, no review request, no draft→ready promotion, no revert, no force-push, no
direct push to `main`, no PR opened, no source edit in any stream, no deployment, no acceptance claim,
no issue closed, no branch deleted. One non-repository write: a read-only `workflow_dispatch` of the
existing browser-smoke workflow at `ref=main` (§3), disclosed here because it creates a CI run. The
only content write is this ledger append on the existing `docs/portfolio-weaver-ledger-01` branch.

#### §11 Current fields (supersede the pulse-31 table)

| Repository | Field | Value |
|---|---|---|
| Arkadia | Head | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` (2026-12-02T00:18:08Z) — unchanged since pulse 25 |
| Arkadia | Status | **BACKLOG_EXHAUSTED.** 0 open PRs (3 independent queries) |
| Arkadia | CI | `browser` **INTERMITTENT** (1F/2P at this SHA, dispatch 3P); `test` **deterministic red** (reproduced §4); `console-contract` **red, source-caused** (§5) |
| Arkadia | Runtime | `/api/version` 200 → `source_revision == main`; smoke `47182591062` 9/9 routes PASS; acceptance **NOT CLAIMED** |
| sonata | Head | `ad9a2089dcf4b42f3f0d6decaa5082f3a50154c9` — unchanged |
| sonata | Status | **BACKLOG_EXHAUSTED.** 1 success / 4 failure check-runs |
| family-safety-network | Head | `cd53cf3fa1811a6900e88b1530fe72c07222d312` — unchanged |
| family-safety-network | Status | **BACKLOG_EXHAUSTED.** `FSN CI` red; check-runs 403 |
| All three | Branch protection | **UNKNOWN** (403) |
| All three | Merges this pulse | **0** — no PR existed to evaluate |

**Next legal action:** none inside this directive. A later pulse re-derives the three heads and the
open-PR count (expect `BACKLOG_EXHAUSTED` until a human opens or re-opens a PR), must fetch the
ledger branch before trusting any count (§2), and must not open a repair PR. The two Arkadia red
gates stay open as `HUMAN_DECISION_REQUIRED` with the minimal repairs named in §9.
