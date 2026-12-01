# Cycle 57 — the portfolio ledger was stale by its own oracle, and both "blocked" repositories moved anyway

**Directive:** `PORTFOLIO-WEAVER-2026-11-26-01`
**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Measured:** 2026-11-30T03:05–03:12Z, pulse 8
**Authority:** read-only observation plus a ledger refresh. No merge, no deployment, no acceptance, no PR state change, no sonata or FSN branch touched.
**Arkadia base:** `main` @ `8f746f9eab6df51733f6d43c8bab26af63eb6471`
**PR:** #744 (`gate-hygiene/portfolio-state-ledger-01`)

## Why this cycle exists

The directive requires a durable ledger and makes the fairness rule read it. Cycle 56 left the
ledger dated `2026-11-30T00:11:57Z`. This pulse re-derived the portfolio from live GitHub state
before selecting anything, as §2 requires, and the ledger failed its own freshness oracle.

## The measured defect: six oracle findings

```
$ python scripts/portfolio_state.py --check --verify-live
FINDING Arkadia-Oversoul-Prism/sonata: pushed_at recorded '2026-11-29T19:17:58Z' but live is '2026-11-30T02:18:23Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/sonata: last_progress_at recorded '2026-11-29T19:17:58Z' but live is '2026-11-30T02:18:23Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/family-safety-network: pushed_at recorded '2026-11-29T10:11:56Z' but live is '2026-11-30T01:11:31Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/family-safety-network: last_progress_at recorded '2026-11-29T10:11:56Z' but live is '2026-11-30T01:11:31Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/Arkadia: pushed_at recorded '2026-11-29T16:21:25Z' but live is '2026-11-30T00:19:07Z'; the ledger is stale
FINDING Arkadia-Oversoul-Prism/Arkadia: last_progress_at recorded '2026-11-29T16:21:25Z' but live is '2026-11-30T00:19:07Z'; the ledger is stale
```

Exit code `1`. All three rows were stale, so the fairness rule was reading three clocks that no
longer described the repositories.

## Live state re-derived (GET only)

| repository | default branch | head | open pulls | drafts | pushed_at |
|---|---|---|---:|---:|---|
| `sonata` | `feature/sonata-tts-app` | `7c4e6a64e39e` | 5 | 5 | `2026-11-30T02:18:23Z` |
| `family-safety-network` | `main` | `18c729735fd4` | 15 | 15 | `2026-11-30T01:11:31Z` |
| `Arkadia` | `main` | `8f746f9eab6d` | 65 | 65 | `2026-11-30T00:19:07Z` |

`sonata` and `family-safety-network` default branches were **read, not assumed** — sonata's default
branch is not `main`.

## Both blocked repositories received a real push after their block was dated

The block on both was dated `2026-11-30T00:11:57Z`. Both repositories pushed afterwards.

**sonata** — `#9` advanced `2b1c5533` → `21bbcd24` with two commits:

```
39644dee4b  2026-11-30T02:15:25Z  test(s1): guard the onResume wiring that the S4 draft also edits
21bbcd248b  2026-11-30T02:18:19Z  docs(s1): record the onResume guard and the measured queue composition
```

All five sonata drafts still report `0` reviews (`GET /pulls/{9,10,11,12,13}/reviews`). The default
branch head is unchanged since `2026-11-26T17:52:36Z`.

**family-safety-network** — only `#31` moved by push:

```
#31  60fc3414fb  2026-11-30T01:11:30Z  test(f0): re-measure the composed queue at fifteen drafts, #33 included
#27  0e9f66f05b  2026-11-28T07:11:43Z  (unchanged head)
#12  cac9e66147  2026-11-26T11:12:41Z  (unchanged head)
```

`#27` and `#12` reported `updated_at` around `2026-11-30T01:12Z` with **no new head commit**, so that
movement is a comment/edit event. This is exactly the `updated_at` trap the ledger's clock docstring
refuses to read, and it is why the clock is `pushed_at`: had the clock been `updated_at`, two
repositories would have appeared to progress when nothing was pushed.

Issue `#30` was re-read in full: `open`, `0` comments, still `HUMAN_DECISION_REQUIRED`.

## Selection, re-derived

`next: Arkadia-Oversoul-Prism/Arkadia -- oldest verified last_progress_at among 1 unblocked
repositories of 3 (2026-11-30T00:19:07Z)`.

Arkadia is selected on two independent grounds that happen to agree: it is the only unblocked
repository, **and** it also holds the oldest clock (`00:19:07Z` against sonata `02:18:23Z` and FSN
`01:11:31Z`). The selection therefore does not depend on the block classification being right.

## Cadence versus the guard window, measured

The directive's `CADENCE` is `HOURLY`. The gap between the previous block attestation
(`2026-11-30T00:11:57Z`) and this pulse (`03:08Z`) is **2h56m**, already outside
`PULSE_BLOCK_MAX_AGE` (`2h`). Consequence: at the observed cadence, **every** pulse must re-attest
both blocks or the selection guard refuses them. That is the guard working as designed —
re-derivation cannot be inherited — but a missed hour becomes a re-attestation requirement rather
than a silent reuse of an old block. Recorded, not repaired: shortening the window would weaken the
guard and lengthening it would let a stale block pass.

