# Arkadia One — unified conversational workspace

> **Superseded in part.** The flagship pass replaced the rail's capability
> lenses and its `Arkana / SolSpire` tab strip with a conversation-first rail and
> a project console. For the current navigation architecture, design system,
> status vocabulary and capability inventory read
> [`flagship-workspace.md`](flagship-workspace.md); §1, §6 and §10 below describe
> the earlier shell and are kept for provenance.

Commission: `ARKADIA-ONE-FRONTEND-002` (parent `ARKADIA-ONE-FRONTEND-001`).
Application: `apps/arkadia-one/`.
Branch: `feat/arkadia-one-unified-workspace`.
Starting `main`: `11918be7f127a7fc17ef325a6228106b922b69bf`.

This document records what was integrated, the contracts consumed, the artifact
contract, the security and authority boundary, the regression evidence, the
deployment recommendation, and the known limitations. It is the companion to the
pull request, not a replacement for it.

## 1. What changed

The existing MVP (project → mission → explicit authorization → bounded read-only
execution → recorded evidence → human review) is unchanged. It is mounted once in
the new shell and remains reachable from the rail (`Mission`).

The workspace adds:

| Workstream | Delivered surface |
| --- | --- |
| A. Arkana | `components/conversation/ConversationCanvas.tsx`, `lib/conversation.ts`, `lib/useWorkspace.ts` |
| B. Solariun | `lib/artifacts.ts`, `components/artifacts/ArtifactRenderer.tsx` |
| C. Projects and continuity | `lib/sessionStore.ts`, `components/ProjectSelection.tsx`, project-scoped conversation binding |
| D. Contextual capabilities | `components/capabilities/CapabilitiesPanel.tsx`, `lib/capabilities.ts` |
| E. Workspace shell | `components/workspace/WorkspaceShell.tsx`, `LeftRail.tsx`, `Inspector.tsx`, `src/workspace.css` |

Conversation is the default landing view. The central canvas is dominant. The
inspector is collapsible on desktop and a sheet on narrow viewports.

## 2. Canonical sources only

No second identity, project database, mission store or authorization system was
created. `src/canonical.ts` re-exports the canonical modules; every new surface
imports through it.

| Concern | Canonical module | Use here |
| --- | --- | --- |
| Identity | `contexts/AuthContext.tsx` | sign-in threshold, test-identity label, sign-out |
| Project + workspace | `lib/projectContext.tsx` | active project, canonical workspace, project list |
| Transport | `lib/apiClient.ts` | bearer injection, `ApiError` classification |
| Endpoint registry | `lib/endpoints.ts` | every route below |
| Arkana JSON + SSE | `lib/arkana.ts` | `streamArkana`, `askArkana` |
| Project conversation adapter | `lib/projectConversation.ts` | list/create/append project turns |
| Mission lifecycle | `components/lab/missionContract.ts` | unchanged, via `MissionPanel` |
| Markdown | `components/arkana/MarkdownViewer.tsx` | one sanitising renderer |
| Knowledge record presentation | `pages/knowledge/knowledgeContracts.ts` | `recordTitle`, `recordDetail` |

### One additive canonical change

`lib/arkana.ts` hard-coded the session id to a single global localStorage value.
Arkadia One keeps one session per conversation and must send an **empty** session
id for project-scoped turns (the project bridge is the writer for that scope).
`streamArkana` and `askArkana` therefore gained an optional trailing
`sessionOverride?: string`. Omitted, behaviour is byte-for-byte unchanged. The
regression test in `src/lib/conversation.test.ts` asserts the request body for
both scopes.

## 3. API integration map

All routes are relative to `API_BASE` (same origin, or `VITE_API_BASE_URL`).
Reads are authenticated by the canonical bearer token.

### Conversation

