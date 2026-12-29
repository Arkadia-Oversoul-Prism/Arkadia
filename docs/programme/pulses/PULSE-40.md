# Pulse 40 — the credential reads still answered anonymously, and a masked key is still a disclosure

**Date:** 2026-12-29
**Deliverable:** Arkadia One (Deliverable 1) — security / data integrity
**Repository changed:** `Arkadia-Oversoul-Prism/Arkadia`
**Programme record:** this repository (`Arkadia-Oversoul-Prism/Arkadia`)
**Authority:** none exercised. No merge, deployment, production data access,
credential change or acceptance. CONTRACT-01/02 remain unratified.

---

## 1. Pulse-start re-verification

Every inherited claim was re-measured from GitHub before any work.

| Claim inherited from pulse 39 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `accd44b8`, 4 open drafts (#851–#854) | `gh api .../commits/main`, `gh pr list` | **advanced** — `main` `accd44b8` (unchanged) but **5** open drafts: #851–#855 |
| Media OS `main` = `df3dd60d`, red, #20 open | `check-runs`, `gh pr list` | **confirmed** — `validate` and `Typecheck, lint, tests, build` both `failure`; #20 draft |
| Farm OS `main` = `f8e10472`, red, #14 open | same | **confirmed** — `validate` and `validate-and-test` both `failure`; #14 draft |
| #20 and #14 are complete repairs | `check-runs` at their heads | **confirmed** — #20 `c7b34c56`: 3/3 `success`; #14 `5aafa0ce`: 3/3 `success` |
| #855 (pulse 39) green | `check-runs` at `b92180b2` | **confirmed** — 20/20 `success` |

**Finding — the product mains are red with green repairs waiting on a human.** Both
product `main`s fail their own pipelines while the repair branches pass every check.
Nothing technical remains on that blocker; it is a merge decision, and directive
section F rank 3 therefore offers no eligible work this pulse.

**Finding — `main`'s programme record is now five pulses behind.** `docs/programme/pulses/`
on `main` stops at `PULSE-35.md`. `PULSE-36.md` lives only on #852, `PULSE-37.md` only
on #853, `PULSE-38.md` only on #854, `PULSE-39.md` only on #855 — and all four branches
append to the same `ARK-ECOSYSTEM-001-REGISTER.md`. This is the fourth consecutive pulse
to record that defect. It is *not* repaired here: composing four branches is a separate
bounded move whose merge is human, and this pulse's ranked work is security.

## 2. Move selection

Directive section F, applied to the measured blockers:

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security: F-1b — anonymous credential *reads*** | **Yes, and implemented** |
| 2 | CONTRACT-01 / CONTRACT-02 unratified | No — owner decision |
| 3 | Broken build pipelines: Media OS `main`, Farm OS `main` | No — repairs #20/#14 are green and unmerged; adding work would duplicate them |
| 4 | Missing universal capabilities (entities, task execution, approvals) | Yes, but a design decision precedes it |
| 5 | G6 deployed leg for both adapters | No — needs a running platform and a bearer token |
| 6 | Product acceptance suites tied to the domain lists | Larger than one pulse |
| 7 | Adapter runbook / platform recovery procedure | Yes, but documentation-only |

Rank 1 was selected. F-1b was opened by pulse 36 and deliberately left out of that
repair so the write change could be reviewed alone; it has no contract, credential or
human dependency. It is the highest-ranked eligible blocker, and it is a security
control rather than a measurement or a document.

## 3. The bounded move

**Close F-1b: no credential-reading route may answer an anonymous caller.**

### 3.1 What was actually wrong

Measured on the pre-repair tree (`evidence/pulse-40/anonymous-probe-before.txt`):

```
GET /api/keys         -> 200  the *process-global* masked Gemini list
GET /api/provider-keys-> 200  masked key per provider + env-presence flag
GET /api/tts/keys     -> 200  masked TTS key list
GET /api/keys/pool    -> 200  pool size / availability
```

The disclosure is a prefix and a suffix of a real credential plus provider
presence. Not a secret — but deployment configuration, served to anyone who can
reach the origin.

### 3.2 What changed

`api/key_routes.py` — four operations, and the module's authorization rationale
extended to reads. The rule is unchanged from the write repair: authorization
follows the **store**, not the HTTP method.

| Operation | Store | Guard |
| --- | --- | --- |
| `GET /api/keys` | per-user (`api.user_key_store`) | `require_auth`; own rows only |
| `GET /api/provider-keys` | process-global | `require_sovereign` |
| `GET /api/tts/keys` | process-global | `require_sovereign` |
| `GET /api/keys/pool` | process-global | `require_sovereign` |

`GET /api/keys` previously fell through to `api.key_manager` (the process-global
store) for an anonymous caller; that branch is gone. The optional-auth import that
the fallback needed is removed rather than left as dead code.

### 3.3 The recorded boundary

`tests/fixtures/openapi_auth_boundaries.json` — four reclassifications, no operation
added or removed:

```
GET /api/keys          optional_firebase_bearer -> firebase_bearer
GET /api/provider-keys anonymous_no_auth_guard  -> firebase_bearer_sovereign
GET /api/tts/keys      anonymous_no_auth_guard  -> firebase_bearer_sovereign
GET /api/keys/pool     anonymous_no_auth_guard  -> firebase_bearer_sovereign
```

The determinism docstring gained the step, stated as a reclassification rather than
as an inventory step, because the operation count does not move.

## 4. Tests

`evidence/pulse-40/tests.txt`:

| Suite | Result |
| --- | --- |
| `tests/test_credential_read_authorization.py` (new, 13 nodes) | **13 passed** |
| credential-write + OpenAPI + execution-authority sweep | **68 passed** |
| platform sweep (12 modules) | **150 passed, 2 skipped** |
| foundation acceptance + `tests/architecture` | **62 passed, 1 skipped** |
| gate-selection + CP10 integrity guards | **364 passed** |

The new module carries four independent detectors:

1. the four literal operations refuse an anonymous caller (**status** 401, not
   merely non-2xx — a 404 would mean the handler ran);
2. a class-level norm derived from the **live route table**: no GET in the credential
   family (`/api/keys`, `/api/provider-keys`, `/api/tts/keys`, `/api/keys/pool`,
   `/solspire/providers/keys`) may be classified `anonymous_no_auth_guard` or
   `optional_firebase_bearer`, so a credential read added later is judged too;
3. capability preservation: a member still reads their own rows, a sovereign still
   reads the masked global stores — with the *masked* value asserted present, so the
   "no full secret" assertion cannot pass on an empty body;
4. the detector's own negative control, fed the four pre-repair boundary shapes.

**Negative control** (`evidence/pulse-40/negative-control.txt`): reverting only
`api/key_routes.py` to its pre-repair blob reddens **10 of 13** nodes; restoring the
file returns 13 passed. The three that stay green are the two capability tests and
the detector control — exactly the nodes that must be indifferent to the defect.

**One defect this pulse found in its own work, and the gate that caught it.** The
first draft placed the reproducible probe at `docs/programme/evidence/pulse-40/probe_reads.py`.
`tests/architecture/test_layer_boundaries.py` classified it as layer 5 (Constitution)
importing layer 1 (`api`) and failed. The probe moved to
`scripts/ao_credential_read_probe.py`, beside the existing
`scripts/ao_mutation_auth_probe.py`; `tests/architecture` is 11 passed. The initial
"62 passed" reading was taken *before* the file existed, which is why the same
command later reported 1 failed — recorded because a count that changes without a
code change is a claim about when it was measured, not a flake.

## 5. CI

PR **#856**, head `eda7ea42ec5475a9463bb8e57d684e09021111ab` (base
`security/credential-route-authorization-01` `a4870a0a`): **17/17 check-runs
`completed/success`** — `evidence/pulse-40/ci-at-head.txt`.

