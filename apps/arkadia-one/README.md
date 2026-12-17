# Arkadia One

The authenticated project-to-evidence vertical slice:

```
sign in -> create or select a project -> create a bounded mission
-> explicitly authorize -> execute read-only work -> inspect real evidence
-> reload and resume the server-confirmed mission
```

## What this app is

This is an isolated Vite/React/TypeScript application at `apps/arkadia-one`. It
is a **surface**, not a second backend. It imports the canonical contracts from
`web/arkadia_console/src`:

| Concern | Canonical module |
|---|---|
| identity | `contexts/AuthContext.tsx` (Firebase; backend verifies the ID token) |
| project + workspace | `lib/projectContext.tsx` |
| transport and endpoint registry | `lib/apiClient.ts`, `lib/endpoints.ts` |
| mission lifecycle | `components/lab/missionContract.ts` |
| run/evidence types | `components/lab/labRunTrace.ts` |

No authentication provider, project database, mission store or authorization
system is created here.

## Unified workspace

The app opens into one conversation-first workspace:

- **Left rail** — Arkadia identity, new conversation, conversation search,
  conversation history, projects (select / switch / create) and account.
- **Central canvas** — the Arkana conversation, or the selected project's console
  (Overview, Files, Knowledge, Engineering Lab, Missions, Artifacts, Activity &
  Evidence).
- **Right inspector** — eight collapsible sections: project identity, current
  conversation, current work, workspace activity, engineering, knowledge,
  authority and evidence.

Project tools are never global navigation; they appear inside the project
console. On mobile the rail and the inspector are full-height sheets and a
bottom bar (`Arkana · Project · Context · Menu`) owns the primary actions.

The MVP mission workflow is unchanged and lives in the project console's
Missions tab. A general conversation is a canonical Knowledge OS thread; a
project-scoped turn is written to the canonical SolSpire project conversation
record. There is no second chat-history store, no second project database and no
second identity provider.

See [`docs/flagship-workspace.md`](docs/flagship-workspace.md) for the
navigation architecture, design system, capability inventory, status vocabulary
and known limitations, and
[`docs/unified-workspace.md`](docs/unified-workspace.md) for the API integration
map. Browser evidence is recorded in
[`verification/flagship-one/README.md`](verification/flagship-one/README.md).

## Create a project

The Projects section in the left rail has a **Create project** action. It posts
to the canonical `POST /solspire/projects`; the server derives ownership from the
verified identity, persists the project through the canonical SolSpire store,
and returns the persisted UUID. The provider refreshes the canonical list,
selects the new project, and binds its canonical workspace. There is no
frontend project database and no client-side ownership field.

Creating a project does not create a mission, Engineering Lab session,
authorization grant or execution. Selecting the new project opens or loads its
canonical project conversation. The endpoint and validation are documented in
[`docs/project-creation.md`](docs/project-creation.md); browser and PostgreSQL
evidence is in
[`verification/project-creation/README.md`](verification/project-creation/README.md).

## Local development

```bash
cd apps/arkadia-one
corepack pnpm install
corepack pnpm run dev     # http://localhost:5200
```

The Vite dev server proxies `/api` and `/solspire` to `http://localhost:8000`.

## Build

```bash
cd apps/arkadia-one
corepack pnpm run build   # tsc --noEmit && vite build
corepack pnpm test        # vitest run
```

## Vercel project

- **Root directory:** `apps/arkadia-one`
- **Framework:** Vite
- **Install command:** `pnpm install --frozen-lockfile`
- **Build command:** `pnpm run build`
- **Output directory:** `dist`

These values are recorded in `apps/arkadia-one/vercel.json`. The app is
configured to build independently; creating or deploying the Vercel project is a
human decision and is not performed by this branch.

## Environment variables

Public client configuration only. Never commit secrets or service-account
credentials.

| Variable | Purpose |
|---|---|
| `VITE_FIREBASE_API_KEY` | Firebase Web API key |
| `VITE_FIREBASE_AUTH_DOMAIN` | Firebase auth domain |
| `VITE_FIREBASE_PROJECT_ID` | Firebase project id |
| `VITE_FIREBASE_APP_ID` | Firebase Web app id |
| `VITE_API_BASE_URL` | Optional cross-origin Arkadia API base; same-origin when unset |

For the canonical deployment, set `VITE_API_BASE_URL=https://arkadia-qzu4.onrender.com`
in the Vercel project. The Render backend must admit
`https://arkadia-one.vercel.app`; `api/main.py` always includes that exact origin
in addition to any `CORS_ALLOWED_ORIGINS` values.

A deployment may instead replace `public/firebase-config.js` with
`window.__ARKADIA_FIREBASE_CONFIG__ = { apiKey, authDomain, projectId, appId }`.

There is no development authentication bypass in a production bundle. The
disposable test-identity seam in the canonical `AuthContext` is gated by
`import.meta.env.DEV` and an explicit `VITE_ARKADIA_TEST_IDENTITY=1` opt-in, and
a production backend rejects its unsigned token.

## Isolated execution runtime

`READ` and `LIST` execute on the canonical API's isolated runtime worker when
`ARKADIA_RUNTIME_WORKER_URL` is configured. The app reads worker readiness from
the canonical project `integration-health` endpoint and shows the transport, worker
reachability, signature, image digest, runtime, smoke-test and work-root checks.
When the worker is not configured or not ready, execution is refused by the
canonical API with HTTP 503 and no run is created; the app never substitutes a
local Docker probe, a simulated run or fabricated evidence. A refused or blocked
worker attempt leaves the mission `AUTHORIZED` so it can be retried after the
worker recovers.

## Read-only boundary

The mission execution capability is exactly `READ`, `LIST` and `GIT_STATUS`.

- `READ` and `LIST` are sent to the existing Lab bounded-execute route with
  `requires_write: false`. The session must be project-bound to the selected
  project and the canonical workspace.
- `GIT_STATUS` is the existing read-only repository observation
  (`GET /api/lab/engineering/repository`). The request carries the session id,
  so the backend enforces a usable session-scoped grant naming `git_status`.
- No write, commit, push, merge, deploy or self-authorization control exists.

A run stops at `READY_FOR_REVIEW` / `VERIFYING`. The surface renders that as a
proposal awaiting human review, never as acceptance or completion.
