# Arkadia One — mutation surface inventory (Phase 1)

Programme: Arkadia One Cryptographic Execution Authority. Phase 1 is read-only discovery.
Base commit for this inventory: `12f25d25`. Nothing in this document is a claim of protection;
it is a map of where mutation happens and what currently stops it.

## How this was produced

Two reproducible artefacts, both regenerable from the working tree:

| Artefact | Command | Result |
|---|---|---|
| Route and surface scan | `python3 scripts/ao_mutation_surface_inventory.py --json … --md …` | `docs/engineering/evidence/mutation_surface_inventory.{json,md}` |
| Unauthenticated probe | `python3 scripts/ao_mutation_auth_probe.py --json …` | `docs/engineering/evidence/mutation_auth_probe.json` |

The scan is textual and conservative: "no auth token found" means the handler body contains none of
the known guards — it is a *signal*, not proof. The probe is the proof for the routes it touches: it
boots the canonical app in-process against a disposable data directory with no `DATABASE_URL`, sends
requests with no credentials, and records the status code.

Totals at `12f25d25`: **110 state-changing HTTP routes**; **41** contain no auth guard token in the
handler; **3** were proven to accept an unauthenticated mutation.

## Boundary classes

### 1. Database writes and transaction gateways

| | |
|---|---|
| Where | `persistence/durable.py:174` (`execute`), `knowledge/db.py:230` (`execute`), plus ~20 module-local JSON stores (`api/*_store.py`, `_save()` writers) |
| Current mechanism | Connection credentials only (PostgreSQL DSN, SQLite file) |
| Caller identity | The *process* — every module, script and test shares one credential |
| Enforcement location | None inside the gateway. There is no per-statement authorization, no tenant column check, no audit row written by the gateway |
| Bypass | Any code path holding the DSN or the file path writes freely: any API module, any script, any test, any background task. The gateway cannot distinguish a route handler from a migration script |

The gateway is a correct *durability* choke point and an absent *authorization* choke point. Nothing
in the current design would notice a write issued by code that had no business writing.

### 2. State-changing HTTP endpoints

| | |
|---|---|
| Where | 110 POST/PUT/PATCH/DELETE routes across `api/` (table: `docs/engineering/evidence/mutation_surface_inventory.md`) |
| Current mechanism | Bearer Firebase ID token via `Depends(require_auth)` / `require_sovereign` (`access_level >= 3`); router-level dependencies exist only on `api/lab_routes.py` and `api/loop_routes.py` |
| Caller identity | The token's `uid`/`email`; `access_level` from the node registry |
| Enforcement location | Per-handler, inside each function. No global middleware performs authentication (`api/main.py` mounts CORS and rate limiting only) |
| Bypass | (a) **41 handlers contain no guard at all**; (b) in dev mode the JWT signature is *not verified* (`api/auth.py::get_current_user` decodes the payload unsafely when no Firebase service account is configured), so a hand-made token authenticates as any user; (c) a bearer token is replayable for its whole lifetime — no nonce, no per-operation binding, no consumption record; (d) no route distinguishes *which* operation the token authorizes |

**Proven unauthenticated writes** (`mutation_auth_probe.json`, no credentials sent):

```
200 POST   /api/provider-keys            {"provider":"openai", …}  → stored an LLM provider API key
200 DELETE /api/provider-keys/openai                              → removed it
200 POST   /api/tts/keys                 {"key":"…"}               → stored a TTS key
401 POST   /api/goals                    (control: router requires auth)
```

`/api/provider-keys` and `/api/tts/keys` mutate the most valuable secrets the system holds — the
credentials it uses to call model providers. Any unauthenticated caller that can reach the port can
set, replace or delete them. This is finding **F-1** and it is the highest-severity item in this
inventory.

### 3. Repository and GitHub write operations

| | |
|---|---|
| Where | `lab/engineering_lab/github_app.py` (installation token; server-side `installation_id` + repository allowlist), `weaver/execution_authorization.py` + `weaver/authorization_revocation.py` (human authorization, scope, durable revocation), `solspire/github_publication.py` |
| Current mechanism | GitHub App installation token for transport; `ew_authorizations` row + `assert_dispatchable` at the dispatch boundary for engineering execution |
| Caller identity | Installation identity; the authorization's `subject` |
| Enforcement location | `weaver/execution_authorization.py` refuses a spec whose project/repository/session/operations/spec-hash exceed the authorization, and re-reads revocation immediately before dispatch |
| Bypass | (a) The authorization is a **database row**: its provenance is whatever wrote it. Nothing cryptographically binds a human's decision to the row's contents; (b) scripts that call `gh`/`GITHUB_TOKEN` directly bypass the spine entirely (`git-write` and `github-write` surfaces in the scan); (c) `lab/engineering_lab/sandbox.py:562` refuses `merge`/`push main` by **string matching on argv** — a guard against accidents, not an authorization boundary |

