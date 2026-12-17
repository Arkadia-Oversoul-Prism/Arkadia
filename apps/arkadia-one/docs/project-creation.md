# Arkadia One — canonical project creation

Commission: `ARKADIA-ONE-PROJECT-CREATION-001`.
Application: `apps/arkadia-one/`.
Branch: `feat/arkadia-one-project-creation`.
Starting `main`: `879d479280be520c3954153d1a037a84c3921671` (`feat: deliver unified Arkadia One conversational workspace`, #779).

This document records the creation flow, the canonical endpoint it reuses, the
server-side ownership and persistence evidence, the regression and browser
results, and the environment blockers.

## 1. What changed

The Projects section in the navigation rail previously only listed existing
projects. It now has a clearly visible **Create project** action.

Frontend:

- `components/ProjectSelection.tsx` — create trigger, compact form (required
  name, optional description), inline validation, pending/cancel, success and
  failure states, refresh action.
- `lib/projectCreation.ts` — client-side draft validation and truthful error
  mapping.
- `web/arkadia_console/src/lib/projectContext.tsx` — additive
  `createProject(input)` on the existing `ProjectProvider`. It posts to the
  canonical endpoint, selects the server-returned project, refreshes the
  canonical list, and holds the returned record only until the refresh includes
  it. There is no frontend project database.
- `src/workspace.css` — compact, full-width form styles for the rail and the
  mobile sheet.

Backend:

- `solspire/console_router.py` — the existing `POST /solspire/projects`
  endpoint already derived ownership from `require_auth`. It now also trims the
  name, rejects an empty or over-200-character name, and rejects a non-text or
  over-1000-character `metadata.description`. Template and metadata validation
  are unchanged.

No second project table, authentication provider, mission store, authorization
system or execution path was introduced.

## 2. Canonical contract

`POST /solspire/projects` (`solspire/console_router.py`):

```json
{
  "name": "Arkadia One Creation Verification",
  "template_id": "enterprise",
  "metadata": { "description": "Optional short description" }
}
```

- `name` is required. Whitespace-only names are rejected with 400.
- `template_id` defaults to `enterprise`; unknown templates are rejected by
  `solspire.project_templates.instantiate_project_metadata`.
- `metadata.description` is optional, must be text, and is limited to 1000
  characters. `project_runtime` remains system-managed and cannot be supplied.
- Ownership is always `user["uid"]` from the canonical `require_auth`
  dependency. A client-supplied `owner_uid`, `owner` or `metadata.owner` is
  never authoritative.
- The response is `{ "ok": true, "project": <canonical Project.to_dict()>,
  "integration_health": ... }`. The project id is the persisted UUID.
- Persistence is the existing canonical PostgreSQL-backed
  `ProjectManager.create` (`DATABASE_URL` → `solspire.project_db`), with the
  SQLite fallback used only by local tests.

The UI sends the trimmed name and description, then refreshes
`GET /solspire/projects`. The returned record is shown and selected only after
the POST succeeds. A failed POST leaves the list unchanged and the form open.

## 3. Creation behavior and boundaries

- Successful creation refreshes the canonical list, selects the new project,
  updates the inspector, and remembers the selection in the existing
  session-scoped project selection store.
- Selecting the project loads or creates its canonical project conversation
  (`POST /solspire/projects/{id}/conversations`). This is the conversation
  context, **not** an Engineering Lab session, mission, authorization grant or
  execution.
- Creation never posts to `/api/lab/engineering/sessions`, never creates a
  mission, and never authorizes an operation.
- A selected project grants no additional authority. The existing mission
  lifecycle still requires explicit human authorization and bounded
  `READ`/`LIST`/`GIT_STATUS` execution.
- A failed, unauthenticated, forbidden, rate-limited or unreachable request
  never renders a project as created. Transport failures say the creation is
  unconfirmed and ask the user to refresh before retrying.
- Duplicate form submission is blocked synchronously by a ref as well as by the
  disabled pending button.
- A real sign-out clears the remembered selection and the transient created
  record; the next identity's live list is revalidated before a selection is
  trusted.

## 4. Verification

Frontend (`apps/arkadia-one`):

```text
tsc --noEmit                         passed
vitest run                           153 passed, 14 files
vite build                           passed (75 modules)
```

New focused frontend tests:

- `src/lib/projectCreation.test.ts` — required name, name/description limits,
  auth/forbidden/validation/transport error mapping.
- `src/components/ProjectSelection.test.tsx` — zero-project state, create action,
  blank-name error, canonical POST body, list refresh, selection, description
  read from `metadata.description`, no Lab session POST, server failure without
  a phantom, duplicate-submission guard, reload/remount restore, stale
  remembered project dropped for another identity.

Backend:

```text
tests/test_solspire_project_creation.py                 10 passed
tests/test_solspire_ownership.py                        51 passed
tests/test_solspire_mixed_ownership.py
tests/test_project_scoped_context_contract.py
tests/test_arkadia_one_vertical_slice.py
tests/test_solspire_postgres_persistence_contract.py    27 passed, 1 skipped
```

The PostgreSQL contract test is skipped unless
`ARKADIA_TEST_DATABASE_URL` points at a disposable database; the persistence
evidence below was instead read directly from the configured canonical
PostgreSQL store.

### PostgreSQL evidence

The browser-created project was verified read-only in the configured canonical
PostgreSQL database:

```text
project_id   8fc404f2-1f1b-491b-a494-017a8118d039
name         Arkadia One Creation Verification
status       active
owner_uid    arkadia-one-project-create-20261216
description  Created from Arkadia One to verify canonical PostgreSQL persistence.
template_id  enterprise
children     project_conversations=1 (Project conversation),
             project_events=1 (conversation_created),
             tasks=0, files=0, memory=0, repositories=0
```

The child conversation and its `conversation_created` event are the canonical
project conversation opened by selection. They are not a mission, Lab session,
authorization or execution. Raw evidence:
`verification/project-creation/postgres-evidence.json`.

## 5. Browser evidence

Browser journey run against the local canonical FastAPI process connected to
the canonical PostgreSQL store, at 1440×1000 and 390×844. A second Vite process
with a different disposable test subject was used for the isolation check.

| Check | Result |
| --- | --- |
| Zero-project identity sees `0 project(s) reported` and the Create project action | Pass |
| Blank submit shows `Enter a project name.` and makes no POST | Pass |
| Filled form posts `{name, template_id:"enterprise", metadata:{description}}` | Pass |
| Success notice names the new project and says it is selected | Pass |
| New project row is `aria-pressed="true"`; left rail, inspector and workspace show it | Pass |
| `POST /solspire/projects` count is exactly 1 | Pass |
| No `POST /api/lab/engineering/sessions` occurs | Pass |
| Reload restores the same project row as selected; no second project POST | Pass |
| Mobile 390px rail sheet shows the full create form inside the viewport | Pass |
| A different identity sees `0 project(s) reported` and cannot see the first project or its name | Pass |
| Console errors | None |

Screenshots and raw request evidence:
`verification/project-creation/`. See
[`verification/project-creation/README.md`](../verification/project-creation/README.md).

The browser used the repository's documented dev-mode test identity
(`VITE_ARKADIA_TEST_IDENTITY=1`). No Firebase web configuration or test
credential was available in this environment, so the same flow could not be
exercised against production Firebase. The backend endpoint still derives the
owner from the canonical `require_auth` dependency; the production Firebase
path is unchanged. This limitation is recorded rather than marked passed.

## 6. Deployment

No production domain, DNS, Render configuration, database configuration or
authentication/authorization semantics were changed. The feature uses an
existing canonical endpoint, so no new backend service or environment variable
is required. The app remains an independent Vite build suitable for the
existing Vercel preview/production configuration.

The repository's existing Vercel integration produced a preview for this branch
and reported it **Ready**:

`https://arkadia-one-git-feat-arkadia-one-project-creation-arkadia-prism.vercel.app`

The preview is protected by Vercel SSO (a request returns 302 to
`vercel.com/sso-api`). No protection-bypass secret was available, so the
preview was not authenticated in a browser. The Ready build confirms the
independent Vite configuration; it is not a production activation.

## 7. Known limitations

- Production Firebase sign-in and sign-out/re-authentication could not be
  exercised without Firebase web configuration. The local journey uses the
  canonical dev-mode identity and is labelled as such.
- The project creation response includes the existing `integration_health`
  probes; creation waits for that response. In this environment it completed
  normally, but a slow external runtime probe can lengthen the pending state.
- The Vercel preview is Ready but SSO-protected; no bypass secret was available,
  so no authenticated preview run was performed.
- The verification project is owned by the disposable dev-mode subject
  `arkadia-one-project-create-20261216`; it is not visible to a real user's
  Firebase identity.