| Method | Route | Used by | Notes |
| --- | --- | --- | --- |
| POST | `/api/commune/resonance` | `askArkana` fallback | JSON reply + `rag_refs`/`sources`/`memory` |
| POST | `/api/commune/resonance/stream` | `streamArkana` | SSE `status`/`delta`/`done`/`error`; falls back to JSON on 404/501 |
| GET | `/api/commune/threads` | general history | server-owned thread list |
| GET | `/api/commune/threads/{uuid}/messages` | general history | server-owned turns |
| GET | `/solspire/projects/{id}/conversations` | project history | canonical project record |
| POST | `/solspire/projects/{id}/conversations` | new project conversation | creates the record, not a mission |
| POST | `/solspire/projects/{id}/conversations/{cid}/messages` | project turn persistence | bridge: project record + Knowledge OS note + activity event |

### Contextual capabilities

| Method | Route | Used by | Notes |
| --- | --- | --- | --- |
| GET | `/api/canvas` | Inspector, Engineering, Weaver | unified read over Lab/Arkana/Weaver |
| GET | `/api/lab/engineering/repository` | Inspector, Engineering | read-only repository observation |
| GET | `/api/knowledge/status` | Knowledge lens | counts and ontology (nested `vault`/`graph`/`timeline`) |
| GET | `/api/knowledge/graph` | Knowledge lens | accessible nodes/edges |
| POST | `/api/knowledge/search` | Knowledge lens | `{query, modes, top_k}` → records by mode |
| GET | `/solspire/projects/{id}/runtime-context` | SolSpire lens | project store + binding state |
| GET | `/solspire/projects` | `ProjectProvider` | owner-scoped canonical list |
| POST | `/solspire/projects` | `ProjectProvider.createProject` | server-derived owner, canonical persistence; creates no mission/session; see [`project-creation.md`](project-creation.md) |
| GET | `/solspire/workspace` | `ProjectProvider` | canonical workspace binding |
| GET | `/api/me` | `AuthProvider` | unchanged |

### Mission (unchanged)

The existing Lab routes used by `MissionPanel` are untouched: session create,
authorize, bounded execute, run/evidence read, review decision, repository
observation, integration health, gateway catalog.

## 4. Conversation persistence model

There are two scopes and two canonical homes. There is no third store.

**General** conversations are Knowledge OS threads. The session id is the thread
uuid (`sess_*`). The SSE endpoint archives each completed turn into that thread.
History is read from `/api/commune/threads/{uuid}/messages`. A small client
registry (`arkadia_one.conversations.v1`) stores only ids, titles, project
bindings and timestamps — never message content — so a reload can restore the
selection.

**Project** conversations are the canonical SolSpire project conversation
record. The stream is sent with an **empty** session id so the Oracle does not
also archive the turn; `appendProjectTurn` is the single writer. That bridge
composes the project record, the Knowledge OS note and the project activity
event. History is read from the project conversation record.

Consequences:

- Reload restores server-confirmed turns from a canonical read.
- Project switching clears the visible turns before the next read starts, so one
  project's conversation cannot be read as another's while loading.
- Selecting a project or opening a conversation never creates a mission.
- The local registry is a selection convenience, not a history store. If it is
  lost, the server still holds the conversation.
- General history excludes project conversation threads. The bridge stores a
  project turn under the conversation UUID and the thread table does not tag it,
  so the reader accepts canonical `sess_*` general threads plus locally known
  general ids and excludes known project conversation ids.

## 5. Artifact-rendering contract

A typed artifact is produced only when the reply carries structured content.
Prose alone produces no artifact.

