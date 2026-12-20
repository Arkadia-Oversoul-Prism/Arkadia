# Arkadia One — Phase 4: project-scoped repository linking and authorization

**Branch:** `feat/arkadia-one-governed-campaign`
**Base:** `main` @ `4f8dfc84ab107507816896e378b50a017e7611b3`
**Commits:** `7c5fa6ac` (4a) · `5f1c05fa` (4b) · `478b4ca3` (4c) · `12868df6` (4d) · `b4d58bc2` (4e)
**Scope:** repository selection and authorization only. No schema was invented where a
canonical store already existed.

---

## 1. The defects this phase removes

Two separate defects, which had been conflated:

**D1 — the selected repository was ignored.** `corpus/github.py` resolved its target
repository from `CORPUS_GITHUB_REPO` with a hardcoded default of
`Arkadia-Oversoul-Prism/Arkadia`, and `api/source_connections.build_corpus_source()`
read `self.repo` rather than the `repository` the caller had selected. A user who
selected `Personal-Writer/novel` synced Arkadia's own corpus. Every project silently
pointed at one repository, so "which repository is this project about?" was not a
question the system could answer.

**D2 — there was no project-scoped repository record at all.** The only place a
repository appeared was the per-user GitHub connection, and that field is a *corpus
sync target*, not a statement about a project. Measured before this phase:

| Question | Answer before Phase 4 |
|---|---|
| Can a project declare a repository? | No |
| Can a project declare **several**? | No |
| Is the declaration distinct from the connection? | No — one user field |
| Can access be verified before work begins? | No |
| Does losing the connection revoke access? | Not modelled |

---

## 2. The model: declaration is not authorization

This is the load-bearing distinction of the phase, and the reason the panel says what
it says.

- **Linking is a declaration.** A row in `project_repositories` records that a project
  *is about* `owner/name@branch`. It grants nothing. It survives the connection that
  once authorized it, because the project is still about that repository.
- **Authorization is a reading.** It is taken with the caller's own GitHub connection,
  at link time and again on demand (`POST …/verify`). It is stored as a *timestamped
  observation*, and `summarize_authorization()` recomputes the effective state on every
  read. **A stored `verified` reading never authorizes**; when the connection is gone,
  the authorization drops to `no_connection` without anyone rewriting the row.

The distinction is why `verified_permissions` is reported as *what the token said*
(`token reports: pull`) rather than as a capability the application grants. The
console never claims write authority.

---

## 3. Changes

### 4a — honour the selection, remove the default (`7c5fa6ac`)

`corpus/github.py`
- `valid_repository(slug)` and `_REPO_SHAPE = ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$`.
- `is_configured()` is now always true; an unset repository is unconfigured, not
  silently Arkadia's.
- The docstring example that read `"Arkadia-Oversoul-Prism/Arkadia"` now reads
  `"owner/name"`. An example is a copyable default.

`api/source_connections.py`
- `build_corpus_source()` calls `obj.set_repository(selected)`; validated at `connect()`
  time, so a bad slug is refused when it is stored rather than at sync time.

Verified rejects: `../../etc/passwd`, `https://evil/x`, `owner/repo?x=1`, `owner`,
`a/b/c`.

### 4b — project-scoped authorization (`5f1c05fa`)

New `solspire/repository_access.py`:
- `verify_repository_access(user, owner, repo)` — one GitHub call to
  `GET /repos/{owner}/{repo}`, read with **only the caller's connection token**.
- Terminal readings: `verified`, `no_connection`, `not_found`, `forbidden`,
  `credential_rejected`, `unreachable`, `invalid_slug`. A transport failure is a
  reading, not an exception.
- `summarize_authorization(row, *, has_connection)` — the effective state, recomputed.

Schema (both substrates): `default_branch`, `verified_at`, `verified_permissions`,
`verified_state` on `project_repositories` — `solspire/project_store.py::_migrate`
(SQLite) and `solspire/project_db.py` (Postgres).

