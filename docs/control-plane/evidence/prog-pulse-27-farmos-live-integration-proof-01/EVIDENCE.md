# Evidence — pulse 27 — Farm OS adapter driven against a real Arkadia One application

**Programme:** `ARK-ECOSYSTEM-001`
**Pulse:** 27
**Deliverable:** 3 — Farm OS, and section E cross-product integration
**Repositories:** `Arkadia-Oversoul-Prism/Arkadia` (platform), `Arkadia-Oversoul-Prism/rhema-farm-os`
(product, unmodified)

This file records measurements, not intentions. Nothing here is a deployment observation, a
production claim, or acceptance.

---

## 1. Why this measurement was owed

Pulse 13 (Media OS) proved its adapter against a **locally started** Arkadia application
(`python -m uvicorn api.main:app` on `127.0.0.1:8099`) and recorded `G6 — first half` closed for
Media OS. Pulse 18 (Farm OS) recorded `G6 — half closed` and stated the live half "needs deployment
access ... Code cannot close it."

Those two statements cannot both be right about the same class of evidence. This pulse resolved the
contradiction by measurement: the live half does **not** need a deployment. It needs a running
application, an identity the application accepts, and a database with representative records. All
three were constructed here without contacting any hosted service.

## 2. Conditions actually used

| Element | What was used |
| --- | --- |
| Platform | `python -m uvicorn api.main:app` on `127.0.0.1:8099`, `SOLSPIRE_DATA_DIR` a temporary directory, `DATABASE_URL` and `TEST_DATABASE_URL` unset so the platform store stayed on its local SQLite substrate |
| Platform revision | `bbf6e67a480377734d691d0b437d393d975c590b` (`main` at pulse start) plus this branch's repair |
| Auth | `api/auth.py` **dev mode** (`FIREBASE_SERVICE_ACCOUNT_JSON` absent): unsigned JWT payloads, local only. Two synthetic subjects and one unverified-claim variant |
| Product | `rhema-farm-os` at PR **#13** head `109a8132edc0a4bb02f054f2c8baf77cb802bd10`, unmodified |
| Product database | disposable `postgres:16` container on `127.0.0.1:5433` (`farm_test`), `prisma migrate deploy` then representative seed rows |
| Product code exercised | `handleDiscovery` → `discover` → `createArkadiaClient` → `prismaFarmReadPort`. **No fake client, no stubbed reader.** |
| External services | none. No hosted database, no Firebase project, no deployment touched |

The dev-mode identity path is the documented local path (`api/auth.py` docstring). It is **not** a
production control, and it is stated here rather than left to be inferred from a green result.

## 3. The defect this measurement found

`GET /api/platform/v1/me/workspaces` is the payload a product adapter reads to decide which
workspace it is bound to and whether the product is installed there. CONTRACT-02 §5.2 fixes two
properties of every item:

- it carries `workspace_type` of `PERSONAL` or `ORGANISATION`;
- it exposes `workspace_id` as its key.

Measured on the live platform **before** this pulse's repair:

```json
{
  "items": [
    {"id": "72543190-…", "workspace_type": "PERSONAL", "display_name": "SolSpire Workspace", …},
    {"id": "a1bc318e-…", "display_name": "Rhema Farm Operations", "lifecycle": "ACTIVE", …}
  ],
  "contract_version": "1"
}
```

The **personal** entry carried the discriminator; the **organisation** entry — the one that genuinely
is an organisation workspace — carried **neither `workspace_type` nor `workspace_id`**, because
organisation workspaces are serialised from the manager's dataclass while the personal entry is a
dict literal in the router. The field was present only where it was hardcoded, and absent exactly
where it was load-bearing.

Why that is a defect and not a cosmetic omission:

- **A consumer must guess.** The Farm adapter defaults an absent class to `ORGANISATION`
  (`client.ts::listWorkspaces`), so it happened to work. The inverse reading — the natural reading of
  a discriminator that is emitted only for `PERSONAL` — drops the organisation workspace entirely.
- **The failure is an absence that reads as a refusal.** With the product installed and `ENABLED`,
  such a consumer reports `WORKSPACE_BINDING_ABSENT`, i.e. "there is no workspace", which is
  indistinguishable from a caller who has none.

The counterfactual was executed with the **product's own** pure resolver
(`mapping.ts::resolveWorkspaceBinding`), holding the installation map constant at
`{workspace: ENABLED}`:

| Payload | Resolver verdict |
| --- | --- |
| pre-repair items, read strictly (no defaulting) | `{"ok": false, "code": "WORKSPACE_BINDING_ABSENT"}` |
| post-repair items | `{"ok": true, "data": {"status": "BOUND", "installation_state": "ENABLED", …}}` |

Same installation, same caller, opposite verdict — decided only by whether the platform declares the
workspace's class.

## 4. The repair

One canonical serialisation, additive, in the manager rather than per route:

- `solspire/organisation_workspace_manager.py::OrganisationWorkspace.to_dict()` adds
  `workspace_type: "ORGANISATION"` and `workspace_id` (= the entity id). Every endpoint that returns
  a workspace gains both at once: list, get, create, patch, suspend, restore.
- `solspire/platform_workspace_router.py` adds `workspace_id` to the personal entry so both classes
  expose the same keys.

`id` is retained. Nothing was renamed, so no existing consumer changes behaviour.

## 5. Verification

| Command | Result |
| --- | --- |
| `pytest tests/test_platform_workspace_payload_contract.py` **with the repair** | **7 passed** |
| same file, repair reverted from the two source files | **3 failed / 4 passed** — `test_every_listed_workspace_declares_its_class_and_contract_key`, `test_created_workspace_reports_its_type`, `test_personal_workspace_is_never_reported_as_an_organisation` |
| repair restored, platform suites together | **37 passed / 1 skipped / 3 failed** — the 3 failures are `tests/test_platform_idempotency.py` nodes that fail identically on unmodified `main` `bbf6e67a` and are repaired by open draft **#830** |
| `pytest tests/test_solspire_route_composition_ci_wiring.py tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py` | **302 passed** (the gate still selects itself, its new step, and both filters stay symmetric) |

The detector is a pure function so both polarities are provable against the code that judges the live
payload: it reports the exact pre-repair organisation item, reports a class outside the vocabulary,
reports `workspace_id` disagreeing with `id`, and is silent on a conformant item.

## 6. The section E obligations, observed

Every row was produced by driving the **real adapter code** over HTTP against the running platform.
Identity of the caller: the synthetic dev-mode subject `pulse27-owner` with `email_verified: true`;
second tenant: `pulse27-other`.

| # | Obligation | Observation |
| --- | --- | --- |
| 1 | Product registration | catalogue returns `rhema-farm-os` `registration_state: REGISTERED`, `supported_contract_versions: ["1"]`, `adapter_state: NOT_IMPLEMENTED` |
| 2 | Organisation association | adapter reports `workspace_id` = the platform workspace and `farm_org_id: org_rhema`; the platform's own workspace name and the farm organisation name are distinct and both carried |
| 3 | Authenticated service communication | real HTTP; bearer token; `X-Arkadia-Contract-Version`; `contract_version "1"` on both sides |
| 4 | Server-side authorization | no token → `401 PLATFORM_UNAUTHORIZED`; a verified subject with **no Farm account** → `403 IDENTITY_UNMAPPED` (identity gate before any platform read) |
| 5 | Tenant isolation | second subject: `/me/workspaces` → `count 0`; reading the workspace → `404 WORKSPACE_NOT_FOUND`; reading the installation → `404 WORKSPACE_NOT_FOUND` (concealment, not a distinct 403) |
| 6 | Read-only data discovery | `divisions: 2`, `productions: 2`, `tasks/assets/events/deliverables/approvals: 0`; the port and the client expose `GET` only; two `holdings` (one measured, one unmeasured) projected as Productions |
| 7 | Provenance preservation | a record whose declared class the vocabulary cannot interpret reports `class: UNKNOWN`, `basis: ["unrecognised_declared:…"]`, `promotable: false` — a **CONFIRMED quantity did not promote it**. `not_promotable: 1` |
| 8 | Unknown is not zero | the unmeasured holding is projected with `quantity: null`, never `0`; the database itself enforces this (`AquacultureHolding_state_cohort_check`: `state='UNKNOWN'` requires `quantity IS NULL`, `state='EMPTY'` requires `quantity = 0 AND quantityStatus='CONFIRMED'`) |
| 9 | Audit provenance | platform `workspace_audit_events` carries `WORKSPACE_CREATED`, `PRODUCT_INSTALLED`, `PRODUCT_REVOKED` (with `previous_state`), `WORKSPACE_SUSPENDED`, `WORKSPACE_RESTORED`, each with `actor_subject_ref`; `request_id` is recorded when the caller supplies `X-Request-Id` and is `null` otherwise |
| 10 | Failure isolation | platform stopped → `503 PLATFORM_UNREACHABLE`; never an empty success and never an empty list |
| 11 | Revocation | installation `REVOKED` → `404 PRODUCT_NOT_INSTALLED`, `counts: null` — the product reader was never reached, so revocation precedes data |
| 12 | Workspace authority (independent of installation state) | workspace `SUSPENDED` → the workspace leaves `/me/workspaces` → `404 WORKSPACE_BINDING_ABSENT`; `RESTORED` → `200 ENABLED` again |
| 13 | Backward compatibility | `contract_version "1"` unchanged on both sides; `id` retained alongside the new `workspace_id`; the adapter's binding result is unchanged by the repair (see §7) |