| Kind | Source | Schema (validated, unknown fields dropped) |
| --- | --- | --- |
| `code` | any fenced block with an unknown/known language | `language`, `content` |
| `diff` | ```` ```diff ```` | unified diff → `path`, `hunks[{header, lines[{type,text}]}]` |
| `table` | Markdown table in the prose | `columns[]`, `rows[][]` |
| `chart` | ```` ```chart ```` | `{chart:"bar"\|"line", series:[{label,value}], unit?, caption?}` |
| `diagram` | ```` ```diagram ```` | `{variant:"architecture"\|"workflow", nodes:[{id,label,x,y,tone?}], edges:[{from,to,label?}], caption?}` |
| `timeline` | ```` ```timeline ```` | `{steps:[{label,state,detail?}], caption?}` |
| `decision` | ```` ```decision ```` | `{title,status,context,decision,consequences[],deciders[],date?}` |
| `brief` | ```` ```brief ```` | `{title,summary,findings[{title,detail?}],sources[{label,detail?}]}` |
| `document` | ```` ```markdown ```` | `content` rendered with `MarkdownViewer` |

Guarantees:

- **No model markup is executed.** A ```` ```svg ```` block is rendered as code
  text. Raw SVG/HTML is never injected. Diagrams and charts are drawn from
  validated numbers and strings; no node carries a handler, href or role.
- **Bounded input.** Strings are length-capped, numbers coerced and clamped,
  series/nodes/edges/rows capped, unknown fields dropped.
- **Stable identity.** `turnId:kind:ordinal` (for example
  `turn-9:chart:0`), with provenance `{turnId, block, source}`.
- **Graceful degradation.** An unparseable typed block becomes a code artifact;
  it is never silently dropped.
- **Export.** Each artifact copies back to portable Markdown.

**Persistence status.** There is no canonical artifact table, so this phase does
**not** create one. An artifact is derived from the assistant turn, and the turn
itself is durable in its conversation store (Knowledge OS note or project
conversation turn). Consequences:

| Capability | Status |
| --- | --- |
| Stable artifact identity within a turn | Supported |
| Provenance (turn + block) | Supported |
| Durable artifact content | Supported indirectly: the turn is durable; re-parsing is deterministic |
| Independent artifact revisions | **Not supported** — no canonical artifact store; would require a backend contract |
| Cross-conversation artifact library | **Not supported** — same reason |
| Export | Supported via copy-as-Markdown |

This is documented rather than simulated. Adding an artifact store is a
separate, narrowly scoped backend proposal.

## 6. Contextual capability integration

Capabilities are lenses in one drawer, not competing applications.

| Capability | Shown | Truthful unavailable state |
| --- | --- | --- |
| Engineering Lab | repository/branch/head/cleanliness, session state, objective, project ref, authorization ref, agent/automation counts | `Unavailable (state)`; no synthetic session |
| Weaver | session/run counts, blocked/failed counts, poll mode and newest update | `Unavailable (state)`; no synthetic run |
| Knowledge OS | status counts, graph relationships, search results grouped by mode with record id/mode provenance | `Unavailable (state)`; search errors are surfaced verbatim |
| SolSpire | tasks, files, events, repositories, binding state | “Select a project” or the real error |

Every reader validates the shape. An empty or partial body is **not** rendered
as empty success; it throws and the surface reports unavailable. Every read is
bounded at 15 seconds so a hung backend probe becomes a visible unavailable
state instead of an indefinite spinner. This is covered by
`src/lib/capabilities.test.ts`.

## 7. Security and authority boundary

- **Authentication is canonical.** Firebase identity via `AuthProvider`; the
  backend verifies the ID token. No parallel provider and no production bypass.
  The disposable dev-mode test identity is the canonical seam gated by
  `import.meta.env.DEV` and `VITE_ARKADIA_TEST_IDENTITY=1`; it is labelled in the
  UI and inert in a production bundle.
- **Transport is canonical.** `apiRequest` injects the bearer token and classifies
  401 vs 403 vs network failure. Arkadia One adds no fetch wrapper of its own
  except the SSE helper already shared from the console.
- **Read-only boundary preserved.** The only operations exposed by the MVP are
  `READ`, `LIST`, `GIT_STATUS`. The new workspace adds no write, commit, push,
  merge, deploy or self-authorization control. The composer states that Arkana
  cannot execute writes.
- **Evidence approval ≠ mission acceptance.** The MVP copy and tests still assert
  that `READY_FOR_REVIEW` is a proposal and that a human review decision is not
  execution authorization.
