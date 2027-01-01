# Pulse 100 — `PERSON` was the last universal entity with a surface and no binding

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 100
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** 1 — Arkadia One
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Base SHA:** `08898620a964f561410e5e600a8e48ca3dc6fc47`
**Branch:** `feat/platform-person-entity-01`
**Status:** PARTIAL — implemented, tested and gated in repository source; CI and acceptance open

---

## 1. Authoritative state reconstructed before any edit

| Repository | `main` | Open PRs |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `08898620` | **#915** draft (`ebcc1624`, pulse 99), **#914** draft (`c6ad247a`, pulse 98) |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10f` | **0** |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac8` | **#28** draft (tenant-scoping helper restored) |

`#910` (Asset), `#911` (Resource) and `#912` (pulse 96) are recorded as merged — and merged with
non-default bases, so none of them is on `main`. Pulse 99's headline finding stands: **a PR being
`merged=true` does not place its commit on the default branch.** Measured directly this pulse:

```
git merge-base --is-ancestor <#910|#911 merge_sha> main   # false for both
git show main:solspire/platform_entity_envelope.py | grep BOUND_TYPES
  → ('ORGANISATION','WORKSPACE','PROJECT','TASK','APPROVAL','DELIVERABLE')   # 6 of 11
```

So directive D.1 item 8 is **6 of 11 bound** on `main`, and `ASSET`, `RESOURCE`, `PRODUCTION`,
`PERSON` and `EVENT` are unbound (`unbound_universal_types()` is the measurement, not this prose). `BOUND_TYPES` is a claim proved in both directions by
`tests/test_platform_entity_envelope.py`, which is why the count there is trustworthy and why this
pulse must add a producer in the same change as the binding.

---

## 2. Blocker selection (directive section F)

Ranked by the directive's own order:

1. **Missing universal capabilities** — `PERSON` was the only entity of the eleven that had *both* a
   live platform surface and no binding, and both read-only proof lists require it before an
   integration can be accepted: D.2 item 3 / D.3 item 2 (“identity mapping”), and D.2 items 7–8 /
   D.3 item 8 (“approval and deliverable visibility”) name an actor that no entity published.
   Every write already stores that actor as an opaque `subject_ref`, and nothing could name it.
2. `EVENT` — no store and no surface at all; it is a *design* decision (what is an event, who owns
   the stream), not a binding. Larger than one bounded move.
3. `ASSET` / `RESOURCE` — the modules exist on unmerged PR heads #910 / #911. Binding them here
   would duplicate another lane's work.
4. `PRODUCTION` — served, but publishes no shared envelope. Repairing that touches the Production
   serializer and its three-suite fixture family, which is a larger change than a binding.

`PERSON` was therefore the highest-priority blocker whose dependencies were satisfied.

---

## 3. Bounded move

Give `PERSON` a first-class entity, its six documented operations, and the guard and gate wiring
that make the binding executable — without creating a second identity store and without letting a
person row carry authority.

### Implementation

| File | Change |
| --- | --- |
| `solspire/platform_person_entity.py` | **new** — `PlatformPerson`, `PlatformPersonManager`, `_COLUMNS`, `_SCHEMA`, lifecycle `ACTIVE`/`INACTIVE` |
| `solspire/platform_workspace_router.py` | 6 operations + body models + lifespan schema materialisation + import |
| `solspire/platform_entity_envelope.py` | `PERSON` added to `BOUND_TYPES` |
| `tests/test_platform_person_entity.py` | **new** — 27-node guard against the live application |
| `tests/test_platform_person_ci_wiring.py` | **new** — 11-node wiring judge for the gate |
| `tests/test_platform_entity_envelope.py` | a `PERSON` producer (the oracle is proved in both directions) |
| `tests/test_arkadia_one_foundation_acceptance.py` | `PERSON` joined the envelope matrix |
| `tests/fixtures/openapi_auth_boundaries.json` | 6 entries derived from the composed schema (431 → **437**) |
| `.github/workflows/solspire-route-composition.yml` | selects and executes both suites, on both events |

Operations (all under `/api/platform/v1/organisation-workspaces/{workspace_id}`):

```
GET    /people
POST   /people
GET    /people/{person_id}
PATCH  /people/{person_id}          (If-Match required)
POST   /people/{person_id}/deactivate
POST   /people/{person_id}/reactivate
```

Routes are declared in `platform_workspace_router.py` rather than a second module, for the reason
pulse 93 established: a nested `include_router` is not flattened into this FastAPI version's route
table, and a second module hides the operations from the derived anonymous-caller and idempotency
gates.

### Four invariants, each asserted against the live application

1. **No authority.** The person row has no `role`, `status`, entitlement or permission column, and
   the guard asserts `PRAGMA table_info(platform_people) == _COLUMNS`, so a later migration cannot
   make the person a second source of truth. Deactivating a person therefore revokes nothing —
   `test_deactivating_a_person_changes_no_permission` asserts the membership still resolves.
2. **Minted from a membership, never invented.** A subject with no membership row in the workspace
   is a `404` (concealment, not a `403` that would confirm the subject exists elsewhere). Any
   membership status is accepted: a suspended member keeps an identity and loses access, which is
   the distinction the two records exist to make.
3. **Explicit, unique product mapping.** `external_ref` requires `source_product`; the product must
   be in the registry's catalogue (`church-media-os`, `rhema-farm-os`); `(workspace, product,
   external_ref)` is unique, so one product record maps to one person.
4. **Read boundaries.** The roster is administrative (mirrors `list_members`); a subject may always
   read **their own** person by id, which is the identity-mapping operation a product needs and does
   not require that user to be an administrator. This is an addition on a new surface, so no
   existing route's authority is relaxed.

`(workspace, subject_ref)` is unique, so a subject who leaves and returns gets the same person back:
tasks, approvals and deliverables already reference that subject, and two person rows would make
that history ambiguous.

---

## 4. Tests actually run

```
python -m pytest tests/test_platform_person_entity.py -q
  27 passed