Routes in `solspire/console_router.py`, all gated by `require_project_owner`
(404 for missing, legacy-NULL-owner, and cross-owner alike): list, link, verify, unlink.

### 4c — resolution: authorize **and** read (`478b4ca3`)

- `observe_branch_access(user, owner, repo, branch)` reads the branch head with the
  caller's token, so "authorized" and "readable" are separate facts.
- `resolve_project_repositories(user, project_id)` returns only repositories that are
  *both* authorized and readable; `RESOLUTION_LIMIT` bounds the fan-out.
- `GET /solspire/projects/{id}/repository-resolution`.
- OpenAPI operation pin `359 -> 361` in
  `tests/test_openapi_security_production_contract.py`.

### 4d — the console surface (`12868df6`)

`web/arkadia_console/src/components/projects/ProjectRepositoriesPanel.tsx`, mounted in
`ProjectsPage.tsx` `ProjectDetail` beside `ProjectRuntimeCanvas`.

- Empty state states plainly that nothing is attached implicitly.
- Per-repository authorization pill, with copy for every terminal reading.
- **Check access** re-takes the reading; **Resolve access** reads the branch head and
  shows `head <sha> · protected`, or `not read: <reason>`.
- **Unlink** removes the declaration only and says so — the external repository is
  untouched.
- Failures surface in `project-repositories-error`; no optimistic success.

### 4e — layer repair (`b4d58bc2`)

4b/4c introduced two inversions the architecture suite caught:

```
solspire/console_router.py:    Layer 2 imports from Layer 1: 'api.source_connections'
solspire/repository_access.py: Layer 2 imports from Layer 1: 'api.source_connections'
```

The freeze rule says fix the import, not register debt, so credential access is now
injected by the composition root — the pattern `api/nodes.py` already uses for its
routers (ADR-014 Decision 4):

- `repository_access.configure_credential_source(resolver)`.
- **Unwired is the safe state:** `_CREDENTIAL_SOURCE is None` makes every reading
  `no_connection`, so nothing is authorized. A resolver that raises is a reading.
- `api/main.py` injects `lambda user: get_connection(user, "github")` and logs when the
  wiring is skipped.
- `console_router` uses `connection_present()` instead of reading the vault.

`api/main.py` remains within its 2600-line budget: **2578** lines.

---

## 4. Security properties and how each is proven

| Property | Proof |
|---|---|
| The deployment's `GITHUB_TOKEN` never authorizes a user | `repository_access.py` contains no `GITHUB_TOKEN` and no `os.environ` (contract test); the module cannot reach the vault except through the injected resolver |
| Unwired fails closed | `test_an_unwired_credential_source_authorizes_nothing` — no resolver means `no_connection`, zero HTTP calls |
| A broken vault is a reading, not a crash | `test_a_failing_resolver_is_a_reading_not_a_crash` |
| The seam is wired in production | `test_the_composition_root_wires_the_credential_source`; measured at import: resolver `None` before `import api.main`, wired after, and a user with no connection still reads `no_connection` |
| Losing the connection revokes authorization | `summarize_authorization` recomputes from `has_connection`; a stored `verified` row reads `no_connection` |
| No implicit repository | adapter has no default; panel, endpoints and adapter carry no Arkadia literal |
| Permissions are not presented as a grant | `test_the_panel_attributes_permissions_to_the_token`, `test_detector_flags_a_write_authority_claim` |
| Every console path is served | routes derived from the **live** OpenAPI document, not restated from the panel |
| Layer direction holds | `tests/architecture` **11 passed** |

---

## 5. Tests and negative controls

`tests/test_project_repository_authorization.py` — 27 nodes. Exercises the real vault
through the real seam; only the *wiring* is supplied by the fixture, exactly as
`api/main.py` supplies it in production.

