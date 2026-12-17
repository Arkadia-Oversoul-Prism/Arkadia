# Arkadia One — flagship workspace (ARKADIA-ONE-FLAGSHIP-001)

This document is the authoritative description of the workspace shell after the
flagship pass. Where an earlier document (including
[`unified-workspace.md`](unified-workspace.md) §1, §6 and §10) describes the
rail as carrying capability lenses, this document supersedes it.

## 1. One environment, two destinations

Arkadia One is a single operating environment with two destinations and a
persistent context column:

| Region | Contents |
| --- | --- |
| **Left rail** | Arkadia identity · New conversation · conversation search · conversation history · projects (select / switch / create) · account and settings |
| **Centre canvas** | Arkana conversation **or** the selected project's console |
| **Right inspector** | Project identity · current conversation · current work · workspace activity · engineering · knowledge · authority · evidence |

The rail is conversation-first. It carries **no** project tools: Files,
Knowledge, Engineering Lab, Missions, Artifacts and Activity are tabs inside the
project console, shown only once a project is selected.

### Why the rail was reordered

The previous rail exposed `Knowledge / Build / Run / Project` as global
capability buttons and a second `Arkana / SolSpire` tab strip. Both duplicated
navigation that only makes sense in a project scope, and neither could say which
project it acted on. The rail now answers three questions in order: *what am I
talking about*, *what have I talked about*, *which project am I in*.

## 2. Project console

Selecting a project exposes its own navigation:

| Tab | Read | Notes |
| --- | --- | --- |
| Overview | project identity, canonical workspace binding, coordination state (`GET /solspire/projects/{id}/runtime-context`) | entry point for every other tab |
| Files | `GET/POST /solspire/projects/{id}/files`, `GET/DELETE …/files/{id}` | upload, search, Markdown/TXT/PDF rendering, deletion with confirmation, Knowledge OS ingestion status |
| Knowledge | `GET /api/knowledge/status`, `/graph`, `/search` | real corpus search with record identity and mode |
| Engineering Lab | `GET /api/lab/engineering/repository`, `GET /api/canvas`, `GET /api/lab/engineering/gateway` | repository observation, recorded sessions, governed integrations registry |
| Missions | the existing `MissionPanel` (mission lifecycle, explicit authorization, bounded execution, evidence) | unchanged authority semantics |
| Artifacts | the active conversation's typed artifacts | Solariun canvas with provenance; no artifact store is created |
| Activity & Evidence | `GET /solspire/projects/{id}/events`, Lab session read model | recorded events and the evidence trail |

Tabs mount on first visit and stay mounted, so switching between a mission, its
files and its artifacts does not discard in-progress state. Missions is mounted
once at all times because it is the governed execution surface.

## 3. Mobile

Mobile is a distinct composition, not a compressed desktop:

- compact top bar (workspace title, identity);
- bottom navigation — **Arkana · Project · Context · Menu** — 48px targets,
  `env(safe-area-inset-bottom)` padding;
- the rail and the inspector are independent full-height sheets with a scrim;
  opening one closes the other; Escape closes; focus moves in and is trapped;
- files and artifacts open as a dedicated full-height surface with an obvious
  back action, replacing the list rather than squeezing it;
- the composer stays reachable and keyboard-aware; the page never scrolls
  horizontally.

The canvas bar (`Menu` / `Context` triggers) is hidden below 1024px because the
bottom bar owns those actions.

## 4. Design system

One token layer (`src/index.css`) and one workspace stylesheet
(`src/workspace.css`). No component defines its own palette.

- **Surfaces**: obsidian `#07080b` → graphite ladder (`--surface-0…3`).
- **Accents**: champagne gold (`--gold`) primary, restrained teal (`--teal`)
  secondary, warm white text (`--text`), muted silver (`--muted`).
- **Typography scale**: identity, title, section, body, meta, label, code.
- **Spacing / radii / elevation / motion**: `--space-*`, `--radius-*`,
  `--shadow-*`, `--dur-*`, `--ease`.
