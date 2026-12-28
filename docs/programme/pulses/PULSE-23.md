# Pulse 23 — 2026-12-28 — The webhook inventory recorded two of the three ingress operations, and no gate selected the guard that binds it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 23
**Sandbox:** fresh automation session; no pre-cloned state inherited, all three canonical
repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (the disclosed security boundary of the shared platform surface)
**Directive section J report:** section 12 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`; the reason is
section 11, and it is the reason pulses 16 to 22 gave.

---

## 1. Re-verification of pulse 22, before any work

| Pulse 22 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git fetch origin main` + `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` |
| Open Arkadia drafts #828–#832, #829 stacked on #828 | `gh pr list --state open` | **confirmed**, and there is a **sixth**: #833 (pulse 22's own record branch) — six open drafts, all `draft=true` |
| `test_canonical_browser_report::test_the_workflow_does_not_decide_the_verdict_itself` is red on `main` | `python -m pytest tests/test_canonical_browser_report.py` | **confirmed** — `assert 'report.result' not in <workflow>` fails |
| `test_github_webhook_surface_inventory::test_live_webhook_surface_matches_the_recorded_inventory` is red on `main` | same run | **confirmed** — `POST /api/lab/engineering/pr-review/webhook is a webhook operation absent from the recorded inventory` |

Measured on `main` `bbf6e67a`, the two files together: `2 failed, 35 passed`.

Nothing in pulse 22's record was contradicted. Its translator repair is present in the tree on its own
draft branch and is not this pulse's work; this pulse did not touch `persistence/durable.py`.

---

## 2. Move selection