python -m pytest tests/test_platform_entity_envelope.py -q
  38 passed
python -m pytest tests/test_arkadia_one_foundation_acceptance.py \
                 tests/test_openapi_boundary_determinism.py \
                 tests/test_openapi_security_production_contract.py \
                 tests/test_solspire_route_composition.py -q
  177 passed
python -m pytest tests/test_platform_person_ci_wiring.py \
                 tests/test_gate_filter_selection.py \
                 tests/test_ci_gate_trigger_coverage.py \
                 tests/test_solspire_route_composition_ci_wiring.py \
                 tests/test_platform_deliverable_ci_wiring.py \
                 tests/test_platform_entity_envelope_ci_wiring.py \
                 tests/test_arkadia_one_foundation_ci_wiring.py -q
  363 passed
python -m pytest tests/test_programme_register_structure.py \
                 tests/test_programme_register_ci_wiring.py -q
  34 passed
```

Boundary inventory re-derived from the **composed** live schema, not restated:

```
composed operations: 437        pinned fixture: 437
```

and the same suites on `main` `08898620` before the change: **177 passed** — the changed files
carried no pre-existing failure, so the delta below is attributable.

---

## 5. What this pulse did not do

* **No authority was changed.** `api/auth.py`, `solspire/organisation_workspace_manager.py` and every
  existing route's authorization are untouched.
* **No product was written to.** `external_ref` / `source_product` are declarations; nothing in Media
  OS or Farm OS was modified, and no mapping was created against a live product.
* **`ASSET`, `RESOURCE`, `PRODUCTION` and `EVENT` remain unbound**, so D.1 item 8 is **7 of 11**, not
  complete, and D.3 proof item 6 (“asset and resource discovery”) still has no entity on `main` to
  discover. `PRODUCTION` is a distinct finding: it has a manager and eight served operations but its
  serializer publishes no envelope, so it is a capability the envelope contract does not cover —
  measured, not assumed, and left for a later bounded move rather than widened into this one.
* **CONTRACT-01 / CONTRACT-02 remain unratified**, so no entity state here is an acceptance, and G9 /
  G10 stay open.

---

## 6. Gates

| Gate | State | Basis |
| --- | --- | --- |
| G1 Architecture | **PASS (source)** | layer map unchanged; CP10 judge `PASS`; routes on the platform surface, not a second router |
| G2 Implementation | **PASS (source)** | six operations served, asserted from the route table |
| G3 Security | **PASS (source)** | tenant concealment, no-authority column set, self-read boundary, unique mapping |
| G4 Testing | **PASS** | 27 + 11 new nodes; 363 wiring nodes; 34 register nodes; 177 platform/foundation nodes |
| G5 CI | **OPEN** | recorded in §8 below once measured on the pushed head |
| G6 Integration | **OPEN** | no product adapter consumes `/people` yet — read-only proof is the next move |
| G7 Operational acceptance | **OPEN** | needs authorised test identities against a deployed runtime |
| G8 Documentation | **PARTIAL** | register and this record; no operator runbook for identity mapping |
| G9 Human acceptance | **OPEN** | human authority |
| G10 Commissioning | **OPEN** | deployment authority is human-only |

---

## 7. Next eligible bounded move

Wire the **read-only** identity-mapping leg of the Media OS adapter to `GET
/api/platform/v1/organisation-workspaces/{id}/people/{person_id}` + `GET /people` behind the
existing service credential, proving platform-user → product-user mapping in one direction and
writing nothing. NOTE the dependency: that leg needs a **human merge** of this PR first, because the
adapter would otherwise reference a route that is not on `main`.

While this PR is unmerged, the independent next move is the **`EVENT` design record** (no
implementation claim): what the platform's event stream is, who owns it, and which existing store
would carry it — the blocker ranked second in §2.

---

## 8. CI on the pushed head

Head `c4997db8dc8177d4683a2b2bf8a7a64648aecacf`, PR **#916** (draft): **all 23 check-runs `pass`**,
`mergeable=MERGEABLE`, `mergeStateStatus=CLEAN`, `reviewDecision` empty. Verbatim output in
`docs/programme/evidence/pulse-100/ci.txt`.

The gate that had to bite is `router-composition` — it now selects **and executes** both new suites,
and the step log (not the job conclusion) shows them running:

```
Universal Person entity              27 passed in 3.81s
Person entity CI-wiring guard        11 passed in 2.08s
Universal entity envelope            38 passed in 4.20s
Arkadia One universal foundation    112 passed in 11.30s
```

`console-contract` was still running when the first snapshot was taken and finished `pass`; it is
recorded as measured, not as skipped. No check was red and none was exempted.

## 9. Merge order (human authority)

`main` is not the base of #914 or #915, and this PR appends a register section after theirs
(`§21`, pulse 100). The register guard requires **chronological, non-duplicated** pulse sections, so:

* #915 (pulse 99, `§16–§18` + `§20`) → #914 (pulse 98, `§19`) → **this PR**, rebased and renumbered
  to follow whatever section number is last at that time; or
* this PR first, accepting that #914/#915 must then renumber and re-append.

No order is asserted as authorized: **merges are human-only** (GOV-03), and this record only states
the constraint so the human reviewer can sequence it.
