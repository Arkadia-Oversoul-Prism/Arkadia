# Pulse 40 — evidence: F-1b, credential reads

Programme: `ARK-ECOSYSTEM-001`. Deliverable: Arkadia One (Deliverable 1).
Repository: `Arkadia-Oversoul-Prism/Arkadia`.
Branch: `security/credential-read-authorization-01`, stacked on
`security/credential-route-authorization-01` (PR #852, the F-1 write repair).

## 1. The finding, restated as a measurement

`anonymous-probe-before.txt` — the four reads, no identity, on the pre-repair tree:

```
GET /api/keys -> 200 {"keys":[]}
GET /api/provider-keys -> 200 {"keys":[{"provider":"gemini",...},{"provider":"openai","label":"probe","mask…
GET /api/tts/keys -> 200 {"keys":[{"id":"6b74a54e","label":"probe","masked":"tts-****alue",…
GET /api/keys/pool -> 200 {"size":0,"available":0,"cooled":[],…
```

`anonymous-probe-after.txt` — the same requests on the repaired tree:

```
GET /api/keys -> 401 {"detail":"Authentication required"}
GET /api/provider-keys -> 401 {"detail":"Authentication required"}
GET /api/tts/keys -> 401 {"detail":"Authentication required"}
GET /api/keys/pool -> 401 {"detail":"Authentication required"}
```

The disclosure is a masked value (`key[:4] + "****" + key[-4:]`), a provider
presence flag and, for `GET /api/keys`, the *process-global* store rather than the
caller's own rows. It is not a credential; it is deployment configuration.

Reproduce with `scripts/ao_credential_read_probe.py` (read-only, seeds synthetic
values into a temp directory, never touches `data/`).

## 2. The repair

`api/key_routes.py`, four operations, ownership rule unchanged from the write
repair — authorization follows the store, not the HTTP method:

| Operation | Store | Guard |
| --- | --- | --- |
| `GET /api/keys` | per-user (`api.user_key_store`) | `require_auth`, own rows only |
| `GET /api/provider-keys` | process-global | `require_sovereign` |
| `GET /api/tts/keys` | process-global | `require_sovereign` |
| `GET /api/keys/pool` | process-global | `require_sovereign` |

The now-unused optional-auth import was removed from the module rather than left
as dead code.

## 3. The recorded auth boundary

`boundary-fixture-diff.txt` — `tests/fixtures/openapi_auth_boundaries.json`:

```
- "classification": "optional_firebase_bearer",   GET /api/keys
+ "classification": "firebase_bearer",
- "classification": "anonymous_no_auth_guard",    GET /api/provider-keys
+ "classification": "firebase_bearer_sovereign",
- "classification": "anonymous_no_auth_guard",    GET /api/tts/keys
+ "classification": "firebase_bearer_sovereign",
- "classification": "anonymous_no_auth_guard",    GET /api/keys/pool
+ "classification": "firebase_bearer_sovereign",
```

No operation was added or removed: the inventory stays at the 389 operations this
branch's base carries (current `main` carries 390 after `DELETE /api/commune/threads/{thread_uuid}`,
which this stacked branch predates — see §6).

## 4. Tests

`tests.txt`:

| Suite | Result |
| --- | --- |
| `tests/test_credential_read_authorization.py` (new) | **13 passed** |
| credential-write + OpenAPI + execution-authority sweep | **68 passed** |
| platform sweep (12 modules) | **150 passed, 2 skipped** |
| foundation acceptance + `tests/architecture` | **62 passed, 1 skipped** |
| gate-selection + CP10 integrity guards | **364 passed** |

## 5. Negative control

`negative-control.txt` — reverting **only** `api/key_routes.py` to its pre-repair
blob, with the new tests and the new fixture left in place:

```
10 failed, 3 passed
```

The three that still pass are the two capability tests (per-user read, sovereign
read) and the detector's own control — i.e. exactly the nodes that must be
indifferent to the defect. Restoring the repaired file returns `13 passed`.

The detector's own negative control is `test_the_norm_actually_rejects_the_pre_repair_boundaries`:
it feeds the four pre-repair boundary shapes to the detector and requires four
violations, so a detector that always returned `[]` cannot pass the norm.

## 6. Composition with PR #852, and why this is stacked

#852 rewrites the same module and the same fixture. This branch therefore takes
#852's head as its base, and the PR is opened against that branch:

* the diff against #852 is exactly the four reclassifications above;
* #852 must merge first. If it is rebased instead, this branch needs the same
  rebase and the fixture must be re-derived from the new base (the inventory
  becomes 390 when `DELETE /api/commune/threads/{thread_uuid}` is present);
* merging this branch into `main` after #852 is a three-way merge whose base
  already contains #852's fixture entries, so the `main`-side operation addition
  survives. That is an argument about git, not a proof — the composed tree must be
  re-measured after #852 lands, and this record does not claim otherwise.

## 7. What this evidence does not establish

- **No merge, no deployment, no production observation.** G5 is green on the
  branch head only; `main` still carries the defect until a human merges.
- **F-2 remains open and caps the strength of these guards.** With no Firebase
  service account `api.auth` decodes identity without verifying a signature, so in
  dev-mode a hand-made token naming a sovereign node satisfies `require_sovereign`.
  The guards are verified as *logic*; their production strength depends on F-2,
  which is an operator/credential decision, not a code change.
- **The reachability question was not re-probed against a deployment.** The claim
  is about the repository's route table and a local TestClient, not about the
  canonical runtime.
- **No capability was removed from the live console.** `web/arkadia_console/src`
  declares `providerKeys` in `endpoints.ts` and calls no credential read; the only
  caller of these four operations is the archived Prism Settings page, which sends
  the signed-in caller's token.