Directive section F ranking, applied to the blockers as measured in this sandbox.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 — security / data integrity | the recorded **ingress** inventory is incomplete against the served surface (rank 1: an attack-surface record that does not describe the surface) | **Yes — selected** |
| 1 — security | machine identity for unattended callers, entitlement source, rate-limit policy, anonymous key-write fallbacks | **No** — owner decision / authorization change |
| 1 — security | `test_no_firebase_persistence_in_gate` (Living Gate `sessionStorage`) | **No** — self-declared F-01 proxy awaiting a sovereign decision |
| 2 — architectural dependencies | platform-owned project / task / approval projections | **No** — CONTRACT-02 defines no such entity; a design decision |
| 3 — broken build / migration pipeline | the PostgreSQL rowid render | **No** — pulse 22's move; its branch is open, do not duplicate |
| 3 — pipeline truth | `test_canonical_browser_report` decides its verdict inside the workflow | **No this pulse** — ranked below the security-surface record, and named as the next move |
| 4–6 | universal capability, product workflows | **No** — human disposition of the open stacks |
| 7 | Farm OS acceptance suite exists (#828) | blocked on merge |
| 8 | adapter runbook, platform recovery | eligible, but rank 8 |

The selected move is the **narrowest** reading of rank 1: one stale record plus the gate that was
supposed to keep it current. The browser-report defect is a genuine defect of the same family and is
deliberately **not** bundled; it is named as the next move in section 10.

**Why an inventory counts as a security blocker rather than paperwork.** Three operations in the
served surface take signature-verified webhook traffic, one of them with **no runtime guard at all**.
The file that binds that surface exists precisely so a posture change or a new ingress is a reviewed
edit. It has been red on `main` instead, which means the record published a surface the application
does not serve — and nothing reported it, because no gate selected the guard (section 6).

---

## 3. The defect, measured

`tests/test_github_webhook_surface_inventory.py` records every webhook operation with its auth
classification, runtime guard and security schemes. Measured against the live schema at
`bbf6e67a`:

```
POST /api/github/webhook                        github_webhook_hmac      X-Hub-Signature-256   recorded
POST /api/webhook/github                        anonymous_no_auth_guard  None                  recorded
POST /api/lab/engineering/pr-review/webhook     github_webhook_hmac      X-Hub-Signature-256   NOT RECORDED
```

The third is `api/lab_routes.py::pr_review_webhook`, a GitHub App delivery receiver that verifies the
same `X-Hub-Signature-256` signature, refuses replays, and **never executes** — it is declared as an
HMAC ingress in `api/openapi_security.WEBHOOK_HMAC_PATHS` and its posture is already pinned by
`tests/test_openapi_security_production_contract.py`. So this is **not** an authorization defect: the
route is correctly guarded. The record simply stopped at two, and the guard has been reporting the
drift — with no one listening, because no workflow ran it.

**The structural half of the defect.** `_webhook_inventory()` selected operations by
`"webhook" in path`. That is a naming convention standing in for a surface. An HMAC-verified receiver
mounted at, say, `/api/lab/pr-review/events` is a webhook the application serves and the record must
carry, and the name-only detector would not have seen it at all — the class of defect that leaves the
inventory green while the surface grows.

---

## 4. The repair

| File | Change |
| --- | --- |
| `tests/test_github_webhook_surface_inventory.py` | the Lab ingress recorded with its measured posture; the detector widened to select by **required scheme** as well as by path name; the record's non-vacuity node replaced by two nodes that stay non-vacuous at three entries; three controls |
| `.github/workflows/openapi-security-metadata.yml` | the guard added to both `paths` filters and to the step that reconciles the composed schema |

The widening is three small functions, and their inputs are **derived** rather than restated:

```python
def _declared_webhook_schemes() -> tuple[str, ...]:
    from api import openapi_security
    return (openapi_security.WEBHOOK_SCHEME,)          # "GitHubWebhookHMAC"

def _is_webhook_operation(path, operation, webhook_schemes) -> bool:
    if "webhook" in path.lower():
        return True                                     # naming, kept
    required = {s for req in _security_schemes(operation) for s in req}
    return bool(required.intersection(webhook_schemes)) # posture, added
```

`_declared_hmac_paths()` reads `WEBHOOK_HMAC_PATHS` the same way, so `test_every_declared_hmac_ingress
_is_recorded` compares the record against the **platform's own declaration** instead of against a
number someone counted. Nothing about the platform's behaviour changed: no route, no guard, no
`adapter_state`, no authorization.

---

## 5. The guard, and its controls

Node count measured with `--collect-only` on both trees, not inferred from totals: **8 → 11** on
`tests/test_github_webhook_surface_inventory.py`. One node renamed, three added.

| Node | Property |
| --- | --- |
| `test_live_webhook_surface_matches_the_recorded_inventory` | the record equals the served surface, two-way |
| `test_recorded_inventory_is_literal_content_for_every_webhook` | the record is content, not a value computed from the schema it judges; the anonymous resync route is still recorded unguarded |
| `test_every_declared_hmac_ingress_is_recorded` | every path in `WEBHOOK_HMAC_PATHS` carries an entry — derived from the declaration, not restated |
| `test_negative_control_reports_an_hmac_ingress_at_a_non_webhook_path` | **the load-bearing control**: the widened detector reports `/api/lab/pr-review/events`, and the name-only shape is asserted **silent** on the same surface |
| `test_negative_control_reports_an_unrecorded_webhook` | an added ingress is reported |
| `test_negative_control_reports_a_posture_change` | a posture change is reported |
| `test_negative_control_reports_a_retired_webhook` | a recorded ingress that stops being served is reported, whichever one it is |
| `test_positive_control_accepts_the_recorded_inventory` | the detector is silent on a conformant surface — not trivially noisy |

The controls build their surface from the record and perturb exactly one operation, so they keep
testing the **detector** as the record grows, rather than restating the record again.

**Live negative controls on the real files, restored byte-identically afterwards.**

| Control | Result before restore |
| --- | --- |
| A — the record without the Lab ingress (the pre-repair shape) | `4 failed, 7 passed`: the live assertion, the literal-content pin, the declared-ingress pin, and one control |
| B — the guard named by the workflow step but selected by neither filter | `test_gate_filter_selection.py`: `2 failed, 66 passed` (`test_no_workflow_omits_a_test_file_it_executes`, `…[openapi-security-metadata.yml]`) |
| A restored | `test_github_webhook_surface_inventory.py` sha256 `67dc5003…` identical; `11 passed` |
| B restored | `openapi-security-metadata.yml` sha256 `baab839c…` identical |

Control B is the one that proves the wiring is load-bearing: the generic selection guard notices a
step that names a file its trigger filter does not select, so the workflow change is judged by an
existing guard rather than by an assertion in this pulse's own file.

---

## 6. The second defect: the guard existed, and no gate selected it

```
$ grep -rn test_github_webhook_surface_inventory .github/workflows/
(no output, before this pulse)
```

The guard was reached only through broad-suite steps (`provider-routing.yml`, `sg-02-fe-2-v.yml`),
neither of which selects `tests/` on a path basis — so a change to this guard, or to the surface it
judges, ran no focused gate. Repointing a broad step is not the repair (both carry pre-existing debt
and `continue-on-error` by design); adding the guard to the workflow that already reconciles the
composed OpenAPI schema is, because that workflow's subject **is** this surface.

Both filters were extended identically, which is what `tests/test_ci_gate_trigger_coverage.py`
requires, and the step now runs `tests/test_openapi_security_production_contract.py` **and** this
guard — the two halves of the same boundary.

---

## 7. Measurements

| Measurement | Command | Result |
| --- | --- | --- |
| the two candidate nodes on `main` `bbf6e67a` | `pytest tests/test_canonical_browser_report.py tests/test_github_webhook_surface_inventory.py -q` | `2 failed, 35 passed` |
| the repaired guard, this branch | `pytest tests/test_github_webhook_surface_inventory.py -q` | **`11 passed`** |
| the gate step as CI runs it | `pytest tests/test_openapi_security_production_contract.py tests/test_github_webhook_surface_inventory.py -q` | **`12 passed`** |
| generic CI-wiring guards with the edited workflow | `pytest tests/test_gate_filter_selection.py tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py tests/test_openapi_security_metadata.py tests/test_openapi_security_production_contract.py -q` | **`354 passed`** |
| architecture fitness suite | `pytest tests/architecture -q` | **`11 passed`** |
| CP10 mutation boundary on the changed paths | `python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** (exit 0) |
| node count of the guard file, both trees | `--collect-only -q` | `8` → `11` |
| whole corpus collected, both trees | `pytest tests/ --collect-only -q` | `6130` → `6133` (**+3**, exactly the new nodes) |
| full suite, `main` `bbf6e67a` | `pytest tests/ -q -rEf --continue-on-collection-errors` | `18 failed, 6079 passed, 32 skipped, 2 xfailed, 1 error` |
| full suite, this branch | same command, same environment | `17 failed, 6084 passed, 31 skipped, 2 xfailed, 1 error` |
| failing/error **node set**, `main` vs branch | `comm -3` on the sorted node lists | **one node removed, zero added** — `test_github_webhook_surface_inventory.py::test_live_webhook_surface_matches_the_recorded_inventory`, the node this pulse repairs |

The node-set delta is the regression claim; the counts are not. The `+5 passed` is the three new nodes,
the repaired node, and one test that skipped on `main` and ran here.

### CI on the pushed head `67ef86d7`

Read from `commits/67ef86d7…/check-runs` (full SHA; an abbreviated SHA silently returns
`total_count: 0`):

| Conclusion | Checks |
| --- | --- |
| `success` | **`security-metadata`** (the gate this pulse wired, now executing the guard), `test`, `posture-currency`, `boot-syntax`, `root-doc-deployment-host`, `Full-history secret scan`, `stellar-contract`, `provider-forensics`, `trigger-coverage`, `verdict-step-integrity`, `beta-beta-01-english` |
| `failure` | `beta-beta-02-hausa`, `bundle-beta-evidence` |
| `skipped` | `native-arkadia-golden-workflow` |
| still running at the read | `console-contract` (`in_progress`) — **not claimed** as green in this record |

Re-read on the follow-up head `9cf1c691` (which changes only this record): **`security-metadata` =
`completed/success`** again. A `pull_request` `paths` filter is evaluated against the **whole PR diff**,
not the tip commit, so the gate re-runs on every push to this branch — a documentation-only follow-up
does not escape it. That correction replaces this record's first draft, which claimed the gate would
not re-run for a `docs/programme/**` commit.

**Final read, on `daf49843` (the head at the time of this measurement): all 15 check-runs
`completed/success`**, including `beta-beta-02-hausa` and `bundle-beta-evidence`. The same code that
failed those two checks earlier passed them on a later run, which is the empirical form of the
classification below — the red was the live external provider, not the tree. This record's own commit
is a later revision than `daf49843`; its checks are not claimed here.

The two failures are the **N-ATLAS external beta validation**, and they are a property of the live
external provider, not of this tree: the job log reads `"status": "FAILED"`, `"event": "RUN_FAILED"`,
`"errors": []` — the run never reached the repository's own code path, and this diff touches no model,
gateway or adapter file. `beta-beta-01-english` **passed** in the same workflow on the same commit,
which is why the class is recorded as provider/intermittent rather than as a red gate (register §5.2).
G5 is therefore stated as: **every check this change can affect is green on `67ef86d7`; the two red
checks are the external-provider surface and are unchanged by this diff.**

The browser-report node is **unchanged and still red** on this branch. It is out of scope for this
move and is named as the next move; this pulse does not claim it. The other red nodes on `main` belong
to open drafts (#830 repairs the `test_platform_idempotency` three and the foundation-concealment
node; #833 repairs the durable-substrate node) or to the environment
(`test_mission_lifecycle_adapter_contract`, which needs `web/arkadia_console/node_modules/typescript`).

---

## 8. State of the deliverables after this pulse

Unchanged in substance, and stated so nothing is inferred from a green guard:

- **Arkadia One** — the ingress surface is now recorded at the fidelity the application serves, and
  the guard that binds it is executed by a gate that selects it. That is one disclosure record, not a
  capability.
- **Media OS** / **Farm OS** — untouched. Their adapters remain the product-side drafts (#13, #14);
  no platform change here moves `adapter_state`.
- CONTRACT-01 / CONTRACT-02 remain **unratified**. Nothing in this pulse is `ACCEPTED`.

---

## 9. Gates

| Gate | State after this pulse |
| --- | --- |
| G1 Architecture | PASS — no new dependency, no layer change, `tests/architecture` 11 passed |
| G2 Implementation | PASS for the guard and the record; it is a test-and-record change, no product behaviour |
| G3 Security | **Improved disclosure, no authorization change.** The Lab ingress is HMAC-verified and was already pinned; the record now says so. Machine identity, entitlement source and the anonymous key-write surface remain **OPEN** |
| G4 Testing | PASS — 11 nodes, 8 controls, 2 live negative controls on the real files |
| G5 CI | **PENDING on the pushed head.** Not claimed until the check-runs are read at the exact SHA |
| G6 Integration | no movement — no adapter was exercised |
| G7 Operational acceptance | **OPEN** |
| G8 Documentation | the module docstring and this record; the platform recovery procedure is still owed |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

Nothing is `DELIVERED`.

---

## 10. Blockers, and the next eligible move

Blockers 1 (machine identity, entitlement, rate limits, key-write fallbacks), 2 (platform projections),
5 (live adapter conformance needs an authorized identity) and 6 (product stacks) are unchanged and
remain human-decided or externally blocked. What this pulse changed is blocker 1's **disclosure**
half, and it changed blocker 3's pipeline-truth half not at all.

**Next eligible move, in the order the evidence supports:**

1. **`test_canonical_browser_report::test_the_workflow_does_not_decide_the_verdict_itself`** — the
   remaining node pulse 22 measured red on `main`, unchanged by this pulse. The workflow assigns
   `report.result = 'FAIL'` inline instead of letting `scripts/canonical_browser_report.py` decide, so
   a delivery route problem and a rendering problem are indistinguishable in the verdict. Independent
   of every human decision; it is the same "a verdict decided in the wrong place" family as pulse 19.
2. **The platform recovery procedure and data-retention statement** (rank 8). G8 is a precondition
   for commissioning and has no owner.
3. **A second product domain** (Media OS editorial calendar / publishing; Farm OS procurement /
   forecasting) once the open product stacks are dispositioned.

Do not re-open this record's completeness node to add a fourth entry without extending
`WEBHOOK_HMAC_PATHS` or the served surface first: `test_every_declared_hmac_ingress_is_recorded` and
the live two-way comparison already state which entries must exist.

---

## 11. Register reconciliation owed

`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` is edited by three open drafts (#828, #829, #830), and
#831–#833 carry pending register revisions of their own. A seventh copy from this pulse would contend
on the same file for the same rows, so this record states the rows instead:

| Register row | Value after this pulse |
| --- | --- |
| §0 verification table | Arkadia `main` `bbf6e67a`; church-media-os `f53fe438`; rhema-farm-os `241ae03c`; open Arkadia drafts **#828**–**#833** |
| §2 capability table | add: *webhook ingress surface record* → **IMPLEMENTED + TESTED** (`tests/test_github_webhook_surface_inventory.py`, 11 nodes), gate `openapi-security-metadata.yml` |
| §6 blocker 1 | the **disclosure** half of the ingress surface is closed in the tree, pending merge; machine identity, entitlement source, rate-limit policy and the anonymous key-write fallbacks remain open |
| §7 next eligible move | `test_canonical_browser_report` (section 10, item 1) |
| §10 pulse pointer | pulse 23 → `docs/programme/pulses/PULSE-23.md`, PR opened by this branch |

---

## 12. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 23
**SANDBOX:** fresh automation session; state re-read from GitHub, not inherited
**DELIVERABLE:** Arkadia One — disclosed security boundary of the platform surface
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `bbf6e67a480377734d691d0b437d393d975c590b` (verified `origin/main`)
**FINAL SHA:** the head of `prog/pulse-23-webhook-inventory-completeness-01` carrying this record
**BOUNDED MOVE:** record the third webhook ingress in the surface inventory, make the inventory select
by posture as well as by name, and put the guard in a gate that selects it
**IMPLEMENTATION:** `tests/test_github_webhook_surface_inventory.py` (record entry, posture-based
selection, one node split into two, three controls); `openapi-security-metadata.yml` (both `paths`
filters + the executing step)
**TESTS:** `11 passed` (guard), `12 passed` (gate step), `354 passed` (generic CI-wiring guards),
`11 passed` (architecture), `8 → 11` nodes by `--collect-only`, two live negative controls restored
byte-identically (`4 failed` / `2 failed` before restore)
**CI:** on the pushed head of this branch (see the pull request). Not claimed from intent
**PR:** opened by this branch as a draft; **no merge, no deployment, no acceptance**
**EVIDENCE:** this document; `tests/test_github_webhook_surface_inventory.py`;
`.github/workflows/openapi-security-metadata.yml`; the measurement table in section 7
**GATES CLOSED:** G1, G2, G4 for this change
**GATES OPEN:** G3 (machine identity, entitlement, rate limits, key-write fallbacks), G5 (pending the
pushed head's check-runs), G6, G7, G8 (recovery procedure), G9, G10
**BLOCKERS:** CONTRACT-01/02 unratified; machine credential, entitlement source and rate-limit
decisions; live adapter conformance needs an authorized identity; six open programme drafts awaiting
human disposition
**NEXT PULSE:** `test_canonical_browser_report`, re-measured before any edit
**AUTHORITY REQUIRED:** merge of #828–#833 and of this branch; CONTRACT-01/02 ratification and the §15
approvals; entitlement-source, machine-credential and rate-limit decisions; any `adapter_state`
change; every deployment, production data access and commissioning act
**STATUS:** PARTIAL — the bounded move is complete and verified in the tree; nothing is merged,
deployed or accepted
