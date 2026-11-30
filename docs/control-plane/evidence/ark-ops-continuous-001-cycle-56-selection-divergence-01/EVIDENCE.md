# Cycle 56 — the ledger's recorded selection was not the pulse's executed selection

**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01`
**Contract:** `ARK-OPS-CONTINUOUS-001` (`docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`)
**Pulse:** 7 (fresh sandbox), 2026-11-30T00:05Z–00:20Z
**Selected repository:** Arkadia (see §1)
**Authority:** human sovereign. Read-only measurement plus a bounded draft-branch change to the
ledger this PR already carries. No merge, no deployment, no acceptance, no branch deletion.
`MERGE_AUTHORITY: NONE` and `DEPLOY_AUTHORITY: NONE` are unchanged.

## 1. Reconstruction (live, not inherited)

| repository | default branch | head | open pulls | open issues | `last_progress_at` |
|---|---|---|---|---|---|
| sonata | `feature/sonata-tts-app` | `7c4e6a64` | 5 (all draft, 0 reviews) | 1 | 2026-11-29T19:17:58Z |
| family-safety-network | `main` | `18c72973` | 15 (all draft) | 10 | 2026-11-29T10:11:56Z |
| Arkadia | `main` | `8f746f9e` | 65 (all draft, 0 reviews) | 10 | 2026-11-29T16:21:25Z |

Fairness: FSN carries the oldest clock and is blocked (issue #30 is
`HUMAN_DECISION_REQUIRED` — re-read in full, 0 comments, still offering three mutually
exclusive remedies — plus the #12/#27 migration predecessor and the #21×#15 §3.13
authorization sentence, which are owner decisions). Sonata is blocked on review throughput
(§3). Arkadia is the only unblocked repository and is therefore selected.

The sonata row's `blocked: true` was **not** inherited. It was re-derived, and the
re-derivation changed what the block *means* (§3).

## 2. What the ledger said, and what the pulse that followed it did

At `derived_at` `2026-11-29T16:19:26Z` the committed state recorded:

```
next: Arkadia-Oversoul-Prism/Arkadia -- oldest verified last_progress_at among 1 unblocked
repositories of 3 (2026-11-29T14:20:17Z); 2 excluded ...
```

The next observed write in the portfolio did not go there. It went to **sonata**:

| measurement | value |
|---|---|
| sonata `pushed_at` at the 16:19Z attestation | `2026-11-29T03:12:33Z` |
| sonata `pushed_at` now | `2026-11-29T19:17:58Z` |
| the commit that moved it | `2b1c5533`, committed `2026-11-29T19:17:55Z`, "fix(s1): stop a read the same way from the notification and from the screen" |
| Arkadia `pushed_at` at the 16:19Z attestation | `2026-11-29T14:20:17Z` |
| Arkadia `pushed_at` now | `2026-11-29T16:21:25Z` (head `830509f`, committed `16:21:20Z` — this branch's own cycle-55 commit) |

So between 16:19Z and 19:17Z a pulse wrote 324 added lines to sonata while the ledger named
Arkadia, and no Arkadia branch moved after 16:21Z. This is **runtime evidence for a gap the
cursor already records but had only asserted**: the derived fairness selection is not wired
into the hosted automation prompt (0 occurrences of `portfolio_state`, `--select` or
`portfolio-cursor` in it). `PORTFOLIO_ACTIVATION` stays **NOT CLAIMED**.

This pulse selected Arkadia and wrote only to Arkadia, which is *consistent* with the ledger
but is **not** proof that the automation reads it: one pulse agreeing with the arithmetic is
not the same as the arithmetic governing the pulse.

**The linkage was re-measured this pulse, not inherited.** `GET /api/automation/v1` returns two
automations: `6bc8f514` "OpenHands Hourly Weaver — Multi-Repository Bootstrap"
`enabled=true` / `state=ACTIVE` / cron `5 * * * *` / `timeout 1800`, and `77f6e6fc` "Arkadia
Engineering Lab — Weaver Hourly Bounded Execution" `enabled=false` / `state=DRAFT`. The ACTIVE
prompt is 25,602 characters and names all three repositories (`sonata` ×2,
`family-safety-network` ×2) and `PORTFOLIO-WEAVER` once — but contains **0** occurrences of
`portfolio_state`, `--select`, `portfolio-cursor` or `portfolio-state.json`. The executing
automation therefore carries the *directive* and not the *derived selection*, which is exactly
the shape that produces the divergence above. `AUTOMATION_LINKAGE` := **PARTIAL (measured)**;
`PORTFOLIO_ACTIVATION` := **NOT CLAIMED** — no dry run of a wired prompt has been observed.

## 3. The sonata block was true but mis-scoped, and that is why it was walked past

The block read "nothing in sonata was written this pulse" and its `blocked_ref` said the five
drafts "are drafts needing their owner's review and merge". The first claim is now falsified
for 16:19Z–19:17Z. The second is true but describes a **merge** block, not an absence of
writable work — and the 19:17Z commit is the evidence: implementation into an existing draft
was legal and was taken.

Re-measured so the block states what is actually true:

- 5 open pulls (`#9 2b1c5533`, `#10 f6ca2060`, `#11 60fedc62`, `#12 c7a3e09d`, `#13 eba24a80`),
  every one `draft=true` with **0** reviews (`GET /pulls/{9,10,11,12,13}/reviews` → 0 each).
