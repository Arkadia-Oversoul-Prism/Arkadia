# PULSE 36 — close F-1: authenticate every credential-mutating route

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 36 (engineering-register label: `AO-EXEC-AUTH-02`; it continues pulse 35 / `#848`
in the programme series and pulse `AO-EXEC-AUTH-01` / `#849` in the security series)
**SANDBOX:** fresh session, 2026-12-29
**DELIVERABLE:** Arkadia One (Deliverable 1) — server-enforced authorization (G3)
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `769242cba4acaa8ab8fbb9c3db3710dfea5da18a` (`origin/main`)
**FINAL SHA:** `efa39a49` (repair commit; the record commit is a later head, §9)
**BOUNDED MOVE:** remediate finding F-1 — credential-mutating routes were reachable with no
identity at all
**IMPLEMENTATION:** `api/key_routes.py` (guards + removal of the anonymous global-store
fallthrough), `tests/test_credential_route_authorization.py` (new), `tests/fixtures/
openapi_auth_boundaries.json` (12 reclassifications), `tests/test_execution_authority.py`
(identity/authority seam)
**GATES CLOSED:** G3 for the credential-write surface (see §7)
**GATES OPEN:** G3 system-wide (107 of 110 mutation routes still ungated by
`execution_authority`), G6 deployed leg, G7, G8, G9, G10; CONTRACT-01/02 unratified
**BLOCKERS:** contract ratification; F-1b (anonymous credential *reads*); F-2 (dev-mode JWT
verification); a deployment observation for G6
**AUTHORITY REQUIRED:** merge of this PR; ratification; deployment and acceptance
**STATUS:** COMPLETE (bounded move), programme not complete

---

## 1. Why this move was selected

Directive section F ranks **security and data-integrity risks** first. Pulse
`AO-EXEC-AUTH-01` (`#849`) produced the mutation-surface inventory and named one critical
finding, F-1, and its own register closes with *"Next pulse: fix F-1 (authenticate the
provider-key and TTS-key routes) as a standalone hotfix with its own acceptance test."*
F-1's dependencies are satisfied (no contract, no credential and no human decision blocks
it), so no higher-ranked eligible move existed.

## 2. The finding, re-measured rather than inherited

`#849` recorded **three** unauthenticated credential writes. This pulse measured the whole
credential-write surface of `api/key_routes.py` against the real app, and F-1 is larger and
has two distinct shapes.

Probe (disposable app, temp `SOLSPIRE_DATA_DIR`, no credentials), before repair:

| Route | Observed anonymously | Effect |
| --- | --- | --- |
| `POST /api/provider-keys` | **200** | stored the system's LLM provider credential |
| `DELETE /api/provider-keys/openai` | **200** | deleted it |
| `POST /api/tts/keys` | **200** | stored the system's TTS credential |
| `POST /api/keys/pool/reset` | **200** | cleared every Gemini cooldown |
| `POST /api/keys` | **200** | stored a key in the **process-global** Gemini store |
| `DELETE /api/keys/{id}` | 404 | handler ran with no identity |
| `PATCH /api/keys/{id}/activate` | 404 | handler ran with no identity |
| `PATCH /api/keys/{id}/reset-quota` | 404 | handler ran with no identity |
| `DELETE /api/tts/keys/{id}` | 404 | handler ran with no identity |
| `PATCH /api/tts/keys/{id}/activate` | 404 | handler ran with no identity |
| `PATCH /api/tts/keys/{id}/reset-quota` | 404 | handler ran with no identity |
| `PATCH /api/provider-keys/{p}/reset-quota` | 404 | handler ran with no identity |

A 404 or 400 on a write is not evidence of a boundary: it means the handler executed and
only the identifier lookup failed. Twelve operations, not three.

Two shapes:

1. **no guard at all** — the `provider-keys` and `tts-keys` families;
2. **optional auth with an anonymous fallthrough to the process-global store** — the
   `/api/keys` family, where `if not user_id:` wrote the deployment's shared Gemini store.

`api/auth.py::get_current_user` returns `None` rather than raising, so shape 2 is a design
consequence of using the *optional* dependency where an *enforcing* one was needed.

## 3. The repair, and why this privilege split

Authorization follows the ownership of the store being written:

| Store | Owner | Guard |
| --- | --- | --- |
| `api.user_key_store` (Firestore / per-user) | the caller | `require_auth` |
| `api.key_manager`, `api.key_pool`, `api.provider_key_store`, `api.tts_key_manager` | the deployment | `require_sovereign` (`access_level >= 3`) |

A per-user row is the caller's data. A process-global credential is not: it is spent on
every user's requests, so replacing or deleting it is a deployment-operator action. The
repo already has that primitive (`require_sovereign`) and already uses it for
`/api/nodes/{node_key}/codex` and `POST /api/nodes/{node_key}/codex`; this repair extends an
existing authority primitive rather than introducing a second framework.

