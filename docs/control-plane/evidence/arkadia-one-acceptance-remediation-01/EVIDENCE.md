# Arkadia One — production acceptance and bounded remediation

Workstream: `arkadia-one-acceptance-remediation-01`
Branch: `fix/arkadia-one-acceptance-remediation-01`
Subject of the pass: the deployed Arkadia One frontend `https://arkadia-one.vercel.app`
against the canonical API origin `https://arkadia-qzu4.onrender.com`.

Evidence labels follow the repository contract: **PASS**, **FAIL**, **BLOCKED**,
**UNKNOWN**, **NOT CLAIMED**. A merged source fix is never reported as a
production result.

---

## 1. Baseline (measured, not inherited)

| Item | Evidence | Result |
| --- | --- | --- |
| GitHub `main` | `git ls-remote origin refs/heads/main` | `0ef4c4ef6679580e884e169e4f68ed7b8e43aead` |
| Deployed API revision | `GET /api/version` → `source_revision`, `revision_source=RENDER_GIT_COMMIT`, `revision_conflict=false` | `0ef4c4ef…` — the running backend **is** current main |
| Pass baseline claim | order stated `a495f2ae` | `a495f2ae` is an **ancestor** of main; main is one commit ahead (`0ef4c4ef`, PR #807 "repair Android CI workflow") |
| PR #799 | `GET /pulls/799` → `merged=true`, `merge_commit_sha=4dce5245…`; `git merge-base --is-ancestor 4dce5245… main` | **present** in the deployed commit |
| Frontend | `GET https://arkadia-one.vercel.app/` → 200 `text/html`, bundle `assets/index-CZzf-kp3.js` | served; Vercel deployment **id/status** for that bundle is `UNKNOWN` (no Vercel credential in this sandbox) |
| Local tree | `git status --porcelain` before editing | clean |
| CI coverage of `apps/arkadia-one` | `grep -rln "apps/arkadia-one" .github/workflows/` | **zero matches** — the production frontend has no CI at all (see D-6) |

API liveness probes (`curl`, `Origin: https://arkadia-one.vercel.app`):

| Route | Status | `access-control-allow-origin` |
| --- | --- | --- |
| `/health` | 200 `{"status":"radiant"}` | n/a |
| `/api/keys` | 200 | present |
| `/api/commune/threads` | 401 `Authentication required` | present |
| `/api/knowledge/graph` | **500** `text/plain` `Internal Server Error` | **absent** |

The absence of the CORS header on the 500 is what a browser reports as
`blocked by CORS policy`. That is the next section.

---

## 2. Defects

### D-1 — PostgreSQL: the Knowledge OS cannot bootstrap in the shared database (P0, backend)

**Reproduced** against a real PostgreSQL 17 with the production schema order
(SolSpire first, Knowledge second):

```
psycopg.errors.DatatypeMismatch: foreign key constraint "threads_project_id_fkey"
cannot be implemented
DETAIL:  Key columns "project_id" and "id" are of incompatible types: integer and text.
```

**Root cause.** `knowledge/db.py::_postgres_connection()` materialised
`knowledge/schema.sql` into the connection's default (`public`) namespace. But the
shared database already carries `solspire/project_db.py`'s `projects` table whose
`id` is `TEXT`, while `schema.sql` declares
`threads.project_id INTEGER REFERENCES projects(id)`. PostgreSQL rejects the
`CREATE TABLE threads` statement, the exception aborted the bootstrap loop, and
**no** Knowledge table was created — so every Knowledge-backed read
(`/api/knowledge/*`, and the thread lists that `/api/commune/threads` and
`/api/canvas` resolve through) failed at connection time. The `500` in §1 is that
failure.

A second, latent defect surfaced once the namespace was isolated: `schema.sql`
annotates its seeds with `--` banner comments, and `to_postgres_ddl` preserves
leading comments while classifying by the first *token* — so the `INSERT OR IGNORE`
seed was emitted untranslated and PostgreSQL rejected it.

**Fix** (`knowledge/db.py`, 2 hunks):
1. `KNOWLEDGE_SCHEMA = "knowledge_os"`; the bootstrap issues
   `CREATE SCHEMA IF NOT EXISTS "knowledge_os"` and
   `SET search_path TO "knowledge_os"` before any DDL, and every later query on
   that connection inherits the path.
2. `_strip_leading_comments()` before translation, plus `rewrite_upsert()` on the
   bootstrap path (which previously executed through psycopg directly and so
   never received the store-level rewrite).

**Verified** on `postgresql://…/arkadia_repro` after SolSpire materialised
`public.projects`:

```
public.projects.id: text
knowledge bootstrap: OK
knowledge_os.projects.id: bigint
knowledge_os tables: 15 ['attachments','capture_records','capture_sources','chunks','embeddings','graph_edges'] ...
providers seeded: 6
threads fk target: [('knowledge_os.projects',)]
```

Functional write path on the same database: `create_thread` → `id=1`,
`list_threads` returns it, `create_project` → `id=1`, a project-scoped thread
carries `project_id=1`, and `list_threads("other-uid")` returns `[]`
(cross-user isolation intact).

**Negative control (live).** Removing the two namespace statements restores the
exact production error and reddens 2 nodes; restoring gives 7 passed:

```
FAILED test_bootstrap_creates_and_enters_its_own_schema_before_any_ddl
FAILED test_knowledge_bootstrap_owns_its_schema_alongside_the_solspire_projects_table
E   psycopg.errors.DatatypeMismatch: foreign key constraint "threads_project_id_fkey"
```

**Guard:** `tests/test_knowledge_postgres_namespace.py` (7 nodes with
`ARKADIA_TEST_POSTGRES_URL`, 5 passed + 2 skipped without a database).

### D-2 — Arkadia One: the desktop shell was removed at every width (P0, frontend)

**Reproduced** in the deployed app at 1440×900 and in the repository harness.
Geometry probe (`shell-geometry-before.json`):

| Region | 1440×900 (shipped) |
| --- | --- |
| `.workspace-icon-rail` | `display:none`, 0×0 |
| `.workspace-rail` (navigation panel) | `display:none`, 0×0 |
| `.workspace-inspector` (context column) | `display:none`, 0×0 |
| `.workspace-nav-trigger` ("Menu") | **visible**, 76 px — a drawer button with no rail to replace |
| `.workspace-canvas-bar` | visible at 1424 px, `position:absolute` — floating over content |
| `.workspace-canvas-column` | 764 px of a 1440 px viewport (676 px of dead space) |

**Root cause.** PR #798 (`b3d558e2`, "production mobile UX refinement") appended a
block to the **end** of `apps/arkadia-one/src/workspace.css` headed
*"Conversation-first recovery: navigation is an on-demand drawer, not permanent
chrome"*. It set `.workspace { grid-template-columns: 0 minmax(0,1fr) 0 }`,
`.workspace-icon-rail { display:none !important }`, `.workspace-rail`/`.workspace-inspector`
`display:none`, made the canvas bar absolute, and hid the inspector toggle — with
**no media query**. Last in the cascade (and `!important` on the icon rail) it
overrode the entire desktop grid from `workspace.css`/`flagship.css` at every
width. The intent was the ≤1023 px layout; the scope was missing.

A secondary cascade defect compounded it: `polish.css`'s `.workspace-canvas-bar
.ghost { display:inline-flex }` outranked the base `.workspace-nav-trigger
{ display:none }`, so the drawer trigger still appeared beside a `display:none`
rail.

**Fix** (`apps/arkadia-one/src/workspace.css`, 3 hunks):
1. the recovery block, including its previously nested `@media (max-width:1023px)`,
   is merged into **one** `@media (max-width: 1023px)` scope;
2. `.workspace-canvas-bar .workspace-nav-trigger.ghost { display:none }` inside
   `@media (min-width: 1024px)` (higher specificity, narrow scope preserved);
3. `.composer textarea::placeholder` is single-line with an ellipsis — the long
   fence-syntax placeholder was being half-clipped in the one-row field at every
   width.

**Verified** (`shell-geometry-after.json`):

| Region | 1440×900 (repaired) | 390×844 (repaired) |
| --- | --- | --- |
| icon rail | **visible 56 px** | hidden (intended) |
| navigation panel | **visible 280 px** | hidden until the drawer opens |
| context column | **visible 340 px** | hidden until the drawer opens |
| drawer trigger | hidden | present |
| canvas bar | in flow, 764 px = canvas width | hidden (mobile tab bar takes over) |
| horizontal overflow | none | none |

**Guard:** `tests/test_arkadia_one_shell_css_scoping.py` (9 nodes). It parses
`workspace.css` into declaration blocks with their enclosing at-rules and fails
when a desktop region is hidden — or the canvas bar floats — outside a ≤1023 px
scope. State-gated hides (`.workspace.inspector-collapsed .workspace-inspector`)
are excluded, otherwise the product's own collapse control would be reported.
**Live negative control:** run against `git show main:apps/arkadia-one/src/workspace.css`
the guard reddens 2 nodes with

```
desktop shell regions hidden at every width: .workspace-icon-rail (enclosing: none);
.workspace-rail (enclosing: none); .workspace-inspector (enclosing: none);
.workspace-inspector-trigger (enclosing: none)
canvas bar absolutely positioned at desktop width: .workspace-canvas-bar (enclosing: none)
```

and passes on the repaired file. Its own negative controls also caught a real
detector defect during development: treating "no enclosing at-rule" as a narrow
scope made the detector vacuous (0 offenders on the block that shipped), and
ignoring state-qualified selectors produced a false positive on the collapse
control.

### D-3 — the responsive harness could not see the shell at all (P1, guard gap)

`apps/arkadia-one/verification/capture.py` asserted overflow, console errors,
bottom-navigation visibility and inspector *sections* — never whether the desktop
regions were **on screen**. A fully green 7-viewport run coexisted with a desktop
shell that had no navigation and no context panel. On the shipped stylesheet the
harness now aborts before it can even click a project row, because that row lives
in a `display:none` rail.

**Fix:** `railVisible`, `inspectorVisible`, `navTriggerVisible` (getBoundingClientRect
+ computed display) are measured in the landing metrics, and at `width >= 1024`
the run fails if the rail or context column is off screen or if a drawer trigger
is shown beside the permanent rail. Re-run after the repair: **7 viewports,
0 failures, 0 console errors, 0 overflow**.

### D-4 — a new visitor cannot create an account (P1, product gap)

The production sign-in threshold (`ArkadiaOneApp.tsx::SignIn`) offered e-mail +
password only, with no registration affordance and no link to the console's
`SignUpPage`. A first-time visitor's journey stops at step one.

**Fix:** a mode toggle on the same threshold that calls the **canonical**
`useAuth().signUp` (the same `createUserWithEmailAndPassword` the console uses),
with `signup-error` / `signin-error` test ids kept separate. No second account
system, no new provider, no development bypass — the submit stays disabled when
`firebaseConfigured` is false.

**Guard:** a new case in `src/ArkadiaOneApp.test.tsx` asserting the toggle, the
registration copy, and that the submit is still disabled in an unconfigured build
(208 → 209 tests; the new node passes).

### D-5 — a 500 presents to the browser as an unreachable backend (P1, classification)

`api/main.py` mounts `CORSMiddleware`; an unhandled exception is rendered by
Starlette's outermost `ServerErrorMiddleware`, which is **outside** that
middleware, so 500 responses carry no `Access-Control-Allow-Origin`. The browser
therefore reports `blocked by CORS policy`, and the UI's own error copy says the
backend is unreachable. During this pass that mis-diagnosis sent the first
investigation to CORS configuration rather than to the failing store.

**Status: recorded, not repaired.** The class is real (`/api/knowledge/graph`
returned a headerless `500 Internal Server Error` while `/api/keys` returned 200
with the header), but the repair is a boot-code change to `api/main.py` with a
global effect, so it is proposed as its own bounded workstream. D-1 removes the
present trigger; the classification hazard remains.

### D-6 — the production frontend has no CI, and the harness has no runner (P1, gate gap)

`grep -rln "apps/arkadia-one" .github/workflows/` → **0**. Nothing type-checks,
builds or tests Arkadia One in CI, and `verification/capture.py` is executed by no
workflow. Baseline measured locally on `main`: `pnpm build` (tsc + vite) passes;
`pnpm test` yields **9 failed / 199 passed / 208** — five `ProjectWorkspace`
cases that render the console component without its `ProjectProvider`, four
`ConversationHeader.a11y` cases whose `conversation-head` test ids no longer
exist in source, and `src/files-activity.test.ts` reading a `files-activity.css`
that is not in the tree.

**Status: recorded, not repaired.** The failing nodes are pre-existing debt in
files this change does not touch; repairing three test files and wiring a new
workflow would widen a defect-fix PR. Proposed as two follow-ups:
`ci/arkadia-one-gate-01` (install + build + test + capture.py on
`apps/arkadia-one/**`) and a test-debt pass for the three files above.

---

## 3. Verification

### Frontend (`apps/arkadia-one`)

| Command | Result |
| --- | --- |
| `corepack pnpm build` (`tsc --noEmit && vite build`) | **PASS** |
| `corepack pnpm test` | 9 failed / **200 passed** / 209 — the same 9 pre-existing nodes as the pre-change run (name-for-name `diff` empty), `+1` is the new account-creation node |
| `python3 verification/capture.py --json` | **7 viewports, 0 failures**, 0 console errors, 0 overflow |

### Backend

| Command | Result |
| --- | --- |
| `python -m pytest tests/test_knowledge_postgres_namespace.py` | 5 passed, 2 skipped (no database) |
| `ARKADIA_TEST_POSTGRES_URL=…` same file | **7 passed** |
| `PYTHONPATH=archive/legacy_python pytest tests/ -q -rEf --continue-on-collection-errors` | 14 failed / 5807 passed / 23 skipped / 2 xfailed / 1 error |
| Failing-node set vs `main` (same files re-run on a stashed tree) | **identical, 14 nodes, `diff` empty** — zero regression |

The single `ERROR` is the sovereign-reserved CE-01 `weaver.autonomy`
module-vs-package collision. The pre-existing failures are unrelated to this
change and were not repaired; one of them,
`tests/test_durable_substrate.py::test_leading_comments_are_preserved_for_postgres_ddl`,
pins a `INTEGER PRIMARY KEY` → `BIGSERIAL` translation that `_TYPE_MAP` does not
perform — adjacent to D-1, deliberately left alone.

---

## 4. What is NOT claimed

* **Production behaviour is not verified for these fixes.** D-1 is a source change
  to the backend; D-2/D-4 are source changes to the frontend. No deployment was
  triggered, no production configuration was changed, and no merge was performed.
  Until a build containing this change is deployed, `https://arkadia-one.vercel.app`
  still serves `assets/index-CZzf-kp3.js` with the unscoped stylesheet, and
  `/api/knowledge/graph` still returns 500.
* **The Vercel deployment identity for that bundle is UNKNOWN** — no Vercel
  credential was available, and an observed hostname is not proof of canonical
  ownership (ADR-016). What *is* established is the API side:
  `/api/version` reports `0ef4c4ef…` with `revision_conflict=false`.
* **Authenticated end-to-end acceptance remains incomplete.** The account in
  `test-identity.json` authenticates against Firebase (UID
  `jbbqWrz9yaaXmyealZlKFc6PBWI3`), but the workspace cannot load while every
  Knowledge-backed read returns 500, so conversation lifecycle, project
  switching, repository access, Knowledge OS, Engineering Lab, missions and
  governed execution are **BLOCKED on D-1 being deployed** — not PASS, and not
  evidence that they work.
* The desktop screenshots in this folder were produced by the repository harness
  (`harness.html`, deterministic fixtures, `VITE_ARKADIA_TEST_IDENTITY`), not by
  an authenticated production session. `production-before-*` are production.

---

## 5. Evidence index

| File | What it shows |
| --- | --- |
| `production-before-desktop-1440.png` | deployed app, 1440×900: no rail, no panel, no context column, floating bar |
| `production-before-signin-1440.png`, `production-before-signin-412x915.png` | deployed sign-in threshold: sign-in only, no registration |
| `after-desktop-1440.png` | repaired shell at 1440×900: icon rail, navigation panel, canvas, context column |
| `after-mobile-390.png` | repaired shell at 390×844: drawer navigation preserved, single-line composer hint |
| `after-mobile-390-account-creation.png` | account creation reachable from the threshold, no bypass |
| `shell-geometry-before.json` / `shell-geometry-after.json` | the region geometry behind the table in D-2 |