- Default branch head `7c4e6a64` is unchanged since `2026-11-26T17:52:36Z`; the push went to a
  pull branch, not the default branch.
- `2b1c5533` touches 4 files (324+/4-): `SpeechService.kt`,
  `docs/SONATA_KNOWN_LIMITATIONS.md`, `docs/evidence/s1-tier-truth-001.md`, and adds
  `narration-core/src/test/kotlin/ai/sonata/validation/StopPathWiringTest.kt`.
- It touches **no** `MainActivity.kt`, so PR #751's recorded `#10 × #9` conflict hunk — measured
  on `#9` at `d77837f0` — is **not** invalidated by this commit. That was worth checking
  precisely because `#9`'s head moved; the recorded drain instruction still stands.

The corrected block therefore reads: sonata is blocked on **review throughput**, not on
writability. Five unreviewed drafts already exist, so a sixth, or a longer `#9`, adds review
burden without closing anything.

## 4. Change

Two files, both owned by this PR:

- `docs/control-plane/openhands/hourly-weaver/portfolio-cursor.json` — re-attested both
  blocks at `2026-11-30T00:11:57Z` (a block is a claim about the present, so it must be dated
  to the measurement it is attached to), corrected the sonata `blocked_ref` per §3, appended
  the pulse-7 measurement to each row's `pulse_blockers` (history preserved, nothing rewritten),
  and updated the Arkadia row's `phase`, `active_issue_or_pr` and `next_legal_task`.
- `docs/control-plane/openhands/hourly-weaver/portfolio-state.json` — **regenerated** by
  `scripts/portfolio_state_refresh.py --write` from live GitHub. Not hand-edited: every field in
  it is a measurement, which is the reason the two artefacts are kept apart.

Nothing in `scripts/` or `tests/` changed. This cycle closes a staleness and a scope defect; it
does not add a capability, so it adds no test.

## 5. Verification

**Before** (same tree, same token, committed ledger from `2026-11-29T16:19:26Z`):

```
$ python scripts/portfolio_state.py --check --verify-live ; echo exit=$?
FINDING Arkadia-Oversoul-Prism/sonata: pushed_at recorded '2026-11-29T03:12:33Z' but live is
        '2026-11-29T19:17:58Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/sonata: last_progress_at recorded '2026-11-29T03:12:33Z' but live
        is '2026-11-29T19:17:58Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/Arkadia: pushed_at recorded '2026-11-29T14:20:17Z' but live is
        '2026-11-29T16:21:25Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/Arkadia: last_progress_at recorded '2026-11-29T14:20:17Z' but live
        is '2026-11-29T16:21:25Z'; the ledger is stale
exit=1
```

**After** the re-attestation and re-derivation:

```
$ python scripts/portfolio_state_refresh.py --write
sonata: VERIFIED branch=feature/sonata-tts-app head=7c4e6a64e39e pulls=5 issues=1
        progress=2026-11-29T19:17:58Z
family-safety-network: VERIFIED branch=main head=18c729735fd4 pulls=15 issues=10
        progress=2026-11-29T10:11:56Z
Arkadia: VERIFIED branch=main head=8f746f9eab6d pulls=65 issues=10
        progress=2026-11-29T16:21:25Z
next: Arkadia-Oversoul-Prism/Arkadia -- oldest verified last_progress_at among 1 unblocked
        repositories of 3 (2026-11-29T16:21:25Z); 2 excluded ...

$ python scripts/portfolio_state.py --check ; echo exit=$?
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)
exit=0

$ python scripts/portfolio_state.py --check --verify-live ; echo exit=$?
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)
exit=0

$ python -m pytest -q tests/test_portfolio_state_ledger.py
59 passed in 0.20s
```

The pre/post contrast is the point: **same commit, same credential, 4 findings → 0**. The
`59 passed` is unchanged from cycle 54, which is what a reconciliation (rather than a
capability) should produce.

## 6. Limits

- **Arkadia's fairness clock is not comparable to the other two.** Sonata's `19:17:58Z` and
  FSN's `10:11:56Z` are pushes to **work** branches; Arkadia's `16:21:25Z` is the push of
  **this ledger branch**. Every pulse that refreshes the ledger advances Arkadia's clock, so
  the number the fairness rule reads for Arkadia measures the recording surface, not
  engineering progress. The effect is benign today — Arkadia is tie-break-last and the only
  unblocked repository — but the comparison is apples-to-oranges. Repairing it needs a
  per-branch push surface (which branch moved), not repo-level `pushed_at`; that is a new
  network surface, so it is **proposed, not performed**.
- **The divergence in §2 is detected by live drift, not by the offline guard.** The committed
  pair is self-consistent — both artefacts come from the same pulse — so no offline check over
  those two files can reveal a write that happened *after* they were committed. A candidate
  offline invariant ("`pushed_at` must not exceed `last_pulse_at`") was considered and
  **rejected as vacuous**: in a correctly attested pair the attestation always postdates the
  measurement, so the check could not fire on the defect that motivated it. Recorded so the
  next pulse does not build it.
- **`--verify-live` stays an operator command.** A repository-scoped CI `GITHUB_TOKEN` cannot
  read the other two repositories, so wiring it into `.github/workflows/portfolio-state.yml`
  would produce a permanently red step that proves nothing.
- No merge, deployment, acceptance, or PR closure is claimed. #744 remains a **draft**;
  marking it ready and merging are owner actions under GOV-04.

## 7. Next legal task

**Current state.** Portfolio reconstructed at `derived_at` `2026-11-30T00:12:38Z` (cursor
re-attested `2026-11-30T00:11:57Z`, 41 s earlier): 85 open drafts across
three repositories (65 Arkadia, 15 FSN, 5 sonata), **0 reviews on any of them**. Arkadia `main`
`8f746f9e`; sonata `feature/sonata-tts-app` `7c4e6a64`; FSN `main` `18c72973`.

**Evidence.** §1–§5 above; the re-derived ledger at
`docs/control-plane/openhands/hourly-weaver/portfolio-state.json` and its re-attested cursor.

**Blockers.** No agent action can satisfy GOV-04 gates 1 and 2 — every open PR needs its owner
to mark it ready and a human to review it. The two remaining agent-legal units both add a
network surface: (a) the job-log layer over the cycle-54 classifier (why a repository-gate job
failed), and (b) the per-branch push surface that would make Arkadia's clock comparable (§6).

**Authorized action.** Continue this PR (it owns the ledger); re-derive the state and re-attest
the cursor on every pulse; take one bounded unit per pulse.

**Forbidden actions.** Merge, mark a draft ready, deploy, force-push, delete a branch, weaken a
test, or widen the external-provider set without a measured failing run.

**Exact completion condition.** A human reviews and merges #744 (or rejects it); until then
`PORTFOLIO_ACTIVATION` remains **NOT CLAIMED** and the ledger is a reviewed artefact, not an
activated rule.