- **Focus**: `:focus-visible` gold outline on every interactive surface;
  `prefers-reduced-motion` honoured.

### Status vocabulary

One vocabulary for every surface: `Ready`, `Running`, `Awaiting approval`,
`Blocked`, `Failed`, `Verified`, `Unavailable` (`src/lib/status.ts`), each with
a tone used by pills and section dots. Every value is derived from a canonical
record:

| Canonical state | Workspace status |
| --- | --- |
| `PROPOSED`, `VERIFYING`, `READY_FOR_REVIEW`, `REVISION_REQUIRED` | Awaiting approval |
| `AUTHORIZED` | Ready |
| `QUEUED`, `RUNNING` | Running |
| `BLOCKED` | Blocked |
| `FAILED`, `ERROR` | Failed |
| `COMPLETED` | Verified (a human accepted the run; merge and deployment remain separate decisions) |
| unknown / missing | Unavailable |

A read that has not settled, was refused, or is unreachable renders as
`Unavailable` — never as an empty success.

## 5. Capability inventory

| Capability | State | Evidence |
| --- | --- | --- |
| Arkana conversation, history, search, project binding | implemented | rail search + `useWorkspace` |
| Streaming, stop, retry, sources | implemented (existing) | `ConversationCanvas` |
| Solariun artifacts (code, diff, table, chart, diagram, timeline, decision, brief, document) | implemented | `ArtifactsWorkspace` + `ArtifactRenderer` |
| Project files (upload / list / search / preview / delete / ingestion status) | implemented | `FilesWorkspace` |
| Knowledge OS status, search, graph | implemented | `KnowledgeLens` |
| Engineering Lab repository + sessions | implemented | `EngineeringLens` |
| Governed integrations registry | implemented | `EngineeringLens` → `IntegrationsRegistry` |
| Missions: create, authorize, execute (READ/LIST/GIT_STATUS), evidence, human review | implemented (existing MVP panel) | `MissionPanel` |
| Activity and evidence | implemented | `ActivityEvidence` |
| Context inspector (8 sections) | implemented | `Inspector` |
| Conversation attachments | **not implemented** | no canonical attachment contract on the Arkana stream |
| Voice / read-aloud | **not implemented in Arkadia One** | the canonical console owns the TTS surface; see limitations |
| Artifact version history | **not implemented** | the conversation record is the only stored copy |
| Message edit / delete / regenerate | **not implemented** | no canonical contract; retry-after-failure exists |

## 6. Architectural boundaries preserved

- Firebase authentication and the verified backend identity (`AuthContext`).
- Canonical project ids and the canonical workspace binding (`projectContext`).
- Conversation persistence: general threads in Knowledge OS, project turns in
  the SolSpire project conversation record — one durable copy per turn.
- File storage, Knowledge OS, mission lifecycle, server-side evidence and human
  approval/rejection are unchanged.
- Execution remains bounded to `READ`, `LIST`, `GIT_STATUS`. No write, commit,
  push, merge or deployment authority exists on this surface.
- No second database, identity system, project model, conversation store, file
  store, artifact store, knowledge graph or mission runtime was introduced.

## 7. Known limitations

1. **Voice** — Arkadia One does not mount the canonical TTS surface. The
   capability exists in `web/arkadia_console`; wiring it here would add an audio
   runtime to this app and was out of this pass's bounded scope. It is not
   faked: no voice control is shown.
2. **Attachments** — the Arkana stream has no attachment contract, so the
   composer has no attachment control. Project files are the supported way to
   attach material to a project.
3. **Artifact versioning** — artifacts are parsed from conversation turns;
   there is no version chain to display.
4. **Message actions** — only retry-after-failure and source inspection are
   supported, because those are the only canonical behaviours.
5. **Integrations** — the registry reports what the Lab gateway reports. A
   provider with no bound adapter is shown as `Blocked`, never as active.
6. **Browser evidence** — captured through `harness.html`, which mounts the real
   components against deterministic fixtures. It is harness evidence, not an
   authenticated production acceptance run.
