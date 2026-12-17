# Project creation — browser and database evidence

Commission: `ARKADIA-ONE-PROJECT-CREATION-001`.
Branch: `feat/arkadia-one-project-creation`.

Produced against the local canonical FastAPI process connected to the canonical
PostgreSQL store, using two disposable dev-mode test subjects:

- primary: `arkadia-one-project-create-20261216`
- isolation: `arkadia-one-project-create-other-20261216`

The browser build used `VITE_ARKADIA_TEST_IDENTITY=1`. No Firebase web
configuration or test credential was available, so this is **not** production
Firebase authentication. The backend owner still comes from the canonical
`require_auth` dependency.

## Screenshots

| File | Shows |
| --- | --- |
| `01-zero-projects.png` | Primary identity: `0 project(s) reported`, empty-state copy, Create project action |
| `02-create-form.png` | Create form open; name input focused |
| `03-validation-error.png` | Blank submit: `Enter a project name.`; no request |
| `04-filled-form.png` | Name and description filled before submit |
| `05-created-selected.png` | Success notice, selected project row, inspector project and canonical workspace |
| `06-after-reload.png` | Same project restored as selected after reload; no duplicate POST |
| `07-mobile-create.png` | 390×844 nav sheet with the full create form inside the viewport |
| `08-other-identity-zero.png` | Different identity: zero projects; first identity's project and name absent |

## Measured results

| Check | Result |
| --- | --- |
| Primary zero state | `0 project(s) reported` |
| Name focus after opening | `project-create-name` |
| Blank validation | `Enter a project name.` |
| Created project | `8fc404f2-1f1b-491b-a494-017a8118d039` |
| Selected after create | `aria-pressed="true"` |
| Left-rail active project | `Arkadia One Creation Verification · #18d039` |
| Inspector | project name, full id, `active`, canonical workspace `ea78601c-… · canonical_solspire` |
| Success notice | `Created “Arkadia One Creation Verification” · #18d039. It is selected and ready.` |
| Project count after create | `1 project(s) reported` |
| POST `/solspire/projects` | 1 |
| POST body | `{"name":"Arkadia One Creation Verification","template_id":"enterprise","metadata":{"description":"Created from Arkadia One to verify canonical PostgreSQL persistence."}}` |
| POST `/api/lab/engineering/sessions` | 0 |
| Reload selection | `aria-pressed="true"` |
| POST `/solspire/projects` after reload | still 1 |
| Mobile form | present; name input at x=42, width=235 inside 390px |
| Other identity project count | `0 project(s) reported` |
| Other identity sees first project row / name | 0 / 0 |
| Console errors | none |

The only write requests in the recorded journey were:

1. `POST /solspire/projects` — the requested project.
2. `POST /solspire/projects/{id}/conversations` — the canonical project
   conversation opened when the new project was selected.

There was no mission, Engineering Lab session, authorization grant or
execution. The conversation create logged one `conversation_created` project
event; that is the conversation record, not a mission.

Raw request log and page-level evidence: `evidence.json`.

## PostgreSQL evidence

Read-only query against the configured canonical PostgreSQL store:

```text
project_id   8fc404f2-1f1b-491b-a494-017a8118d039
name         Arkadia One Creation Verification
status       active
owner_uid    arkadia-one-project-create-20261216
description  Created from Arkadia One to verify canonical PostgreSQL persistence.
template_id  enterprise
children     conversations=1, events=1 (conversation_created),
             tasks=0, files=0, memory=0, repositories=0
```

Machine-readable copy: `postgres-evidence.json`.

The verification project is owned by the disposable dev-mode subject above, so
it is not visible to a real user's Firebase identity. To remove it after review,
archive it through the canonical route
`POST /solspire/projects/8fc404f2-1f1b-491b-a494-017a8118d039/archive`; do not
delete rows directly.

## Vercel preview

The repository's existing Vercel integration built this branch and reported the
preview **Ready**:

`https://arkadia-one-git-feat-arkadia-one-project-creation-arkadia-prism.vercel.app`

The preview is protected by Vercel SSO: an unauthenticated request returns 302
to `vercel.com/sso-api`. No protection-bypass secret was available, so the
preview was not exercised in a browser. No production domain, DNS or Render
configuration was changed.

## Commands

```bash
cd apps/arkadia-one
./node_modules/.bin/tsc --noEmit
./node_modules/.bin/vitest run
./node_modules/.bin/vite build

cd ../..
env -u DATABASE_URL .venv/bin/python -m pytest tests/test_solspire_project_creation.py -q
env -u DATABASE_URL .venv/bin/python -m pytest \
  tests/test_solspire_ownership.py \
  tests/test_solspire_mixed_ownership.py \
  tests/test_project_scoped_context_contract.py \
  tests/test_arkadia_one_vertical_slice.py \
  tests/test_solspire_postgres_persistence_contract.py -q
```

Note: the local shell exports `DATABASE_URL` for the running API. The test
commands unset it so the fixture-scoped SQLite stores are used; the PostgreSQL
persistence evidence above was read separately from the live canonical store.