## Oracle polarity controls (the repair is not a claim)

A guard that prints a finding and then exits `0` is not a guard, so the oracle was driven in both
directions on the same tree:

| control | command | result |
|---|---|---|
| **negative** — stale state | `--check --verify-live` with sonata's `pushed_at`/`last_progress_at` forced back to `2026-11-29T19:17:58Z` | `FINDING …the ledger is stale`, **exit 1** |
| **positive** — offline cannot see live | `--check` on that same stale state | `portfolio state PASS`, exit 0 |
| **post-repair** | `--check` and `--check --verify-live` on the refreshed tree | `PASS` / `PASS`, exit 0 / exit 0 |

The middle row is the load-bearing one: the offline check is *supposed* to pass on a stale tree,
because it has no network. A repair that made it red would have broken the split the ledger is built
on. The state file was restored byte-identically after the negative control.

## What changed

- `docs/control-plane/openhands/hourly-weaver/portfolio-state.json` — re-derived by
  `scripts/portfolio_state_refresh.py --write`. Every field is measured; nothing typed by hand.
- `docs/control-plane/openhands/hourly-weaver/portfolio-cursor.json` — both blocks re-attested with
  `blocked_at` = this pulse, the measured post-block pushes recorded against each, and the
  cadence/guard-window finding recorded on the Arkadia row.

No test was added. The ledger's invariants are already pinned by
`tests/test_portfolio_state_ledger.py`; a test asserting *this pulse's* timestamps would be a stale
pin that reddens on the next refresh, which is the defect class the repository already records.

## Verification

```
$ python -m pytest tests/test_portfolio_state_ledger.py -q
59 passed

$ python scripts/portfolio_state.py --check
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)      # exit 0

$ python scripts/portfolio_state.py --check --verify-live
portfolio state PASS (3 repositories, next: Arkadia-Oversoul-Prism/Arkadia)      # exit 0

$ printf '<evidence path>\n' | python scripts/cp10_mutation_boundary_policy.py --judge
Mutation boundary PASS (M02A legitimate-surface + constitutional denylist)       # exit 0
```

## What this cycle did NOT do

- No sonata or FSN branch was written. Both remain blocked on owner decisions, and the recorded
  divergence (pulses writing into drafts the ledger calls blocked) is **recorded, not repaired** —
  repairing it is a policy choice, not an engineering one.
- No merge, no PR marked ready, no deployment, no acceptance. All 85 open PRs across the three
  repositories are drafts with zero reviews, so GOV-04 gates 1 and 2 are unsatisfied on every one.
- The two agent-legal Arkadia units named in the cursor — a job-log layer over the cycle-54
  classifier, and a per-branch push surface that would make Arkadia's fairness clock comparable to
  the other two — were **not** started. Both add a network surface and remain proposed.
- `scripts/portfolio_state_refresh.py` remains an operator command; it needs a token that can read
  all three repositories, which a repository-scoped CI token cannot.

## Next legal task

Drain the queue through review. No agent action closes GOV-04 gates 1 and 2. The ledger's own
`next_legal_task` for Arkadia is unchanged by this cycle.

## The cause of the divergence: the hosted prompt does not carry the ledger

The divergence above is not a pulse misbehaving for no reason. `GET /api/automation/v1` was read
(no mutation) and returns **two** automations:

| id | name | state | prompt length |
|---|---|---|---|
| `6bc8f514-…` | OpenHands Hourly Weaver — Multi-Repository Bootstrap | **enabled / ACTIVE**, cron `5 * * * *` UTC | 25602 |
| `77f6e6fc-…` | Arkadia Engineering Lab — Weaver Hourly Bounded Execution | disabled / DRAFT, same cadence | 46976 |

The ACTIVE prompt names all three repositories, `portfolio` x16 and `PORTFOLIO-WEAVER` x1 — but it
contains **zero** occurrences of `portfolio_state`, `--select`, `portfolio-cursor` or
`portfolio-state.json`. The disabled draft is the older single-repository residual-recovery prompt:
it names neither `sonata` nor `family-safety-network`.

So the derived fairness selection is still **not wired** into the hosted prompt. A pulse chooses by
instruction, which is exactly why sonata and FSN received writes while this ledger called them
blocked: the ledger is not an input to the worker that is supposed to read it.

`PORTFOLIO_ACTIVATION` therefore stays **NOT CLAIMED**. No dry run of the ACTIVE prompt against the
ledger has been observed, and this pulse cannot produce one — it *was* the run, and it read the
ledger because the human-authored directive told it to, not because the automation does.

Wiring it would mean editing the ACTIVE automation's prompt to name `scripts/portfolio_state.py
--select` (and the two ledger files). That is an automation-configuration change, so it is
**proposed, not performed**: it changes what every future pulse is told to do.