- **Untrusted model output.** Markdown is rendered by the canonical sanitising
  viewer. Typed artifacts are data-only; SVG is generated by the renderer from
  validated values. A hostile ```` ```svg ```` block renders as escaped code.
- **Project and user isolation.** Conversation reads are authenticated and
  scoped; switching project clears visible turns before loading. General history
  excludes project conversation threads. The registry never claims a project
  binding for a session it did not see.
- **No new secrets.** Only the existing public Firebase config and optional
  `VITE_API_BASE_URL`.

## 8. Regression and test evidence

Baseline at `11918be7` before changes:

- `pnpm run build`: passed.
- `pnpm test`: **94 passed / 1 failed**. The failure was a pre-existing copy
  assertion in `MissionPanel.test.tsx`: the test requires “not human acceptance”
  and the copy said “not human verification or acceptance”. The copy was aligned
  to the assertion; the assertion was not weakened.

After changes:

- `pnpm exec tsc --noEmit`: passed.
- `pnpm test`: **143 passed / 0 failed** across 12 files.
- `pnpm run build`: passed (74 modules; `dist` 140.97 kB JS + 140.87 kB React +
  170.33 kB Firebase + 24.07 kB CSS before gzip).

Browser verification found and fixed six defects that unit tests alone did not
catch:

| Defect | Fix | Regression guard |
| --- | --- | --- |
| A new general conversation requested messages for a thread that did not exist yet and showed “Thread not found” | `isNew` conversations skip the read; a 404 on a not-yet-created thread is empty history, every other error still surfaces | `conversation.test.ts` (new-thread, 404, 500) |
| A project conversation's Knowledge OS thread appeared in general history | General history accepts canonical `sess_*` threads plus locally known general ids, and excludes project conversation ids | `conversation.test.ts` (project thread excluded) |
| Project epoch-second timestamps rendered as “20783d ago” | Normalise values below `1e12` from seconds to milliseconds | `conversation.test.ts` (epoch seconds) |
| The workspace stylesheet was missing, so mobile stacked the rail above the canvas | Added `src/workspace.css`: three-column desktop, tablet rail + inspector sheet, mobile rail and inspector sheets | Browser: 1024/768/390 overflow 0; rail off-canvas at 768/390 |
| The capability drawer's inner panel covered its own Close button | Drawer is a flex overlay with a fixed header and a scrolling body; panels are static | Browser: Knowledge/Engineering/Weaver/SolSpire open and close |
| A hung backend probe left a capability spinning forever | Every contextual read is bounded at 15s and becomes a visible unavailable state | `capabilities.test.ts` shape guards; browser SolSpire timeout |

New tests:

| File | Coverage |
| --- | --- |
| `src/lib/artifacts.test.ts` | parsing, validation, SVG/script refusal, coordinate clamping, table/diff/decision/brief/timeline, stable ids, export |
| `src/lib/sessionStore.test.ts` | id/title minting, registry upsert/forget, malformed rows, per-scope active selection |
| `src/lib/conversation.test.ts` | project-id typing, thread readers, scope merging, session override, project bridge persistence, new-thread 404, project-thread exclusion, epoch seconds |
| `src/lib/capabilities.test.ts` | canvas/status/graph/runtime/repository readers and shape rejection, nested Knowledge status |
| `src/components/workspace/WorkspaceShell.test.tsx` | three regions, nav sheet, inspector sheet, Escape, aria |
| `src/components/conversation/ConversationCanvas.test.tsx` | Markdown, typed artifact, no script execution, send/cancel/retry, scope badge, error state |
| `src/components/capabilities/CapabilitiesPanel.test.tsx` | Knowledge search + provenance, unavailable states, Engineering/Weaver, SolSpire project gating |
| `src/ArkadiaOneApp.workspace.test.tsx` | conversation-first landing, mission view preserved, project switching isolation, no mission creation, reload restore |

The existing MVP tests remain in the suite unchanged except for the copy
alignment above.

## 9. Acceptance journeys

| Journey | Status | Evidence / blocker |
| --- | --- | --- |
| 1. Conversation | **Blocked at the provider** | The composer reaches `POST /api/commune/resonance/stream`; the backend answers 503 `No Gemini API key configured.` The UI shows “The backend reported a failure: No Gemini API key configured.” and marks the assistant turn `Failed`. No reply is fabricated. Screenshot: `uw-1440-provider-blocked.png`. |
| 2. Create an artifact | **Rendering verified; generation blocked** | A clearly labelled verification turn was written through the canonical project-conversation bridge. All eight kinds rendered (table, chart, diagram, timeline, decision, brief, code, diff), provenance `turn:block`, zero `<script>`/`onload` nodes. The bridge reported `knowledge.status = ingested`. Model generation is blocked by the same missing provider key. Screenshots: `uw-1440-artifacts-*.png`. |
| 3. Investigate a project | **Verified** | Selecting the project binds the canonical SolSpire project and workspace, creates/loads its project-scoped conversation, and the inspector shows the repository branch and binding. Screenshot: `uw-1440-artifacts-top.png`. |
| 4. Engineering execution | **Blocked by the external runtime** | `GET /solspire/projects/{id}/integration-health` did not answer within 15s in this environment; the Mission view keeps `Runtime availability: CHECKING` and creates no session or run. The existing MVP lifecycle tests still pass. Screenshot: `uw-1440-mission.png`. |
| 5. Knowledge retrieval | **Verified** | Status read 42 notes and 276 timeline events; search “Arkadia” returned 12 semantic results, each with record id and mode provenance. The graph reports 0 edges; the UI says so rather than inventing relationships. Screenshot: `uw-1440-knowledge.png`. |
| 6. Resume work | **Verified** | A browser reload restored the project, the same conversation id, the project-scoped composer and the artifact turn. Project count stayed 1; the active project conversation id was unchanged; no mission was created. Screenshot: `uw-1440-reload-restored.png`. |

Journey 4 additionally depends on `ARKADIA_RUNTIME_WORKER_URL` readiness. The
surface does not substitute a simulated run; a refused worker stays refused.

## 10. Browser evidence

Browser evidence was produced with the repository's canonical dev-mode test
identity (`VITE_ARKADIA_TEST_IDENTITY=1`) against a local FastAPI process with no
Firebase credentials. It is **not** production Firebase authentication and is
labelled as a disposable identity in every screenshot. The live Render API
rejects the unsigned token, and no Firebase web configuration or test credential
was available in this environment, so the six journeys could not be exercised
against production. The exact blockers are recorded in `verification/README.md`
and §9; none is marked passed.

Screenshots (all in `verification/`):

| File | Shows |
| --- | --- |
| `uw-1440-landing.png` | Three-column workspace, conversation-first landing, inspector |
| `uw-1440-artifacts-top.png` | Project-scoped turn, Markdown table, bar chart, provenance |
| `uw-1440-artifacts-chart.png` | Chart artifact |
| `uw-1440-artifacts-diagram.png` | Inert SVG architecture diagram |
| `uw-1440-artifacts-decision.png` | Timeline, decision record, brief, code, diff |
| `uw-1440-knowledge.png` | Knowledge status, search results, id/mode provenance |
| `uw-1440-engineering.png` | Repository, branch, session and evidence state |
| `uw-1440-weaver.png` | Governed workflow counts, poll-only state |
| `uw-1440-solspire.png` | Project coordination and the bounded timeout state |
| `uw-1440-mission.png` | The unchanged MVP mission workflow inside the shell |
| `uw-1440-provider-blocked.png` | Truthful 503 provider error; assistant `Failed` |
| `uw-1440-reload-restored.png` | Project and conversation restored after reload |
| `uw-1024-*.png`, `uw-768-*.png`, `uw-390-*.png` | Tablet and mobile layouts, nav and inspector sheets |

Measured in the browser:

| Width | Horizontal overflow | Canvas width | Rail | Unnamed buttons |
| --- | --- | --- | --- | --- |
| 1440 | 0 | 818 | persistent | 0 |
| 1024 | 0 | 752 | persistent | 0 |
| 768 | 0 | 768 | sheet (`-320` → `0`) | 0 |
| 390 | 0 | 390 | sheet (`-320` → `0`) | 0 |

Escape closes the nav and inspector sheets at 768 and 390. The desktop and
tablet runs produced no page errors, no HTTP 4xx/5xx (other than the intentional
503 provider probe), and no console errors.

## 11. Deployment architecture recommendation

Retain the independent Vercel application. Do not touch the Render deployment.

- **Vercel project:** root `apps/arkadia-one`, framework Vite, install
  `pnpm install --frozen-lockfile`, build `pnpm run build`, output `dist`
  (already in `vercel.json`).
- **Environment:** `VITE_FIREBASE_*` public config and, if cross-origin,
  `VITE_API_BASE_URL=https://arkadia-qzu4.onrender.com`. No secrets.