`tests/test_console_project_repositories_contract.py` — 16 nodes, derived from the live
OpenAPI. Each detector has a negative control that feeds it the shape it must reject:
a swallowed failure, a write-authority claim, an implicit Arkadia attachment.

Measured: **54 passed** across `tests/architecture/`, the authorization suite and the
console contract suite. Console build: `tsc --noEmit && vite build`, 184 modules.

---

## 6. Full-suite measurement

Baseline `main` @ `4f8dfc84` and branch head, same environment, same command
(`-q -rEf --continue-on-collection-errors`). The failing/error **node set** is compared,
never the counts.

The `main` worktree carries 10 additional failures in
`tests/test_mission_lifecycle_adapter_contract.py` because it has no
`web/arkadia_console/node_modules/typescript`; that is an environment delta, not a
regression, and is excluded from the comparison.

The architecture node `test_no_layer_inversions` was the only branch-only node after
4d and is repaired in 4e.

`tests/test_openapi_security_production_contract.py::test_all_composed_operations_have_adjudicated_security_boundaries`
passed on the first full-suite run of this branch and failed on the second, on the
assertion `schema["paths"]["/api/forge"]["post"]["security"] == [{"SovereignKeyHeader": []}]`,
which read `[]`. It passed again on the third run, and passes in isolation (25 passed)
and in every subset tested (first 112 files, next 112 files, and both combined), so no
subset reproduces it. The classification is computed by
`api/openapi_security.py::_boundary` from `inspect.getsource(route.endpoint)` and cached
on first call, so a source-read failure degrades forge to `anonymous_no_auth_guard`.
Recorded as an **unresolved intermittency in the OpenAPI security oracle**, not as a
property of this change: the forge handler is untouched by Phase 4.

### Measured node sets

| Tree | Failed | Error | Nodes |
|---|---|---|---|
| `main` @ `4f8dfc84` | 13 | 1 | 14 (10 environment-only) |
| branch, run 1 (4d) | 4 | 1 | 5 (`test_no_layer_inversions` branch-only) |
| branch, run 2 (4e) | 4 | 1 | 5 (openapi node instead of architecture) |
| branch, run 3 (4e) | 3 | 1 | **4** |

Run 3's set — `test_ais_w2_living_gate_grove_handoff`,
`test_canonical_browser_report`, `test_github_webhook_surface_inventory` and the
`test_autonomy.py` collection error — is exactly `main`'s set minus the 10
environment-only `test_mission_lifecycle_adapter_contract.py` nodes. **Node-set delta
against `main`: zero.**

---

## 7. What this phase does **not** do

Stated plainly so a later phase does not mistake the surface for the capability:

- **One GitHub identity per user.** `project_repositories` holds many declarations, but
  every reading uses the single `github` connection. A project cannot hold credentials
  for two GitHub accounts, and there is no per-project credential.
- **No OAuth flow.** The connection is a pasted token in the vault
  (`api/source_connections.py`), not an authorization-code flow with account selection.
- **No webhooks.** No repository push/PR observation; `observe_branch_access` is a poll.
- **No per-repository read/write separation.** The token's own scopes decide.
- **Google Drive is a service-account connector**, not a user OAuth connection:
  `SOURCES["gdrive"]["fields"] == ["folder_id", "service_account_json", "api_key"]`.
  No account selection, no per-project folder binding, no disconnect/revoke.
- **Dropbox does not exist** in the registry. `SOURCES` is
  `github, gdrive, joplin, obsidian`.
- **No Engineering Lab execution from a project repository.** Resolution produces a
  readable, authorized repository; it does not create a workspace, branch, or PR.

---

## 8. Next action

Phase 5 depends on Phase 4's resolution output: an authorized, readable repository plus
a project scope is the precondition for an isolated execution workspace. The minimum
missing contract is a project-scoped execution identity binding
`(project_id, repository_id, session_id)` — today the Lab is session-scoped with no
project identifier, which is why a workspace-level proposal to run to evidence thread
does not yet exist.