Both guards are **FastAPI dependencies**, not inline calls, because
`api/openapi_security._boundary` classifies an operation from `route.dependant`. An inline
`await require_auth(request)` would have enforced correctly and still been recorded as
`anonymous_no_auth_guard` — the oracle would then have contradicted the code, and the
fixture diff would not have been evidence.

The anonymous branch of `POST`/`DELETE`/`PATCH /api/keys` is **removed**, not left as an
unreachable fallthrough: an unreachable-by-policy branch is the kind of thing that becomes
reachable again in a refactor. No capability is lost — the process-global Gemini store is
still seeded through the sovereign `POST /api/provider-keys` (`provider: gemini`) and through
`GEMINI_API_KEY`/`GOOGLE_API_KEY`, and it is union-merged by `api/key_pool.py`.

The fixture diff is the reviewer's evidence: **12 reclassifications, no operation added or
removed** (389 before and after) — 9 `anonymous_no_auth_guard`/`optional_firebase_bearer` →
`firebase_bearer_sovereign`, 3 → `firebase_bearer`.

## 4. Tests

`tests/test_credential_route_authorization.py` — **24 nodes**, all passing:

- 12 parametrized cases: each credential write answers **401** anonymously. Status is
  asserted, not `>= 400`, precisely because the pre-repair shape returned 404 for seven of
  them;
- the class-level probe: no credential write is accepted anonymously;
- sovereign positive path for three global writes (skipped when the registry has no
  sovereign node — derived, not named);
- the sovereign write is **persisted**: the store is read back, and the full key is asserted
  absent from the read model;
- member negative path: four global writes answer **403** for an authenticated
  non-sovereign;
- per-user ownership: a member's key appears for that member and **not** for another
  principal (isolation, not just status);
- a **derived norm**: every mutating operation whose path carries a `keys` segment, read from
  the live `app.openapi()`, must not be classified in `NO_IDENTITY_REQUIRED`. Derived so a
  credential route added later is judged by the same rule instead of requiring a list edit;
- its **negative control**: the detector is fed both pre-repair shapes and must report both,
  so a detector that always returns `[]` cannot pass the norm.

Commands and observed outcomes:

| Command | Result |
| --- | --- |
| `pytest tests/test_credential_route_authorization.py` | **24 passed** |
| `pytest tests/test_execution_authority.py tests/test_openapi_boundary_determinism.py tests/test_credential_route_authorization.py` | **60 passed** |
| `pytest tests/test_key_pool.py test_llm_providers.py test_arkana_stream_key_resolution.py test_forge_openapi_security_boundary.py test_openapi_security_metadata.py test_openapi_security_production_contract.py test_operator_security_verification.py test_operator_surface_convergence.py test_provider_routing_gate.py` | **72 passed** |
| `pytest tests/architecture` | **11 passed** |
| `pytest tests/test_m02a_ci_gate_integrity.py tests/test_gate_filter_selection.py` | **149 passed** |
| `printf … \| python scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |
| `python -m py_compile api/main.py api/key_routes.py` | **OK** |

### Live negative control (the repair is falsifiable)

Restoring the pre-repair guards on two routes (`POST /api/provider-keys` unguarded;
`POST /api/keys` behind a permissive optional dependency) in the working tree reddens
**6 of 24** nodes — both reverted routes, the class-level probe, the member-403 node, the
per-user ownership node, and the derived norm. Replacing the file from a saved copy returns
it to `sha256 45be6ad9…` byte-identically and the suite to **24 passed**. The guard is not
decoration.

### The after-evidence is the same probe, not a new one

`scripts/ao_mutation_auth_probe.py` on the repaired tree reports
`unauthenticated_mutations_accepted: []`, with the `POST /api/goals` control still **401**
(so the probe is not merely failing everything). Before: three accepted.

### Full suite

`pytest tests/ -q -rEf --continue-on-collection-errors` with
`PYTHONPATH=$PWD/archive/legacy_python`:

- branch: **11 failed, 6364 passed, 34 skipped, 2 xfailed, 1 error**;
- failing/error node set: **12** nodes,
  `sha256 650b48ac3baa340eca56a181937fde64d1ca33112eb06a7d6f0d7bdc41557d3c`;
- the same 12 nodes are produced by `origin/main` `769242cb` in a detached worktree in this
  same environment (`comm -3` empty, identical `sha256`).

Provenance of all 12: one is the sovereign-reserved CE-01 collection error
(`tests/test_autonomy.py`), one is a source-level Gate assertion
(`test_ais_w2_living_gate_grove_handoff.py`), and ten are
`test_mission_lifecycle_adapter_contract.py`, which requires
`web/arkadia_console/node_modules/typescript/lib/typescript.js` — a frontend dependency this
sandbox has not installed. None touches the key routes.

`+24 passed` is exactly the new file: `--collect-only` is **56** nodes across the two
touched files on the branch and **32** for `test_execution_authority.py` alone on `main`
(24 + 32 = 56), so no existing node changed count.

## 4a. The suite that pins the boundary was executed by no gate

Editing `tests/fixtures/openapi_auth_boundaries.json` exposed a second defect, of the class this
repository has recorded repeatedly ("a guard no workflow executes is decoration"):

- `tests/test_openapi_boundary_determinism.py` pins all **389** operations' auth boundaries. `grep`
  across `.github/workflows/` found it executed by **no** workflow — `openapi-security-metadata.yml`
  selects `tests/test_openapi_security_*.py`, and that filename does not match the pattern.
- `api/openapi_security`'s boundary oracle is the repository's only defence against a *silent* auth
  reclassification, and its pin was running nowhere. This pulse's own change would therefore have been
  CI-unverified had it been left alone.
- `tests/test_credential_route_authorization.py` (new) was likewise in no gate.

Repaired inside the gate that already selects `api/key_routes.py`: both suites added to the executing
steps, and to **both** `paths` filters symmetrically, together with
`tests/fixtures/openapi_auth_boundaries.json` — the suites are adjudicated *against* that fixture, so a
fixture-only edit is a change to what they assert and must select the gate.

Negative control, on the real workflow file: removing the new test's `pull_request` filter entry while
the step still executes it reddens **3** guards —
`test_push_and_pull_request_filters_are_identical[openapi-security-metadata.yml]`,
`test_no_workflow_omits_a_test_file_it_executes` and
`test_executed_files_are_selected_or_the_workflow_is_unfiltered[openapi-security-metadata.yml]`.
Restored byte-identically (`sha256 5dba789b…`); the guards return to **284 passed**. No second detector
was added: the existing global guards state this property, and a local copy would drift from them.

## 5. The `test_execution_authority.py` edit, stated as what it is

Five of its HTTP-level tests called `POST /api/provider-keys` with no identity and were
written against the unauthenticated surface. They are tests **of the execution-authority
gate**, so they now satisfy the identity gate through FastAPI's own
`dependency_overrides` seam rather than by minting a token (which needs the auth layer's
dev-mode and would have made them environment-dependent). An autouse fixture clears the
overrides afterwards, because the app object is process-global and a leaked override would
judge another module. Nothing about the execution-authority gate itself is mocked.

## 6. Findings opened by this pulse (recorded, not repaired)

- **F-1b (Low/Medium) — anonymous credential *reads*.** `GET /api/provider-keys`,
  `GET /api/tts/keys`, `GET /api/keys/pool` remain `anonymous_no_auth_guard`, and
  `GET /api/keys` returns the process-global masked list to an anonymous caller. They
  disclose masked prefixes/suffixes (`key[:4] + "****" + key[-4:]`) and provider-presence
  metadata — not a credential, but deployment configuration. Proposed repair is the same
  dependency on those four operations; it is deliberately **not** bundled here, because a
  bounded move that also changes read behaviour would widen the review surface, and the
  derived norm above is scoped to mutations so it does not pretend to cover reads.
- **F-2 remains open and caps this repair's production strength.** With no Firebase service
  account `api.auth` decodes identity **without verifying a signature**, so in dev-mode a
  hand-made token naming a sovereign node satisfies `require_sovereign`. The guards added
  here are verified as *logic*; their production strength depends on F-2. The
  mode-independent control for the same routes is already wired —
  `api/execution_authority.py` (Ed25519 envelope), default `off` — and turning it to
  `enforce` is an operator configuration act, not a code change.

## 7. Gate accounting

- **G3 — closed for the credential-write surface**: 12 operations now refuse an anonymous
  caller, 9 of them additionally require sovereign; over-refusal is bounded by a passing
  positive path for each privilege level, and isolation is asserted.
- **G3 system-wide — open**: `execution_authority` still gates 3 of 110 mutation routes
  (2.7%). That number is unchanged by this pulse and is not restated as progress.

## 8. Limitations — not claimed

- **A merge is not an acceptance.** The repair lives on a branch; `main` still carries the
  defect until a human merges it.
- **No deployment was observed.** G6's deployed leg is untouched; nothing here is deployed,
  commissioned or accepted.
- **No production data, no real credential, no rotation.** Every write in evidence went to a
  disposable temp directory; the probes stored synthetic `probe-…` values only.
- **The sovereign gate was exercised against the local node registry.** Whether the deployed
  environment's operator holds `access_level >= 3` was **not** verified — that is an
  entitlement/identity question for the owner, not something this sandbox can observe.
