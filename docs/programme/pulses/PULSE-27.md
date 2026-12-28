# Pulse 27 — 2026-12-28 — The Farm OS adapter, driven against a real Arkadia One application

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 27
**Sandbox:** fresh automation session; all three canonical repositories re-read from GitHub before any
work, no state inherited from a prior sandbox
**Deliverable:** 3 — Farm OS, and section E cross-product integration
**Directive section J report:** section 12 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`, for the reason in
section 11 — the same reason pulses 16 to 26 gave.

---

## 1. Re-verification of pulse 26, before any work

| Pulse 26 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| church-media-os `main` = `f53fe438` | GitHub commits API | **confirmed** `f53fe438f4294d2d4c30e54731b13b51b871413d` |
| rhema-farm-os `main` = `241ae03c` | GitHub commits API | **confirmed** `241ae03cbc255985d68080d44a46b13ed4f5f78a` |
| 20 open programme drafts | `gh pr list` on all three repositories | **20** — Arkadia 10 (`#828`–`#837`), church-media-os 6 (`#12`–`#17`), rhema-farm-os 4 (`#7`, `#11`–`#13`). Pulse 26 opened `#837` after its own count, so the figures agree |
| `main` carries 3 failing idempotency nodes repaired by `#830` | ran `pytest tests/test_platform_idempotency.py` on `main` and on `#830`'s head | **confirmed both ways** — `3 failed / 9 passed / 1 skipped` on `main` `bbf6e67a`; `12 passed / 1 skipped` on `#830` head `7d9d6c1e` |

Nothing in pulse 26's record was contradicted. Its defect correction (the recorded #12/#13 conflict
does not reproduce) was not re-litigated; no work below depends on it.

## 2. Move selection

Directive section F ranking, applied to the blockers as measured rather than as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | CONTRACT-01/02 unratified; entitlement source, machine identity, rate-limit policy unselected | **No** — owner decision |
| 2 | 20 open drafts; nothing merged since `#827` (2026-12-27) | **No** — merge execution is human-only; a 21st lane is forbidden |
| 3 | Arkadia `main` red on 3 platform nodes | **No** — repaired by open draft #830; a duplicate repair is forbidden |
| 4 | **G6 live half for Farm OS, recorded as needing "deployment access"** | **Yes** — and measurably not blocked at all |
| 5 | G7 per-domain workflow acceptance (authorised identities, real database) | **No** — human/environment |
| 6 | Universal entity projections (project / task / approval) | Yes, but needs a design decision CONTRACT-02 does not answer |
| 7 | Media OS domain 10 (publishing/distribution) — pulse 26's recommendation | Yes, and deferred to a later pulse |

Rank 4 was selected, and rank 3 stayed untouched. The reason rank 4 outranks rank 7: the programme's
completion criteria 4 and 5 are "both products are genuinely integrated" and "cross-product
authorization and isolation are **proven**", and the record claimed one of the two integration proofs
was impossible without a deployment. A blocker that is recorded as human-gated but is in fact
measurable is the most expensive kind of error — it stops work that could proceed.

## 3. The recorded blocker did not reproduce

Pulse 13 proved the Media OS adapter against a **locally started** Arkadia application. Pulse 18
recorded the Farm equivalent as needing "an authorised identity and deployment access. Code cannot
close it."

Both statements describe the same class of evidence, so one of them is wrong. Measured this pulse,
the live half needs three things, none of which is a deployment:

1. a running Arkadia application (a local checkout is enough);
2. an identity the application accepts (dev-mode claims are the documented local path);
3. a product database with representative records (a disposable `postgres:16` container).

All three were constructed, and the real Farm OS adapter was driven over HTTP against the real
platform. Section 6 records what it produced. The correction is stated plainly: pulse 18's
"needs deployment access" was an over-statement, and repeating it would have deferred this proof
indefinitely.

## 4. The defect the live exchange found