- **CORS:** the Render backend already admits `https://arkadia-one.vercel.app`;
  a preview domain needs to be added to `CORS_ALLOWED_ORIGINS` by a human.
- **SSE:** the stream route is same-origin or CORS-enabled; the app falls back to
  JSON on 404/501. Vercel must not buffer the SSE response; the existing function
  configuration already serves the app statically and proxies the API origin.
- **SPA routing:** `vercel.json` rewrites all paths to `index.html`, so a refresh
  on any route restores the shell.
- **Preview:** create an isolated preview only with existing credentials and
  permissions. No production domain, DNS or backend configuration change is
  authorised.

**Recommendation:** ship the app as an independent Vercel surface pointed at the
existing Render API. Keep the corporate Render site and its configuration
untouched. Treat any move to a unified origin as a separate, human-approved
change.

## 12. Known limitations and blocked journeys

1. **No Firebase web configuration in this environment.** The live Render API
   rejects the unsigned dev-mode token. Real Firebase-authenticated browser
   journeys cannot be exercised here without credentials the commission did not
   provide. Local dev-mode evidence is labelled as such.
2. **No canonical artifact store.** Artifacts are derived from durable turns;
   independent revisions and a cross-conversation library are not supported.
3. **General conversation project filtering is client-side.** Knowledge OS
   threads carry an integer `project_id`; SolSpire project ids may be UUIDs. The
   app does not send a non-integer id to the Oracle and does not invent a mapping.
   General history is therefore shown as general, and project history comes from
   the project record. Project conversation threads are excluded from general
   history by id convention and the local registry.
