# Arkadia One MVP refinement — verification evidence

Baseline production commit: `1a5304f`.
Branch base: `c0b0fc9` (`feat(arkadia-one): refine MVP project-to-evidence experience`, #772).
Branch: `feat/arkadia-one-mvp-01-evidence-workflow`.

All screenshots were produced against a local, disposable test identity and the
local FastAPI backend. No production project, mission, authorization or
execution record was created.

Canonical project creation evidence is in
[`project-creation/README.md`](project-creation/README.md).

## Screenshots

| File | What it shows |
| --- | --- |
| `before-390.jpg` | Baseline workflow at 390px: full UUID project cards, expanded diagnostics, "Deploy agent" and "Attempt before authorization" in the ordinary path. |
| `before-1440.jpg` | Same baseline state at 1440px. |
| `after-390-initial.jpg` | Earlier refinement at 390px: readable project cards, duplicate short ids, selected state, collapsed technical details. |
| `after-390-awaiting-authorization.jpg` | Mission created, execution blocked, results phase `AWAITING_AUTHORIZATION`. |
| `after-390-results.jpg` | Recorded run at 390px: awaiting human review, operations, targets, git status, evidence, artifacts, collapsed diagnostics. |
| `after-768-results.jpg` | Same recorded result at 768px. |
| `after-1440-results.jpg` | Same recorded result at 1440px. |
| `mvp01-390-initial.png` | Current branch first view at 390px: unnamed-project fallback, duplicate-name disambiguation, selected binding, readable operation availability. |
| `mvp01-390-results.png` | Current branch GIT_STATUS mission at 390px: `AWAITING HUMAN REVIEW`, persisted operation summary, changed paths, repository status, evidence. |
| `mvp01-768-results.png` | Same recorded GIT_STATUS mission at 768px. |
| `mvp01-1440-results.png` | Same recorded GIT_STATUS mission at 1440px with a two-column results layout. |

The `mvp01-*` screenshots resume a mission created in the local disposable
environment. The mission was created, authorized and executed through the
ordinary UI; the resumed view reads the session, run and evidence back from the
backend. No result is pre-populated by the frontend.

## Responsive and console checks

| Width | Document scroll width | Viewport width | Horizontal overflow | Console errors |
| --- | --- | --- | --- | --- |
| 390 | 390 | 390 | None | None |
| 768 | 768 | 768 | None | None |
| 1440 | 1440 | 1440 | None | None |

## Automated checks

```text
apps/arkadia-one: tsc --noEmit
  passed

apps/arkadia-one: vitest run
  4 files passed, 94 tests passed

repository root: pytest
  tests/test_arkadia_one_vertical_slice.py
  tests/test_cors_preflight_arkadia_one.py
  tests/test_engineering_lab_agent_loop.py
  tests/test_engineering_lab_dispatch_truth.py
  tests/test_runtime_worker_api_integration.py
  93 passed, 1 skipped
```

The backend tests pin the server-side facts this surface depends on:

- a project-bound session cannot execute before a human authorization;
- GIT_STATUS is a bounded read-only operation that runs on the canonical host
  git boundary without the isolated worker;
- execution requires a session-scoped grant that names `git_status`;
- a GIT_STATUS run persists one run and one evidence record, including the
  project reference;
- the repository observation route also requires a session-scoped `git_status`
  grant;
- the recorded authorization is human-originated with merge and deploy
  prohibited.

## Scope notes

- The application reuses the canonical console contracts for identity,
  projects, workspace, sessions, authorization, runs and evidence.
- Agent registration remains an internal prerequisite of mission creation.
- The ordinary workflow has no pre-authorization execution attempt, no deploy
  control, and no merge, push, commit or deployment authority.
- READ, LIST and GIT_STATUS are the only permitted operations.
- A finished run is rendered as `AWAITING HUMAN REVIEW`; only a server-recorded
  `COMPLETED` state is presented as human acceptance.

---

# Unified workspace verification (ARKADIA-ONE-FRONTEND-002)

Branch: `feat/arkadia-one-unified-workspace`.
Starting `main`: `11918be7f127a7fc17ef325a6228106b922b69bf`.

Environment: a local FastAPI process in the canonical dev mode (no Firebase
credentials) and the repository's disposable test identity
(`VITE_ARKADIA_TEST_IDENTITY=1`). A local project
(`4e387712-3a61-47d1-87ba-b8043c498f4c`) was created through the canonical
`POST /solspire/projects` route. No production project, conversation, mission,
authorization, run or evidence record was created. Every screenshot is labelled
with the disposable identity; none is a production session.

## Screenshots

| File | Shows |
| --- | --- |
| `uw-1440-landing.png` | Three-column workspace: rail, conversation-first canvas, inspector |
| `uw-1440-artifacts-top.png` | Project-scoped turn, Markdown table, bar chart, provenance |
| `uw-1440-artifacts-chart.png` | Chart artifact |
| `uw-1440-artifacts-diagram.png` | Inert SVG architecture diagram with labelled edges |
| `uw-1440-artifacts-decision.png` | Timeline, decision record, brief, code, diff |
| `uw-1440-knowledge.png` | Knowledge status, 12 semantic results, id/mode provenance |
| `uw-1440-engineering.png` | Repository, branch and session/evidence state |
| `uw-1440-weaver.png` | Governed workflow counts, poll-only state |
| `uw-1440-solspire.png` | Project coordination and the bounded 15s timeout state |
| `uw-1440-mission.png` | The unchanged MVP mission workflow inside the shell |
| `uw-1440-provider-blocked.png` | Truthful 503 provider error; assistant turn `Failed` |
| `uw-1440-reload-restored.png` | Project, conversation and artifact turn restored after reload |
| `uw-1024-landing.png` | Tablet: persistent rail, 752px canvas, inspector sheet |
| `uw-1024-inspector-sheet.png` | Tablet inspector sheet |
| `uw-768-landing.png` | Mobile/tablet: off-canvas rail, full-width canvas |
| `uw-768-nav-sheet.png` | Navigation sheet |
| `uw-768-inspector-sheet.png` | Context sheet |
| `uw-390-landing.png` | Phone: conversation-first, composer at the bottom |
| `uw-390-nav-sheet.png` | Phone navigation sheet with identity, conversations, projects |
| `uw-390-inspector-sheet.png` | Phone context sheet with project, repository, authority |

## Browser measurements

| Width | Horizontal overflow | Canvas width | Rail initial | Unnamed buttons |
| --- | --- | --- | --- | --- |
| 1440 | 0 | 818 | persistent | 0 |
| 1024 | 0 | 752 | persistent | 0 |
| 768 | 0 | 768 | sheet, `-320` → `0` | 0 |
| 390 | 0 | 390 | sheet, `-320` → `0` | 0 |

Escape closed the nav and inspector sheets at 768 and 390. The desktop pass
produced no page errors, no console errors and no HTTP 4xx/5xx other than the
intentional 503 provider probe. No horizontal overflow was measured at any
width.

## Journey results

| Journey | Result |
| --- | --- |
| 1. Conversation | **Blocked at the provider.** The composer reaches `POST /api/commune/resonance/stream`; the backend returns 503 `No Gemini API key configured.` The UI shows the failure verbatim and marks the assistant turn `Failed`. No reply is fabricated. |
| 2. Create an artifact | **Rendering verified; generation blocked.** A clearly labelled verification turn was written through the canonical project-conversation bridge. Table, chart, diagram, timeline, decision, brief, code and diff all rendered. Zero `<script>` tags and zero `onload` attributes were found in the conversation. The bridge returned `knowledge.status = ingested`. Model generation is blocked by the missing provider key. |
| 3. Investigate a project | **Verified.** Selecting the project bound the canonical SolSpire project and workspace and loaded its project-scoped conversation. The inspector showed the repository branch `feat/arkadia-one-unified-workspace`. |
| 4. Engineering execution | **Blocked by the external runtime.** `GET /solspire/projects/{id}/integration-health` did not answer within 15s. The Mission view stayed at `Runtime availability: CHECKING`; no session, run or evidence was created. The existing MVP tests still pass. |
| 5. Knowledge retrieval | **Verified.** Status read 42 notes and 276 timeline events. Search “Arkadia” returned 12 semantic results, each with its record id and mode. The graph reports 0 edges; the UI states that rather than inventing relationships. |
| 6. Resume work | **Verified.** Reload restored the project, the same conversation id, the project-scoped composer and the artifact turn. Project count stayed 1; the active project conversation id was unchanged; no mission was created. |

## Defects found by browser verification

These were not visible to the unit suite and are now covered:

1. A new general conversation requested messages for a thread that did not exist
   yet and displayed “Thread not found”. New conversations skip the read; a 404
   on a not-yet-created thread is empty history, other errors still surface.
2. A project conversation's Knowledge OS thread appeared in general history. The
   reader now accepts canonical `sess_*` general threads plus locally known
   general ids and excludes project conversation ids.
3. Project epoch-second timestamps rendered as “20783d ago”. Values below `1e12`
   are normalised from seconds to milliseconds.
4. The workspace stylesheet was missing, so mobile stacked the rail above the
   canvas. `src/workspace.css` now provides the three-column desktop grid, the
   tablet rail + inspector sheet, and the mobile rail/inspector sheets.
5. The capability drawer's inner panel covered its own Close button. The drawer
   is now a flex overlay with a fixed header and a scrolling body.
6. A hung capability probe spun forever. Every contextual read is bounded at 15s
   and becomes a visible unavailable state.