`GET /api/platform/v1/me/workspaces` is the payload a product adapter reads to decide which workspace
it is bound to. CONTRACT-02 §5.2 requires **every** item to carry `workspace_type`
(`PERSONAL`/`ORGANISATION`) and to expose `workspace_id`.

Measured live, before repair:

```json
{"items": [
  {"id": "72543190-…", "workspace_type": "PERSONAL", "display_name": "SolSpire Workspace", …},
  {"id": "a1bc318e-…", "display_name": "Rhema Farm Operations", "lifecycle": "ACTIVE", …}
]}
```

The discriminator was present only on the entry the router hardcodes as a dict literal, and absent on
every organisation workspace, which is serialised from the manager's dataclass. `workspace_id` was
absent from both.

Why it matters, measured rather than argued. The Farm adapter defaults an absent class to
`ORGANISATION` (`client.ts::listWorkspaces`), so it happened to be right. The inverse reading — the
natural one for a field emitted only on `PERSONAL` — drops the organisation workspace entirely. Driving
the product's **own** pure resolver with the installation map held constant at
`{workspace: ENABLED}`:

| Payload read | Verdict |
| --- | --- |
| pre-repair items, no defaulting | `{"ok": false, "code": "WORKSPACE_BINDING_ABSENT"}` |
| post-repair items | `{"ok": true, "data": {"status": "BOUND", "installation_state": "ENABLED"}}` |

Same caller, same installation, opposite verdict. `WORKSPACE_BINDING_ABSENT` says "this caller has no
workspace", which is indistinguishable from a caller who genuinely has none — an absence that reads as
a refusal, in the payload that decides tenancy.

## 5. The repair and its guard

- `solspire/organisation_workspace_manager.py::OrganisationWorkspace.to_dict()` now serialises
  `workspace_type: "ORGANISATION"` and `workspace_id` for the entity. Every route that returns a
  workspace inherits both from one implementation instead of per-route decoration: list, get, create,
  patch, suspend, restore.
- `solspire/platform_workspace_router.py` adds `workspace_id` to the personal entry so both classes
  expose the same keys.
- `id` is retained; nothing renamed; no existing consumer changes behaviour.

`tests/test_platform_workspace_payload_contract.py` (7 nodes) pins §5.2 with a pure detector, so both
polarities are proven against the same code that judges the live payload: it reports the exact
pre-repair organisation item, a class outside the vocabulary, and `workspace_id` disagreeing with
`id`; it is silent on a conformant item. Wired into `.github/workflows/solspire-route-composition.yml`
— both `paths` filters, kept identical, plus a named executing step. That gate already selects
`solspire/**` and `tests/test_platform_workspace_router.py`, so it is the gate that owns this payload.

## 6. Verification