This is the most mature authorization path in the repository and the natural anchor for a signature
layer: it already defines operations (`patch`, `commit`, `push`), scope, expiry and revocation.

### 4. Deployment and infrastructure actions

| | |
|---|---|
| Where | Human-run scripts and configuration (`Dockerfile`, `vercel.json`, deploy/ops scripts; `deploy-action` surface in the scan) |
| Current mechanism | Operator's local credentials and judgement |
| Caller identity | Whoever holds the shell |
| Enforcement location | None |
| Bypass | Anyone with the credentials and a shell. No approval record, no signature, no environment binding |

Not remotely reachable, which is why it is not the first priority — but it is also entirely outside
any record the system keeps.

### 5. External integrations and agent/tool execution

| | |
|---|---|
| Where | `runtime_worker/protocol.py` + `runtime_worker/state.py` (isolated execution transport), `lab/engineering_lab/sandbox.py`, `solspire/project_execution_boundary.py`, `api/distribution.py` (publishing), `corpus/gdrive.py`, `api/google_workspace_*` |
| Current mechanism | **HMAC-SHA256 envelope** (timestamp + nonce + body) with a durable SQLite nonce table (`nonces` PRIMARY KEY → atomic first-use insert), clock-skew and lifetime bounds; container boundary for sandboxed execution |
| Caller identity | The shared secret holder — a single peer |
| Enforcement location | Worker server, before dispatch (`runtime_worker/server.py`) |
| Bypass | HMAC is symmetric: any party able to *verify* can also *mint*. That is correct for one API and one worker sharing a secret, and wrong as a cross-service authority model. The envelope also binds no operation, resource, tenant or environment — it authenticates a *transport request*, not a *decision* |

This module is the proof that durable nonce consumption already works in this codebase; the new
protocol should reuse the pattern, not reinvent it.

### 6. Background jobs and scheduled mutations

| | |
|---|---|
| Where | `api/main.py:153/172/712/728` (refresh loops, corpus sync), `api/distribution.py:342` (`create_task`), enrichment threads, embedding queue |
| Current mechanism | None beyond being in-process |
| Caller identity | The API process — full ambient credentials |
| Enforcement location | None |
| Bypass | A queued or scheduled task re-executes with whatever authority the process holds. This is the classic confused deputy: the *trigger* was authorized once, the *execution* is not re-authorized |

## Findings

| id | severity | finding | evidence |
|---|---|---|---|
| F-1 | **Critical** | `POST /api/provider-keys`, `DELETE /api/provider-keys/{provider}`, `POST /api/tts/keys` accept unauthenticated writes to model-provider credentials | `mutation_auth_probe.json` (200/200/200 with no credentials; `/api/goals` control 401) |
| F-2 | **High** | Dev mode verifies no JWT signature: a hand-made token authenticates as any user, including sovereign `access_level >= 3`, if Firebase credentials are absent | `api/auth.py::get_current_user` |
| F-3 | **High** | 41 of 110 mutation handlers contain no auth guard, and no global middleware authenticates | `mutation_surface_inventory.md` |
| F-4 | **Medium** | HTTP mutations have no per-operation binding and no replay prevention; a bearer token is reusable for its whole lifetime | design inspection |
| F-5 | **Medium** | Background tasks, scripts and the DB gateway mutate with ambient credentials and leave no authorization record | boundary classes 1, 4, 6 |
| F-6 | Info | The worker HMAC envelope is sound for its single-peer transport but expresses no public-key authority and binds no operation/resource/tenant/environment | `runtime_worker/protocol.py` |

## What this inventory does *not* establish

- It does not prove the 41 unguarded handlers are all exploitable: several may be inert, internal or
  guarded by something the textual scan cannot see. Three are proven; the rest are candidates.
- It does not cover routes registered outside `api/` or behind proxies not visible in this tree.
- It says nothing about the console's own authorization, which lives in another repository.

## Immediate recommendation (not performed in this pulse)

F-1 should be closed as a standalone hotfix — adding `Depends(require_sovereign)` to the provider-key
and TTS-key routes — before any signature work begins. It is a two-line change per route and it is
independent of this programme. It is *not* included here because changing live authorization
behaviour is a separate bounded move that needs the console's call sites checked first, and this pulse
is discovery and specification.