| Check | Result |
| --- | --- |
| `security-metadata` | **success** — the gate that runs the OpenAPI boundary pin this pulse re-pinned |
| `test` | **success** — the CP10 broader-regression job, which executes `test_m02a_ci_gate_integrity.py` |
| `boot-syntax`, `architecture-budget`, `console-contract`, `baseline-fingerprint` | success |
| `Full-history secret scan`, `root-doc-deployment-host`, `posture-currency`, `provider-forensics` | success |
| `native-arkadia-golden-workflow`, `beta-beta-01-english`, `beta-beta-02-hausa`, `bundle-beta-evidence` | success |
| `stellar-contract`, `http-error-contract`, `production-read-only-probe` | success |

PR state at that head: `MERGEABLE` / `CLEAN`, **draft**. It is opened against #852's
branch, not `main`, because it rewrites the same module and fixture.

This section describes head `eda7ea42`. The commit that adds this record is a later
head; its own checks are read separately and are not claimed here.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | PARTIAL | PARTIAL — unchanged; the architecture suite is green, no boundary moved |
| G2 Implementation | PARTIAL | PARTIAL, advanced — a read surface changed behaviour in the application |
| G3 Security | PARTIAL, F-1b open | PARTIAL — **F-1b closed on the branch**; F-2 still caps production strength; `execution_authority` coverage unchanged at 3/110 mutation routes |
| G4 Testing | PARTIAL | PARTIAL, advanced — the read boundary is judged by four detectors including a derived norm |
| G5 CI | green on `main` | green at the PR head (§9); the repair lands only on a human merge |
| G6 Integration | PARTIAL | PARTIAL — unchanged |
| G7 / G8 / G9 / G10 | OPEN | OPEN — no authorised identity, no runbook, no acceptance, no deployment |