| Command | Result |
| --- | --- |
| `pytest tests/test_platform_workspace_payload_contract.py` with the repair | **7 passed** |
| same file, repair reverted from both source files | **3 failed / 4 passed** — exactly the three nodes that name the defect |
| same file + `test_platform_workspace_router.py` + `test_platform_idempotency.py` + `test_organisation_workspace_manager.py` + `test_solspire_route_composition.py`, repair restored | **37 passed / 1 skipped / 3 failed**; the 3 are the `main` nodes repaired by #830 |
| `pytest tests/test_solspire_route_composition_ci_wiring.py tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py` | **302 passed** |
| `python -m py_compile api/main.py solspire/organisation_workspace_manager.py solspire/platform_workspace_router.py` | clean; `api/main.py` untouched at its 2600-line bound |
| `git diff --name-only \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |

**Section E obligations, observed live** — every row produced by the real adapter code over HTTP
against the running platform (full detail and raw payloads in the evidence file):

| Obligation | Observation |
| --- | --- |
| Product registration | catalogue: `rhema-farm-os` `REGISTERED`, `supported_contract_versions ["1"]`, `adapter_state NOT_IMPLEMENTED` |
| Organisation association | `workspace_id` = platform workspace; `farm_org_id: org_rhema`; both display names carried |
| Authenticated service communication | real HTTP, bearer token, `X-Arkadia-Contract-Version`, `contract_version "1"` both sides |
| Server-side authorization | no token → `401 PLATFORM_UNAUTHORIZED`; verified subject with no Farm account → `403 IDENTITY_UNMAPPED` |
| Tenant isolation | second subject: `0` workspaces, `404 WORKSPACE_NOT_FOUND` on both workspace and installation reads |
| Read-only discovery | `divisions 2`, `productions 2`; GET-only port and client; two holdings projected |
| Provenance preservation | unrecognised declared class → `class UNKNOWN`, `promotable false`; a `CONFIRMED` quantity did **not** promote it |
| Unknown is not zero | unmeasured holding projected `quantity: null`; the database enforces it (`state='UNKNOWN'` requires `quantity IS NULL`; `state='EMPTY'` requires `quantity = 0 AND status='CONFIRMED'`) |
| Audit provenance | `WORKSPACE_CREATED`, `PRODUCT_INSTALLED`, `PRODUCT_REVOKED` (with `previous_state`), `WORKSPACE_SUSPENDED`, `WORKSPACE_RESTORED`, each with `actor_subject_ref`; `request_id` recorded only when the caller supplies `X-Request-Id` |
| Failure isolation | platform stopped → `503 PLATFORM_UNREACHABLE`; never an empty success or empty list |
| Revocation | `REVOKED` → `404 PRODUCT_NOT_INSTALLED`, `counts: null` — the reader is never reached |
| Workspace authority | `SUSPENDED` → workspace leaves the list → `404 WORKSPACE_BINDING_ABSENT`; `RESTORED` → `200 ENABLED` |
| Backward compatibility | `contract_version "1"` unchanged; `id` retained beside `workspace_id`; the adapter's binding is unchanged by the repair |

**Full-suite regression attribution by node identity** — section 7 has the figures and the one
residual difference, which was a test that pinned the defect.

## 7. Full-suite comparison

Both trees ran with the same interpreter, the same dependency set, `PYTHONPATH` including
`archive/legacy_python`, and `-q -rEf --continue-on-collection-errors`:

| Tree | Result | Failing/error nodes | Node-set sha256 |
| --- | --- | --- | --- |
| pristine `bbf6e67a` worktree | **18 failed / 6079 passed / 32 skipped / 2 xfailed / 1 error** | 19 | `ad3c1155a851db3e7117bd8dc7fffc52d0c5882a2dbd6b85c726508873042f49` |
| this branch, before the test-pin correction | **19 failed / 6086 passed / 31 skipped / 2 xfailed / 1 error** | 20 | `7af2065d6113a89db79718b0cdeb9aae5e939b18dcf70b97309a1504eba64943` |
| this branch, after the test-pin correction | **18 failed / 6087 passed / 31 skipped / 2 xfailed / 1 error** | 19 | `ad3c1155a851db3e7117bd8dc7fffc52d0c5882a2dbd6b85c726508873042f49` — **identical to `main`** |

One node differed, and it is the finding of the pulse in miniature:

```
tests/test_arkadia_one_foundation_acceptance.py::test_personal_workspace_survives_the_creation_of_an_organisation_workspace
E  assert ['PERSONAL', 'ORGANISATION'] == ['PERSONAL', None]
```

The platform's **own acceptance journey** asserted that an organisation workspace carries **no**
`workspace_type` — it pinned the non-conformance. A test that freezes a shape it has never
cross-checked against the contract freezes the defect: the repair is what turns it red.

The pin was corrected to the stronger assertion (`["PERSONAL", "ORGANISATION"]`, plus
`workspace_id == organisation["id"]`), with the superseded expectation kept verbatim in a comment. The
journey's subject — the personal workspace is preserved and never migrated, one personal workspace per
subject — is unchanged; only the payload shape is now asserted correctly.

Attribution is by node identity, never by totals. One full-suite pass per tree is this programme's
convention; a second pass on the branch was run anyway after the pin correction, because "zero
regression" is the load-bearing claim of this section and it is not inferable from counts.

## 8. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | **advanced** — the universal workspace entity now declares its class in one serialisation instead of two divergent shapes |
| G2 Implementation | **advanced** — the platform serves §5.2 as written; no product change was needed |
| G3 Security | **advanced (measured)** — server-side authorization, tenant concealment, revocation-before-data and workspace-level authority were **observed live**, not asserted. No pen test; machine identity and entitlement source remain owner decisions |
| G4 Testing | **advanced** — 7 new nodes with proofs in both polarities; the live exchange is reproducible from §9 of the evidence file |
| G5 CI | **pending** — claimed only for the exact pushed head, read from the check-runs of that head |
| G6 Integration | **advanced, not closed** — the Farm OS adapter ran against the real platform and the section E obligations were observed; this is the platform leg plus the adapter's behaviour under it, under a **local** platform with dev-mode identity. Not a deployment observation |
| G7 Operational acceptance | **OPEN** — no authorised identity, no representative production data, no deployed workflow |
| G8 Documentation | **advanced** — the evidence file is the runbook for reproducing the exchange |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** — nothing deployed |

**Nothing is `DELIVERED`.** No merge occurred. `adapter_state` was deliberately not changed: pulse 21's
rule (no `adapter_state` change without a live conformance run) stands, and one sandbox run is not the
conformance programme.

## 9. Blockers, re-ranked

1. **SECURITY / DATA INTEGRITY (human).** Non-human caller credential, entitlement source, rate-limit
   policy, and the anonymous key-write surface in `api/key_routes.py`. Unchanged.
2. **GOVERNANCE (human).** CONTRACT-01/02 unratified; §15's seven approvals outstanding. Every merged
   slice stays `DELIVERED` at most.
3. **PIPELINE (human merge).** Arkadia `main` is red on 3 platform nodes; #830 repairs them and must
   merge first. Verified this pulse: `12 passed / 1 skipped` on #830's head versus `3 failed` on `main`.
4. **ENFORCEMENT (human).** No branch protection and no rulesets in any of the three repositories, so a
   red check does not block a merge.
5. **QUEUE (human merge).** 20 open drafts. Media OS #17 supersedes #12 and #13; Arkadia #830 must
   land before the rest of the platform stack.
6. **ENVIRONMENT (human).** Media OS Vercel Preview lacks `DATABASE_URL`. Not attributable to a PR.
7. **TENANT MAPPING (human, §5.5).** Required before product domain records can be scoped to a
   workspace — i.e. before project/production/task/approval discovery across products.
8. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projection — design
   decision.
9. **DOCUMENTATION / OPERATIONS.** Adapter runbook per product, platform recovery procedure, retention
   statement.

## 10. Next eligible bounded move

**Pulse 28 — Media OS domain 10 (publishing and distribution records).** Pulse 26's recommendation
still stands and is still unbuilt: it is the `ABSENT` domain closest to the integration surface (a
distribution record is what a delivery integration would consume), it needs no human decision, and it
touches no file that #14's adapter opens.

The alternative worth flagging, and not this pulse's work: the same live-exchange harness applied to
**Media OS** (#14) would extend §6's evidence to the second product. It is deferred because Media OS
already has a live proof at pulse 13 and the marginal information is lower than an `ABSENT` domain.

What must **not** happen: a second Farm OS adapter PR while #13 is open; a duplicate of #830; any
`adapter_state` change without a live conformance run; any weakening of a conformance check to make a
product pass; a 21st draft that rewrites the register.

## 11. Register reconciliation owed

`main`'s `ARK-ECOSYSTEM-001-REGISTER.md` still describes pulse 03b; pulses 04–27 live only on
branches. Two open drafts (**#828**, **#829**) already edit that file, so a third editor recreates the
composition conflict pulse 08 existed to stop. This record is a new file, conflict-free against every
open pull request, and the reconciliation stays owed as **one** bounded move:

- §0 header table (repositories/PRs at `bbf6e67a`);
- §2 capability table — installation `SUSPENDED`/`RESUME`, idempotency and `api/rate_limit.py` exist on
  `main` but are recorded absent;
- §2 Deliverables 2 and 3 "Integration adapter" rows — the platform payload contract was
  non-conformant for `workspace_type`/`workspace_id` and is repaired on this branch;
- §5 pulse ledger rows for pulses 12–27;
- §6/§7/§8 — the file contains two `## 7` and two `## 8` headings and no `## 9`;
- §9 queue inventory (20 open drafts, one of which supersedes two).

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     27
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Farm OS (Deliverable 3) and section E cross-product integration
REPOSITORY: Arkadia-Oversoul-Prism/Arkadia (platform); rhema-farm-os at #13 head used unmodified
BASE SHA:  bbf6e67a480377734d691d0b437d393d975c590b
FINAL SHA: the commit carrying this record on prog/pulse-27-farmos-live-integration-proof-01
BOUNDED MOVE: drive the real Farm OS read-only adapter against a real Arkadia One application over
              HTTP, observe the section E obligations, and repair the platform payload defect the
              live exchange exposes