## 7. Full-suite regression attribution

Both trees, same interpreter, same dependency set, `PYTHONPATH` including `archive/legacy_python`,
`-q -rEf --continue-on-collection-errors`:

| Tree | Result | Nodes | Node-set sha256 |
| --- | --- | --- | --- |
| pristine `bbf6e67a` worktree | 18 failed / 6079 passed / 32 skipped / 2 xfailed / 1 error | 19 | `ad3c1155a851db3e7117bd8dc7fffc52d0c5882a2dbd6b85c726508873042f49` |
| branch, before the test-pin correction | 19 failed / 6086 passed / 31 skipped / 2 xfailed / 1 error | 20 | `7af2065d6113a89db79718b0cdeb9aae5e939b18dcf70b97309a1504eba64943` |
| branch, after the test-pin correction | 18 failed / 6087 passed / 31 skipped / 2 xfailed / 1 error | 19 | `ad3c1155…` — identical to `main` |

The single node that differed was the platform's **own acceptance journey**,
`tests/test_arkadia_one_foundation_acceptance.py::test_personal_workspace_survives_the_creation_of_an_organisation_workspace`,
asserting `["PERSONAL", None]` — i.e. pinning the non-conformance this pulse repairs. It was corrected
to the stronger assertion (`["PERSONAL", "ORGANISATION"]` plus `workspace_id == organisation["id"]`),
with the superseded expectation preserved verbatim in a comment; the journey's subject is unchanged.

The 19 shared nodes are pre-existing `main` debt and are **not** repaired here. Rule applied: attribute
by node identity, never by totals.

## 8. Not claimed

- **Not a deployment observation.** The platform ran from a local checkout with dev-mode auth.
- **`adapter_state` was not flipped.** The catalogue still reports `NOT_IMPLEMENTED` for both
  products. Flipping it is a platform claim that an adapter has passed conformance; pulse 21's rule
  ("no `adapter_state` change without a live conformance run") is respected, and a single sandbox run
  is not the conformance programme.
- **Not G6 closed for Farm OS.** This is the *platform leg* of the exchange plus the real adapter's
  behaviour under it. Operational acceptance (G7) needs authorised identities and representative
  production data, which this sandbox does not have.
- **Not tenant mapping.** Project/production scoping to a platform workspace remains the controlled
  write reserved by CONTRACT-02 §5.5; the farm records here are division-scoped inside the product
  and not yet workspace-scoped.
- **No pen test, no rate-limit policy, no machine identity.** Unchanged owner decisions.
- **The seed vocabulary was mine.** The provenance class string used in the seed
  (`primary_source_record`) is not in the adapter's frozen vocabulary, which is why the projection
  reported `UNKNOWN`. That is the adapter behaving correctly on an input it cannot interpret, not a
  finding about the product's own write path.

## 9. Repro shape

```
# platform
env -u DATABASE_URL -u TEST_DATABASE_URL SOLSPIRE_DATA_DIR=<tmp> \
  python -m uvicorn api.main:app --host 127.0.0.1 --port 8099

# product database
sudo docker run -d --name farmpg -e POSTGRES_PASSWORD=… -e POSTGRES_USER=… \
  -e POSTGRES_DB=farm_test -p 127.0.0.1:5433:5432 postgres:16
DATABASE_URL=… npx prisma migrate deploy && npx prisma generate

# product adapter, unmodified, driven live
DATABASE_URL=… ARKADIA_PLATFORM_BASE_URL=http://127.0.0.1:8099 npx tsx <proof script>
```

The proof script is not committed: it is a sandbox driver, and its output is the artifact. Its whole
content is a call to the product's own `handleDiscovery`/`integrationDependencies` with a bearer
token, plus (for the counterfactual in §3) the product's own `resolveWorkspaceBinding`.