4. **Weaver is poll-only.** The unified canvas reports counts and the newest poll;
   there is no live orchestration stream.
5. **Runtime execution depends on the external worker.** The integration-health
   probe did not answer in this environment, so Journey 4 is blocked and the
   Mission view remains `CHECKING`. The surface never substitutes a simulated
   run. The probe's own latency is an external-runtime issue, not a frontend
   fallback.
6. **The Arkana provider key is absent.** Conversation generation is blocked by
   `No Gemini API key configured.` The workspace renders the error verbatim and
   does not fabricate a reply or a successful stream.
7. **No independent artifact revision UI.** Adding one requires a backend
   contract and is out of scope for this phase.

## 13. Reproduction

```bash
cd apps/arkadia-one
corepack pnpm install --frozen-lockfile
corepack pnpm exec tsc --noEmit
corepack pnpm test
corepack pnpm run build
```

Local browser run (canonical dev-mode test identity, not production auth):

```bash
# terminal 1 — canonical API (dev mode when Firebase credentials are absent)
.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000

# terminal 2 — the app
cd apps/arkadia-one
VITE_ARKADIA_TEST_IDENTITY=1 corepack pnpm exec vite --port 12000 --host 0.0.0.0
```

The Vite dev server proxies `/api` and `/solspire` to `http://localhost:8000`.
