# Arkana conversation acceptance — pulse 03 evidence

Programme: Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
Deliverable: Arkadia One
Repository: `Arkadia-Oversoul-Prism/Arkadia`
Branch: `fix/arkana-conversation-acceptance-01`
Base SHA: `89ee2c7c` (`main`, "perf(transmissions): hydrate only the requested page… (#847)")
Date: 2026-12-29

This file records what was **measured**, not what was intended. Every claim below names
the command or the surface that produced it. Where a gate could not be closed in this
sandbox, it is listed as open with the reason.

## 1. The surface is reconciled, not redesigned

The conversation experience already existed in more than one place. This pulse did not add
a new one; it established which is canonical and completed the missing lifecycle on it.

| Surface | Path | Role |
| --- | --- | --- |
| `apps/arkadia-one` | `src/components/conversation/ConversationCanvas.tsx` | **canonical** conversation surface (Vite/React, deployed from `apps/arkadia-one/vercel.json`) |
| `web/arkadia_console` | `src/pages/ArkanaPage.tsx` | the console that owns identity, project context, the API client and the session store; Arkadia One imports it through `src/canonical.ts` and does not copy it |
| `web/console` | legacy shell | not part of the Arkana path |

One conversation model, two transports, both pre-existing:

- general conversation → Knowledge OS thread (`GET /api/commune/threads/{uuid}/messages`)
- project conversation → canonical SolSpire project conversation record

## 2. What was broken on `main`, and what was fixed

Measured on `89ee2c7c` before any edit.

| Defect | Measured symptom | Fix |
| --- | --- | --- |
| Deleting a general conversation could not reach the server | no `DELETE` route existed on the thread router; `deleteConversation` only forgot the local identity | `delete_thread` in `knowledge/vault.py`, `DELETE /api/commune/threads/{uuid}` in `api/commune_threads.py`, `deleteConversation` wired to it, `deleteCurrent` in the workspace hook, a confirmed “Delete conversation” action in the canvas |
| Sharing a transcript produced one long line | the share text interpolated a literal `\n` instead of a line break | `${…}:\n${turn.content}` joined with `\n\n` |
| The latest answer could not be re-run | no regenerate path existed | `regenerate` in the workspace hook (drops the last answer, replays the last user turn), a “Regenerate” control on the last answer only |

Two things I expected to fix were **already fixed on `main`** and are *not* claimed here:
the conversation header already carried `data-testid="conversation-head"`, `tabIndex={0}`
and an accessible name, and the activity pill already carried `role="status"` with an
accessible name. Earlier notes listed header a11y failures; those were measured on a
different base (`6bfaa083`) and are stale. Verified at `89ee2c7c`:
`ConversationHeader.a11y.test.tsx` passes 5/5.

## 3. Deletion is governed, not blind

Deleting a chat must never delete a knowledge object. The vault refuses rather than
cascades:

- a thread is deletable only when **every** note in it is `note_type = 'conversation'` and
  owned by the caller;
- otherwise the route answers `409` with a human sentence and **nothing** is deleted,
  including the conversation turns beside the knowledge;
- a foreign thread and an unknown thread both answer `404` with the **same** body, so
  ownership cannot be probed;
- the server is not idempotent; the client treats `404` as already deleted, and every other
  refusal is surfaced to the operator instead of being swallowed.

## 4. Tests

### Backend (real router, isolated Knowledge OS database, real identity seam)

```
PYTHONPATH=$PWD /workspace/venv/bin/python -m pytest \
  tests/test_arkana_thread_delete_contract.py \
  tests/test_arkana_thread_history_contract.py \
  tests/test_openapi_boundary_determinism.py \
  tests/test_openapi_security_production_contract.py \
  tests/test_openapi_security_metadata.py -q
```

Result: **36 passed** (6 new deletion nodes, 18 existing thread nodes, 12 OpenAPI pin nodes).

New nodes in `tests/test_arkana_thread_delete_contract.py`:

- `test_deletion_requires_an_identity` — anonymous → `401`
- `test_owner_deletes_a_conversation_and_its_turns` — `200`, notes removed, gone from list/read/messages
- `test_a_foreign_thread_is_indistinguishable_from_an_unknown_one` — equal status **and** equal body; the owner's turn survives
- `test_a_thread_holding_knowledge_is_refused_rather_than_deleted` — `409`, nothing removed
- `test_deleting_twice_reports_not_found_the_second_time` — documents the non-idempotent contract
- `test_an_empty_conversation_deletes_without_touching_other_threads`

### Frontend (`apps/arkadia-one`)

```
npx vitest run
```

Result at the submitted tree: **217 passed, 5 failed** across 24 files. The five failures are
`src/components/project/ProjectWorkspace.test.tsx` (needs a `ProjectProvider` wrapper;
identical on the base SHA) and are **not** touched by this change.

New frontend nodes:

- `src/lib/conversation.test.ts` → `describe("conversation deletion")`: 5 nodes (server call
  plus local forget; `404` treated as deleted; `409` surfaced; project record never deleted;
  unsaved conversation never calls the server)
- `src/components/conversation/ConversationCanvas.test.tsx` → `describe("conversation
  lifecycle controls")`: 5 nodes (regenerate only on the last answer; hidden while streaming;
  delete needs confirmation; no delete for a project conversation; share transcript has real
  line breaks)

Negative control for the share defect: reintroducing the literal `\n` reddens
`shares a transcript with real line breaks…`; restoring the fix passes it.

### Whole-suite attribution (Python)

Full suite on the branch and on a pristine `origin/main` worktree, same command:

```
PYTHONPATH=$PWD:archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors
```

| Tree | Result | Failing/error node set |
| --- | --- | --- |
| branch | 14 failed, 6311 passed, 34 skipped, 1 error | 15 nodes |
| `origin/main` worktree | 13 failed, 6305 passed, 35 skipped, 1 error | 14 nodes |

Diff: the only node present on the branch and absent on `main` was
`tests/test_openapi_security_metadata.py::test_commune_thread_routes_declare_the_identity_they_enforce`
— the pin that enumerates the thread surface. It was updated for the new `DELETE` and
re-run alone: **7 passed**. After that fix the branch node set equals `main`'s, with
**zero** nodes only-on-branch. The `+6` passed delta is exactly the six new back-end nodes.

The 14 nodes red on both trees are pre-existing and unrelated: nine
`test_mission_lifecycle_adapter_contract.py` nodes (needs
`web/arkadia_console/node_modules/typescript`), `test_autonomy.py` (collection error), two
`test_gate_filter_selection.py` nodes, and one `test_ais_w2_living_gate_grove_handoff.py`
node.

### OpenAPI inventory

Adding one operation moved the pinned inventory `389 → 390`. The fixture
`tests/fixtures/openapi_auth_boundaries.json` was regenerated from the live schema; the
diff is **additions only** (`DELETE /api/commune/threads/{thread_uuid}`, `firebase_bearer`,
`FirebaseBearer` scheme), with no existing boundary reclassified.

## 5. Live surface evidence (dev-mode, not production)

The repository's own verification harness (`apps/arkadia-one/harness.html`) mounts the real
`ArkadiaOneApp`. It was started with the repository's triple-locked disposable test identity
(`VITE_ARKADIA_TEST_IDENTITY=1`, `import.meta.env.DEV`, back-end in dev-mode with no Firebase
service account) against a locally running `uvicorn api.main:app`.

Measured in a real browser at 1440×900:

- the conversation surface renders under the protected route (not a sign-in threshold):
  sidebar, empty state with the three starters, header, activity pill `READY`, composer with
  “Arkana cannot execute writes, commits or deployments.”;
- the `⋯` actions menu contains **Rename** and **Delete conversation** for a general
  conversation;
- a real turn was sent: the user turn rendered, the back-end answered with a **failure
  event**, and the surface showed `Failed` + “The backend reported a failure: Empty stream
  response” + `Retry`, with `Regenerate` on that answer and the error mirrored in the
  inspector. **No answer was fabricated.**

The model back-end is not provisioned in this sandbox, so a **successful** answer is not
evidenced here. That is an environment boundary, not a code result.

## 6. Live HTTP proof of deletion (dev-mode back-end)

`/tmp/live_delete_probe.py` (reproducible from this document) mints the same disposable
identity and drives the real server:

```
POST   /api/commune/threads                 200 c31b2383-…
GET    /api/commune/threads                 200 1 thread
DELETE /api/commune/threads/{uuid}          404 {"detail": "Thread not found"}   (foreign identity)
DELETE /api/commune/threads/{uuid}          200 {"deleted": true, "deleted_notes": 0}
GET    /api/commune/threads/{uuid}          404
DELETE /api/commune/threads/{uuid}          404                                  (repeat)
DELETE /api/commune/threads/does-not-exist  404 {"detail": "Thread not found"}   (unknown)
```

## 7. Gates

| Gate | State | Evidence |
| --- | --- | --- |
| G1 architecture | **closed** | one canonical surface; deletion governed in the vault, not in the UI; no new provider or store |
| G2 implementation | **closed** | delete, regenerate and the share fix exist in the shipped component and the served route |
| G3 security | **closed** for deletion | owner-scoped, foreign/unknown indistinguishable, knowledge preserved, `409` instead of cascade; boundary pinned `firebase_bearer` |
| G4 testing | **closed** | 36 back-end nodes; 217 front-end passed; failing node-set parity with `main` |
| G5 CI | **open** | check runs on the submitted commit are pending; see the PR |
| G6 integration | **partial** | real browser → real dev back-end → real stream, failure surfaced honestly; a successful model answer is unproven (no model back-end) |
| G7 operational acceptance | **open** | needs a provisioned model back-end and a real Firebase identity |
| G8 documentation | **partial** | this file; no operator runbook for conversation deletion yet |
| G9 human acceptance | **open** | owner review required |
| G10 commissioning | **not started** | production is protected; no deployment authority requested or used |

## 8. Blockers (exact)

1. **Model back-end unavailable in this sandbox** — `Empty stream response` on
   `/api/commune/resonance/stream`. Blocks a successful-turn acceptance and every
   downstream evidence item that needs a real answer.
2. **No Firebase identity** — the production sign-in path cannot be exercised here; the dev
   seam is the only identity available, and it is explicitly labelled as such.
3. **`ProjectWorkspace.test.tsx` (5 nodes)** needs a `ProjectProvider` wrapper; pre-existing
   on `main`, untouched here.
4. **`web/arkadia_console/src/pages/ArkanaPage.tsx`** still carries the older conversation
   UI. It was not changed in this pulse (scope: one bounded move). Whether it is retired or
   kept as a secondary surface is an architectural decision for the owner, not a silent edit.

## 9. Next bounded move

Provision a model back-end for the dev stack and record a **successful** turn end-to-end
(user turn → stream → answer → Knowledge OS ingestion → thread reload), then run the
responsive sweep (360/390/430/768/1024/1280/1440) on the same build and record the overflow
measurements.