IMPLEMENTATION: solspire/organisation_workspace_manager.py — OrganisationWorkspace.to_dict()
              serialises workspace_type=ORGANISATION and workspace_id;
              solspire/platform_workspace_router.py — personal entry exposes workspace_id;
              tests/test_platform_workspace_payload_contract.py (7 nodes);
              .github/workflows/solspire-route-composition.yml — the guard in both path filters
              (identical) and a named executing step
TESTS:        new guard 7 passed; repair reverted -> 3 failed / 4 passed (exactly the defect nodes),
                restored -> 7 passed
              platform suites together 37 passed / 1 skipped / 3 failed (the 3 are main nodes, #830)
              gate-wiring invariants 302 passed; py_compile clean; CP10 judge PASS
              full suite: node-set comparison in section 7, attributed by identity not totals
              live: real adapter -> 200 BOUND / ENABLED on a local platform; 401 no token;
                403 IDENTITY_UNMAPPED for an unmapped subject; 0 workspaces + 404 for a second
                tenant; 404 PRODUCT_NOT_INSTALLED after revoke; 404 WORKSPACE_BINDING_ABSENT after
                suspend; 503 PLATFORM_UNREACHABLE with the platform stopped
CI:           claimed only for the exact pushed head, from that head's check-runs
PR:           new draft on prog/pulse-27-farmos-live-integration-proof-01
EVIDENCE:     docs/control-plane/evidence/prog-pulse-27-farmos-live-integration-proof-01/
GATES CLOSED: none at programme level
GATES OPEN:   G3 (pen test, machine identity, entitlement, rate limits), G5 beyond the measured head,
              G6 (deployment and authorised identity half), G7, G9, G10, plus contract ratification
BLOCKERS:     contract ratification; 20 unmerged drafts; Arkadia main red pending #830; no branch
              protection anywhere; tenant mapping (§5.5); universal projections; adapter runbook
NEXT PULSE:   Media OS domain 10 - publishing and distribution records - the remaining ABSENT domain
              closest to the integration surface
AUTHORITY REQUIRED: merges of #830 and the rest of the queue, disposal of #12/#13 in favour of #17;
              branch protection; CONTRACT-01/02 ratification and section 15 approvals; entitlement and
              unattended-credential decisions; the §5.5 tenant mapping; Vercel Preview configuration;
              every deployment, production data access and commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete; nothing is DELIVERED,
              ACCEPTED or COMMISSIONED.
```
