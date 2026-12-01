# Cycle 54 — the batch packet gains a gate axis, and the first run refutes its own name

Workstream: `ARK-OPS-CONTINUOUS-001`. Directive: `PORTFOLIO-WEAVER-2026-11-26-01`,
pulse 5. Repository: `Arkadia-Oversoul-Prism/Arkadia`. Branch:
`feat/pr-batch-reconcile-001` (PR #733, draft).

Two different things are both called "base" here and they must not be conflated:

- the PR's **base SHA** as `GET /pulls/733` reports it: `fd0a4fdc081064b2074aab9e17b4c7841736dd9f`;
- the **current `main`** at the time of this pulse: `8f746f9eab6df51733f6d43c8bab26af63eb6471`.

This document first wrote "Base: `main` `8f746f9e`", which presents the second fact as the
first. The attribution comparison for this PR ran against `fd0a4fdc081064b2074aab9e17b4c7841736dd9f`, and the live packet's 7
distinct base SHAs span both values.

Authority: read-only. No merge, no deployment, no acceptance, no PR state change. This
document is evidence, not authorization.

## 1. The defect

`scripts/pr_batch_reconcile.py` builds a queue-wide evidence packet over every open PR.
Its `classification` is a single ladder, and the ladder's first rung is:

```python
if row["draft"]:
    row["classification"] = "DRAFT_OWNER_ACTION"
```

Measured on the live queue at `2026-11-29T13:13Z`: **65 open PRs, 65 drafts**, so
`classification_counts == {"DRAFT_OWNER_ACTION": 65}`. One ladder cannot carry two
independent facts. The packet reported, 65 times, the one fact the reviewer already knew
(these are drafts) and said nothing about the fact the reviewer needs: **is this head red
because of its own diff, or because the tree underneath it is red?**

Two narrower defects sat behind that:

1. `_checks()` reduced each check-run to its *conclusion string*. `unknown_or_non_success`
   was `["FAILURE", "FAILURE", ...]` — a list of statuses with no names, so a queue-wide
   packet could not say *which* job failed. That is why the same question was answered by
   hand each pulse with one `gh run view` per head.
2. Nothing was compared against the PR's base SHA, so the packet could not distinguish a
   red head from a red tree. The portfolio ledger had already recorded this measurement
   being got wrong once by hand: 23 failing heads were first reported as 23 independent
   tree defects, then corrected to "one external-provider class plus one pre-existing
   Kotlin node".

## 2. The change

| surface | before | after |
|---|---|---|
| `_checks()` | conclusions only | adds `names` and `failing` (named non-success runs) |
| commit statuses | not read | `_statuses()`, contexts namespaced `status:<context>` |
| base comparison | none | `_attribute(head, base)`, cached per base SHA |
| packet | `classification_counts` | adds `attribution_counts` and `attribution_errors` |
| per-row | — | `attribution.state`, `.attributable`, `.inherited`, `.resolved`, `.base_sha` |

`_attribute` states: `GREEN`, `BASE_TREE_DEBT`, `HEAD_ONLY_NOT_BASE_DEBT`,
`ATTRIBUTION_UNPROVABLE`.

Fail-closed choices, each with a reason:

- zero check-runs on the head → `ATTRIBUTION_UNPROVABLE` (the gate never ran);
- zero check-runs on the base → `ATTRIBUTION_UNPROVABLE` (a missing baseline is not an
  empty one);
- either surface unreadable → `_gate_view()` returns `None` → `ATTRIBUTION_UNPROVABLE`
  (a failed statuses read could be hiding a red context);
- the base gate is cached per SHA: 65 heads share **7** distinct base SHAs, so the
  comparison costs 14 requests, not 130.

## 3. The first run refuted the name

The first draft called the head-only state `HEAD_ATTRIBUTABLE`. Running it against live
GitHub is what refuted that name.

Live packet, `2026-11-29T13:13Z`, `open_pr_count: 65`:

```
classification_counts : {"DRAFT_OWNER_ACTION": 65}
attribution_counts    : {"GREEN": 41, "HEAD_ONLY_NOT_BASE_DEBT": 24}
BASE_TREE_DEBT        : 0
attribution_errors    : 0
evidence_error_count  : 0
```

Reproduced at `2026-11-29T13:17Z` with identical counts.

**Zero heads were exonerated by their base tree.** So the entire discriminating power of
this axis came from "red on the head and not red on this base" — which is not a finding
against a diff. A transient failure and an external-provider failure are red only on the
head too.

The ledger's own cause read of the same heads settles it. Decomposing the 24 by failing
check-run name:

| bucket | heads |
|---|---|
| subset of `beta-beta-01-english` / `beta-beta-02-hausa` / `bundle-beta-evidence` / `native-arkadia-golden-workflow` — the live N-ATLaS external-provider class | 22 |
| `#716` `Build MIE / Sonata debug APK` — the pre-existing Kotlin node open PR #719 repairs | 1 |
| `#697` `Deployed revision is the pushed revision` — a deployment-parity check | 1 |

The oracle reproduced the hand measurement without being told the cause, and the
decomposition is the ledger's own: one external-provider class plus one pre-existing node.
`HEAD_ATTRIBUTABLE` would have been a false verdict on 24 heads.

Renamed to `HEAD_ONLY_NOT_BASE_DEBT`, and the authority note now states the contract:

> `BASE_TREE_DEBT` exonerates a red head (the same check name is red on the PR's base SHA).
> `HEAD_ONLY_NOT_BASE_DEBT` is a prompt to read the run, not a verdict on the diff: a
> transient or external-provider failure is red only on the head too.

A base comparison can **exonerate**; it cannot **convict**.

## 4. Tests

`tests/test_pr_batch_reconcile.py`: **5 passed → 15 passed**. The delta is exactly the 10
new nodes; the 5 pre-existing tests are unmodified and still pass, so nothing was weakened.

New nodes: attribution in both directions, the green case, the empty-baseline refusal
(four absence shapes), status-context namespacing, `_gate_view` fail-closed on either
missing surface, the packet-level two-drafts-differ-only-in-attribution case, base-SHA
read-once caching, head-equals-base, and the exonerate-not-convict name contract.

Live negative control — the production file reverted alone, tests kept:

```
9 failed, 5 passed
```

(the 5 passes are the pre-existing tests). Production file restored byte-identically
(`diff -q` clean), then `15 passed`.

`python -m py_compile scripts/pr_batch_reconcile.py` → clean.

## 5. Limits, stated rather than implied

- **Not wired into CI.** No workflow runs `tests/test_pr_batch_reconcile.py`; it is reached
  only by broad-suite steps, and this change adds none. That is the same
  "a guard no workflow executes is decoration" gap already recorded for other surfaces.
  Wiring it is a separate bounded change, not smuggled in here.
- **The join is by check-run name**, not by workflow path. Two workflows emitting the same
  job name would be conflated. Name is the only identity available without one extra
  request per run.
- **`classification` is unchanged.** The ladder still short-circuits on `draft`; the gate
  axis is additive so no existing consumer changes behaviour.
- **No cause read.** The packet says *which* heads need a run read; it does not read the
  run log and does not claim a cause.
- Per-commit check-runs for the other two repositories are `403` for this credential, so
  this packet is Arkadia-only by construction.

## 6. Not performed

No merge. No deployment. No PR marked ready. No branch deleted. No ledger edit — the
portfolio ledger lives in PR #744 and its cycle 53 is unaffected by this change.
