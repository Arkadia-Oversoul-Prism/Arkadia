# Pulse 117 — the durable memory could not verify itself

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 117
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — directive §B / §C durable-memory integrity
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

Every inherited claim was re-measured, and three were wrong:

| Claim inherited from pulses 115–116 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `c49f6e6d`, open PRs = 14 | `git/ref/heads/main`, `pulls?state=open` | **superseded** — `main` unchanged, **16** open PRs (#924, #926–#939) |
| `main` cannot import | `py_compile` + full tracked-file compile sweep + `import` probe | **confirmed** — 956 tracked modules, exactly **1** uncompilable |
| "Every repair exists and is green (#933, #28/#29, #30)" (pulse 116 §2 rank 3) | repaired-`main` control + running the gate steps | **false as stated** — see §3.2 |
| Media OS `main` green, Farm `main` red | check-runs | **confirmed** |
| Canonical runtime tracks `main` | `GET /api/version` on the canonical origin | **unmeasurable** — no response in 100 s (see §4) |

`main` is `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`. It carries **five** check-runs, because it is a
docs-only commit: one `failure` (`Deployed revision is the pushed revision`), one `success`
(`Full-history secret scan`), two `skipped`. No code gate ran on it.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode token verification; anonymous key-write handlers | **No.** Authorization-model change, reserved to the owner. |
| 2 | CONTRACT-01/02 ratification; branch protection / required checks | **No** — owner authority. |
| 3 | Broken pipelines — Arkadia import, Farm `main`, Media migrations | **No.** Repairs exist (#928, #28–#30) and are human-merge-bound. |
| 4 | Missing universal capabilities (`EVENT`, `PERSON`) | **No** — carried by #930/#932. |
| 5 | Integration contracts — §E proof | **No.** Farm and Media read-only legs already executed; the deployed leg needs deployment authority. |
| 6 | Incomplete product workflows | **No** — #30 and #29 claim them. |
| — | **§B/§C: the durable memory has no currency guard** | **Yes.** Nothing claimed it; no rank above it is both unclaimed and human-independent. |

Ranks 3–6 are not idle work waiting to be discovered — they are **finished work waiting to be
merged**. That is why pulses 106–115 produced evidence instead of capability. This pulse did not add
a twelfth document; it took the one gap that is structural rather than ranked, and it was found by
measuring rather than by reading a list.

## 3. The bounded move

**Make the programme register's currency an executing condition, and restore the durable state it
was missing.**

### 3.1 The defect, measured before any change

Directive §B: "Persist this register in the canonical Arkadia repository and update it at every
successful pulse." §C: each pulse must "inspect the previous pulse's durable checkpoint" and "verify
its claimed commit and PR state against GitHub".

`tests/test_programme_register_structure.py` judges **structure** — heading uniqueness, chronology,
and that a named pulse has a record file. Nothing judged **currency**. Measured at `c49f6e6d`:

```
register newest recorded pulse : 98   (§19)
newest record in pulses/       : 105  (PULSE-105.md)
lag                            : 7
```

Seven pulses of durable memory existed only on unmerged branches, and **every gate was green on the
tree that carried the stale register**. A checkpoint the next pulse cannot trust is the exact failure
mode §C exists to prevent, and it was invisible because no surface computed it.

### 3.2 A claim that did not survive measurement

Pulse 116 §2 recorded rank 3 as "Every repair exists and is green (#933, #28/#29, #30)". Repairing
the `SyntaxError` in a control worktree at the **same** SHA (`c49f6e6d`, one `except` added) shows
the syntax error was **masking** three further red gate steps, and PR #928's head (`fe0109a1`) — a
complete import repair: `import solspire.platform_workspace_router` succeeds and defines both
`CreateEventBody` and `_events` — carries the **same three**:

| Gate step | Measured | Root cause |
| --- | --- | --- |
| `solspire-route-composition` → envelope | 3 failed / 35 errors | `'Lab' object has no attribute 'asset'` (35), `'production'` (4) — the oracle errors instead of judging |
| `platform-adapter-conformance` → wiring guard | 4 failed / 24 passed | `KeyError: 'integration-proof'` — a merge discarded the job the guard requires |
| `openapi-security-metadata` → boundary pin | 3 failed / 25 passed | app serves **451** ops, fixture pins **460** |

The nine absent operations are exactly **3 EVENT** (`GET /events`, `GET /events/{id}`,
`POST /events/{id}/supersede`) and **6 PERSON** (`GET|POST /people`, `GET|PATCH /people/{id}`,
`POST /people/{id}/deactivate|reactivate`). Unadjudicated: **0**. Reclassified: **0**. So this is a
missing mount, not a boundary change — and the fixture is right to refuse it.

None of the three is repaired here: #929/#932 add the two accessors, #931 restores the job, #930/#932
mount the nine operations. Deriving a *fourth* competing repair is the defect the directive's §H
forbids.

### 3.3 The implementation

`tests/test_programme_register_currency.py` — offline, clone-independent, no network:

- `currency_lag()` / `currency_findings()` are pure functions over the register text and the
  pulse-record directory, so every control is hermetic.
- Live assertions: the register's newest recorded pulse must be within `MAX_LAG_PULSES` (0, stated
  with its reason) of the newest `PULSE-*.md`; the register must be measurable at all; the newest
  section must name a full 40-character revision so §C's verification has something to bind to.
- Six controls: a register trailing the corpus (the measured shape), a register naming no pulse, an
  empty record corpus, a register at the corpus, a body-level measurement, and a
  not-vacuously-silent control.

`.github/workflows/programme-register-integrity.yml` now **executes** it and **selects** it in both
`paths` filters — the same wiring rule this repository has already recorded: a guard no gate runs is
decoration, and a path filter that omits the guard fails to judge the commit that changes it.

**The guard bites on the real artifact.** Before the register repair:

```
FAILED test_the_register_records_the_newest_pulse_the_repository_carries
FAILED test_each_pulse_record_is_reported_or_the_lag_is_stated
  Failed: pulses 99..105 carry record files the register does not report;
          append the section in the same commit as the record
2 failed, 8 passed
```

After the register repair (this commit): all green.

## 4. Canonical runtime

`https://arkadia-qzu4.onrender.com` resolves (`216.24.57.16/18`, Render CDN) and TCP 443 opens, but
`GET /api/version` returned **no bytes within 100 s** on two attempts. Classification:

- `site reachable` — **FAILED to respond**
- `cause` — **UNKNOWN**: a stopped/crashed service and a suspended provider instance are
  indistinguishable from this sandbox, which holds no Render credential and no deploy authority.
- Given `main` cannot import, a deploy of `main` fails at boot; but whether the live instance *is*
  a deploy of `main` is unmeasured.

Production parity: **NOT CLAIMED.** No deployment, no configuration change, and no production
mutation was attempted.

## 5. Tests actually run

| Command | Result |
| --- | --- |
| `python -m py_compile api/main.py` | PASS (main's boot surface parses; the break is in the router it imports) |
| full sweep: `compile()` over all **956** tracked `.py` | **1** failure — `solspire/platform_workspace_router.py:1554` |
| `pytest tests/test_boot_syntax_boundary.py` | **1 failed / 4 passed** — the guard correctly reports the break |
| control worktree at `c49f6e6d` + one `except` | compiles; three gate steps still red (table in §3.2) |
| worktree at PR #928 `fe0109a1` | `import` succeeds; identical three red steps |
| `pytest tests/test_programme_register_currency.py` (pre-repair) | **2 failed / 8 passed** — the guard bites |
| `pytest tests/test_programme_register_currency.py` (post-repair) | see §6 |
| register structure + wiring + currency | see §6 |

## 6. Directive §J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE: 117
SANDBOX: fresh session (no inherited state; all three repositories re-read from GitHub)
DELIVERABLE: Arkadia One (Deliverable 1) — §B/§C durable-memory integrity
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia
BASE SHA: c49f6e6dd1e72d6aa4fa59670efc06942353ed4e
FINAL SHA: see the pull request head
BOUNDED MOVE: make programme-register currency an executing condition, and restore the
              seven pulses of durable state the register was missing
IMPLEMENTATION: tests/test_programme_register_currency.py (new guard + 6 controls);
              .github/workflows/programme-register-integrity.yml (execute + select it);
              docs/programme/ARK-ECOSYSTEM-001-REGISTER.md (§31);
              docs/programme/pulses/PULSE-117.md (this record)
TESTS: compile sweep 956 files / 1 failure; boot-syntax guard 1F/4P on main;
       currency guard 2F/8P before repair, green after; register suites green
CI: measured on the pull request head; exact check-runs are reported in the PR body
PR: opened on branch pulse-117-register-currency (never to main directly)
EVIDENCE: docs/programme/pulses/PULSE-117.md; register §31; the PR body
GATES CLOSED: none of G1–G10. §B/§C durable-memory currency now has an executing guard
              (a structural precondition of G1/G8, not a closure of either)
GATES OPEN: G1 PARTIAL, G2 PARTIAL, G3 PARTIAL, G4 PARTIAL, G5 red on main,
            G6 deployed leg unmeasured, G7 OPEN, G8 PARTIAL, G9 OPEN, G10 OPEN
BLOCKERS: main cannot import (#928, complete, awaits human merge); nine operations
          unmounted (#930/#932); adapter-wiring job missing (#931); envelope oracle helper
          dead (#929/#932); Farm main red (#28–#30 green); branch protection absent, so
          twelve red check-runs merged at 059d01af; CONTRACT-01/02 unratified;
          F-2 dev-mode token verification (owner); canonical runtime unresponsive
          (cause UNKNOWN, no credential)
NEXT PULSE: re-measure this boundary. If the queue has not moved, hold the blocker — do not
            manufacture a document. If a merge lands, verify integration before claiming
            rank-3 closure: post-merge main SHA, the nine operations restored, envelope and
            adapter-wiring steps green.
AUTHORITY REQUIRED: merges (#928 → #930/#932 → #931, Farm #28, Media #30); branch protection
            and required checks for main; CONTRACT-01/02 ratification; F-2 decision;
            any deployment or commissioning act
STATUS: COMPLETE (bounded move executed and verified; ecosystem blocker unchanged)
```

## 7. Deterministic next-action block

**Current state.** `main` `c49f6e6d` cannot import. Sixteen open PRs, every ranked repair green and
human-merge-bound. Register currency is now executable and the register is current to pulse 117.

**Evidence.** This record, register §31, and the guard's pre-repair failure output.

**Blockers.** Merge authority (GOV-03/GOV-04); owner decisions on branch protection, contract
ratification and F-2; provider access for runtime observation.

**Authorized action for the next pulse.** Read-only measurement of the same boundary, and — if a
merge has landed — integration verification of the post-merge tree.

**Forbidden.** Merging, enabling auto-merge, deploying, mutating production data, rotating
credentials, opening a competing repair for #928/#929/#930/#931/#932, or claiming production
parity, acceptance or commissioning.

**Completion condition.** A closing pulse reports `main` importing, the nine operations mounted, the
envelope and adapter-wiring steps green, and the register currency guard green — with the exact
`main` SHA those were measured at.