**No programme gate was closed.** F-1b is a finding closed on a branch; a merge is not
an acceptance and this record does not claim one.

## 7. Remaining blockers, in rank order

1. **Merge of Farm OS #14 and Media OS #20** (human). Both product `main`s stay red
   until merged; both repairs are green at their heads.
2. **Merge of Arkadia #852, then this PR** (human, in that order — this branch is
   stacked on #852 and rewrites the same module and fixture).
3. **The programme-record queue** — #852/#853/#854/#855 each append to the register;
   composing them into one exact head is the outstanding durable-memory repair.
4. **G6 for both adapters** — needs a running platform and a bearer token.
5. **CONTRACT-01/02 ratification**, **G7**, **G9**, **G10** — human authority.
6. **F-2** — dev-mode identity is unsigned without a Firebase service account; turning
   `api/execution_authority` to `enforce` is an operator configuration act.
7. **Farm OS domain 2's declared floor** — handed forward by pulse 38, untouched here.

## 8. Directive section J report

- **PROGRAMME:** Arkadia Ecosystem Integration Programme
- **PULSE:** 40
- **SANDBOX:** fresh session, 2026-12-29
- **DELIVERABLE:** Arkadia One (Deliverable 1)
- **REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
- **BASE SHA:** `a4870a0a3de03d5cfe9a526690464d2b4dd8e753` (PR #852 head;
  `main` is `accd44b8a0afc6b77dcfea59171c41251bb1ce29`)
- **BOUNDED MOVE:** close F-1b — authenticate the four credential-reading routes
- **IMPLEMENTATION:** four FastAPI dependencies in `api/key_routes.py` (one
  `require_auth`, three `require_sovereign`), the anonymous global fallback on
  `GET /api/keys` removed, the unused optional-auth import removed, the recorded
  OpenAPI boundary re-pinned, and a new 13-node regression module
- **TESTS:** §4 — 13 / 68 / 150+2 / 62+1 / 364 passed, plus a 10-of-13 negative control
- **CI:** §5 — 17/17 `success` at `eda7ea42`, including `security-metadata` and `test`
- **PR:** **#856** (draft) — `security/credential-read-authorization-01`, opened against #852
- **EVIDENCE:** `docs/programme/evidence/pulse-40/`
- **GATES CLOSED:** none in the programme's vocabulary (F-1b is a finding, not a gate)
- **GATES OPEN:** G3 (F-2, coverage), G6 deployed leg, G7, G8, G9, G10;
  CONTRACT-01/02 unratified
- **BLOCKERS:** §7
- **NEXT PULSE:** if a human has merged #852 and this branch, compose the record queue
  (#853/#854/#855) into one exact head and prove the composed tree, so `main`'s
  register stops being five pulses behind. Otherwise take rank 4 — the platform
  project / task / approval projection — and open with the design decision it needs,
  rather than implementing a shape the owner has not chosen.
- **AUTHORITY REQUIRED:** merges of #14, #20, #852, #853, #854, #855 and this PR;
  ratification of CONTRACT-01/02; a platform base URL and bearer token for G6;
  deployment, operational acceptance and commissioning; the F-2 credential decision
- **STATUS:** COMPLETE (bounded move); programme not complete
