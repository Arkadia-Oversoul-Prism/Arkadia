# Pulse 82 — a required capability was absent, and the store could not read its own history

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 82
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — required capability 15, backward-compatible migrations
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim below was re-read from GitHub in this sandbox.

| Claim inherited from pulse 81 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed** |
| Arkadia open drafts = 34 (#863–#896) | `gh pr list --state open --limit 40`, counted from the API's own array | **moved** — **35** (#863–**#897**) |
| `main`'s check-runs are green | `commits/3716ef77.../check-runs` | **confirmed** — 20 `success`, 4 `skipped`, **0 failure** |
| Media OS `main` = `df3dd60d`, red, 10 open | `commits/main`, `check-runs`, `pr list` | **confirmed** — `Typecheck, lint, tests, build` and `validate` both `failure`; #20–#29 open |
| Farm OS `main` = `f8e10472`, red, 14 open | same | **confirmed** — `validate` and `validate-and-test` both `failure`; #14–#27 open |
| Rank 1 (F-1 / F-1b credential routes) closed | `pulls/852`, `pulls/856` → `merged: true`; and read `api/key_routes.py` directly | **confirmed closed** — every route now carries `_require_auth` or `_require_sovereign` |
| `main`'s one failing acceptance node is repaired by the queue | `pulls/{884,887}/files`, then the head blob of `tests/test_arkadia_one_foundation_acceptance.py` | **confirmed** — both heads define `test_a_documented_recovery_procedure_is_executed` |

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** F-1 and F-1b merged, and the route surface re-read in this sandbox confirms it. |
| 2 | Architectural dependencies — CONTRACT-01/02 unratified | **No.** Owner authority. |
| 3 | Broken pipelines — both product `main`s red | **No.** Repairs #20 and #14 are green and unmerged, and each product queue is a stack, so a merge is a chain. BLOCKED on human merge. |
| 4 | **Missing universal capabilities — capability 15, backward-compatible migrations** | **Yes.** Not claimed by any open head, and not implemented. |
| 5–8 | Integration contracts, product workflows, acceptance suites, ops docs | §E's remaining clauses are consumer-side and blocked by rank 3; capability rows are claimed by open heads. |

Rank 4 was selected on the only unoccupied row in it. The decisive fact is not that
migrations were believed to exist — it is that **the required capability was absent**: there is
no `schema_migrations` table, no `PRAGMA user_version`, and no applied-migration record
anywhere in the repository (`grep -rn "schema_migrations\|PRAGMA user_version\|applied_migrations"`
→ 0 matches).

## 3. The defect

`CREATE TABLE IF NOT EXISTS` creates a table and does **nothing at all** to one that already
exists. So a column added to a store's declared DDL in a later revision is silently absent from
every database created before it, and the store then fails on its own historical data.

Measured on `main` `3716ef77` against the platform store — the one holding organisations,
memberships, invitations, ownership transfers and the audit chain:

```
columns after ensure_schema: ['id','display_name','lifecycle','created_by','created_at','updated_at']
get_for_subject FAILED: IndexError  No item with that key
```

`OrganisationWorkspaceManager.ensure_schema()` runs the DDL and the column is still absent;
the read path then raises `IndexError` from `row["version"]`, which reaches an API caller as a
500 rather than a schema error. The store could not read a workspace it had itself written.

Three further facts make this a programme-level gap rather than one store's oversight:

* `persistence/durable.py` already **tolerates** an additive `ALTER TABLE` on SQLite and rewrites
  `ADD COLUMN` to `ADD COLUMN IF NOT EXISTS` for PostgreSQL — but **0 of its 49 test nodes** mention
  `ALTER TABLE`, additive migration or ordering. The mechanism was untested, and nothing used it.
* Two stores hand-roll `ALTER TABLE … ADD COLUMN` inline (`solspire/project_store.py:142`,
  `solspire/project_db.py:87-92`). Each re-invents it, none records what it applied, and none can
  report whether a database is current.
* The platform store — the substrate every queued entity slice writes to — has no migration path
  at all.

## 4. What this pulse implemented

**`persistence/schema_migrations.py`** (new). Stdlib only. Two complementary surfaces:

* `apply_migrations(conn, migrations, *, store_key)` — an **ordered, recorded** path for a
  store that needs a named step. Versions apply in order, are recorded in `schema_migrations`
  per store, never re-apply, and duplicate versions are refused.
* `reconcile_additive_columns(conn, schema)` — derives the columns a store's declared DDL has
  that the live database lacks, and adds them. This is what closes the `IF NOT EXISTS` gap, and it
  needs no second description of any store's schema: it reads the DDL the store already declares.
* `classify()` guards **both** paths. `DROP`, `RENAME`, `ALTER COLUMN`, `DELETE`, `REPLACE` and
  anything unrecognised are refused, so a migration that could discard data cannot be expressed
  here at all.
* Refusal is **all-or-nothing**. A column that is `NOT NULL` with no `DEFAULT` cannot be added to
  a populated table, so the whole set is refused with `UnsafeMigration` naming the column and
  nothing is altered — a half-migrated database is not a reachable state.

**`persistence/durable.py`** — reconciled once per store per process from the single connection
funnel every store already uses, on both dialects (SQLite `PRAGMA table_info`, PostgreSQL
`information_schema.columns`). No store was edited: `solspire/organisation_workspace_manager.py`
is touched by four open heads, and pulse 81 measured four-of-four conflicts on it. The repair
reaches it anyway, because it is derived rather than declared per store.

**`tests/test_schema_migrations.py`** (new, 32 nodes) — drives the real substrate. The first group
proves the defect and its repair through `OrganisationWorkspaceManager`'s own schema and read path;
the rest pin additive-only refusal, all-or-nothing refusal, ordering, recording, idempotency, and a
parser that keeps `CHECK(role IN ('OWNER','ADMIN'))` whole.

### 4.1 A defect in the repair, found by the repair

The first cut of the column parser split a `CREATE TABLE` body on `","`. A column definition can
contain commas of its own — `role TEXT NOT NULL CHECK(role IN ('OWNER','ADMIN','MEMBER'))` — so the
repair emitted invalid SQL and the connection raised `sqlite3.OperationalError: near ")": syntax
error` on the platform store's own schema. It was caught because the guard runs the *real* store
rather than a synthetic two-column table. `_split_definitions()` now splits on top-level commas with
quote- and depth-awareness, and `test_a_check_constraint_with_commas_does_not_split_the_column`
pins it.

## 5. Tests and measurements

| Command | Result |
| --- | --- |
| `pytest tests/test_schema_migrations.py -q` | **32 passed** |
| `pytest tests/test_durable_substrate.py tests/test_durable_substrate_ci_wiring.py -q` | **58 passed, 1 skipped** (unchanged surface) |
| legacy-database probe, before the repair | `IndexError: No item with that key` |
| legacy-database probe, after the repair | column added in place; `get_for_subject` returns the original row; data preserved |
| `connect()` latency, platform store (14 statements, 6 tables) | **0.33 ms** average over 200 connects (1.08 ms without the per-process cache) |
| full suite, `main` `3716ef77` (detached worktree) | 15 failed, **6449** passed, 34 skipped, 2 xfailed, 1 error |
| full suite, this branch | 15 failed, **6482** passed, 33 skipped, 2 xfailed, 1 error |
| failing/error **node set** | **16 nodes, `sha256 dd1dbfd5…` on both sides**, `comm -3` empty |
| collected nodes | 6499 → **6531**, `+32` — exactly the new file, measured by `--collect-only` |

The `+33 passed` is `+32` new nodes plus one node that **skipped** on the `main` run and executed
on the branch run (34 skipped → 33). That node is in neither failing set; this pulse does not claim
to have identified which it was, and does not count it as a fix.

Files: `docs/programme/evidence/pulse-82/`.

## 6. Negative control (live, at the definition, restored byte-identically)

`_reconcile`'s body in the real `persistence/durable.py` was reduced to `_reconciled.add(key)`, so
every call site inherits the disabled behaviour. Result: **4 failed, 28 passed**, and the four that
redden are exactly the four nodes that assert the repair works. The file was restored and verified
by sha256; the suite returned to 32 passed.

The in-suite control `test_without_reconciliation_the_legacy_read_fails` drives the same defect
through monkeypatch, so the guard cannot be disarmed by deleting the live experiment.

## 7. What this pulse did not do

- **No merge, no deployment, no production data access, no credential change, no acceptance.**
- **No store was migrated destructively.** The runner cannot express one: `classify()` refuses it.
  A column that would need a value SQLite cannot supply raises instead of being guessed.
- **No store's DDL was edited.** `organisation_workspace_manager.py` is untouched; the repair is
  derived from what each store already declares.
- **The two inline `ALTER TABLE` call sites were not converted** (`project_store.py`,
  `project_db.py`). They work and they are on a contended path; making them record themselves is a
  bounded follow-on, not part of this slice.
- **`decidable` data-loss prevention is not claimed.** This proves additive drift is repaired and
  non-additive drift is refused. It does not prove any particular deployed database is current —
  that needs a deployment observation this pulse did not make.

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **35** (#863–#897) + this branch | `main` 20 success / 4 skipped / 0 failure |
| church-media-os | `df3dd60d` | **10** (#20–#29) | `main` red; #20 is its green repair, unmerged |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) | `main` red; #14 is its green repair, unmerged |

This branch touches `persistence/durable.py` and adds `persistence/schema_migrations.py` and
`tests/test_schema_migrations.py` — **no open head touches any of the three** (checked across all 35
Arkadia heads by path). It also appends to `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`, which 30
open heads append to; the append is end-of-file and purely additive, so it composes by union.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 82
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — required capability 15, backward-compatible migrations
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** give the platform substrate a real, ordered, recorded, additive-only migration
path — and prove an existing database is upgraded in place, with its data preserved, instead of
failing on its own history.
**IMPLEMENTATION:** `persistence/schema_migrations.py` (ordered+recorded runner, derived additive
column reconciliation, additive-only classifier, all-or-nothing refusal); reconciliation wired into
the single `durable.connect` funnel for both dialects with a per-process cache; a 32-node guard that
drives the real `OrganisationWorkspaceManager` schema and read path.
**TESTS:** 32 passed (new guard); 58 passed / 1 skipped (durable substrate, unchanged); one live
negative control (4 failed / 28 passed) restored byte-identically; full-suite failing/error node set
identical to `main` (16 nodes, `dd1dbfd5…`), `+32` collected attributed by `--collect-only`.
**CI:** UNKNOWN at this head until its checks are read; the change is executed by every store that
connects, so the durable, platform and foundation suites all exercise it.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-82/`.
**GATES CLOSED:** none.
**GATES OPEN:** G1 advanced (the migration rule is now one implementation instead of three ad-hoc
ones); G2 advanced (capability 15 exists); G3 advanced (the runner cannot express a destructive
migration); G4 advanced (+32 nodes over real code paths); G5 UNKNOWN at head; G6 unchanged; G7, G8,
G9, G10 open; CONTRACT-01/02 unratified, so no deliverable can be `ACCEPTED`.
**BLOCKERS:** rank 3 — both product `main`s are red and their repairs are green and unmerged, so no
product branch can produce a trustworthy verdict; rank 2 — contract ratification is owner authority;
rank 1 is closed.
**NEXT PULSE:** with capability 15 now implemented, the remaining unoccupied rows are the two inline
`ALTER TABLE` call sites (`solspire/project_store.py`, `solspire/project_db.py`) — convert them to the
recorded runner so a database can report whether it is current, which is the prerequisite for any
deployment-time migration check. If rank 3 unblocks (a human merges media #20 and farm #14), take the
Media OS adapter that verifies the audit trail with pulse 81's vectors instead, since that is the
consumer half of §E item 7.
**AUTHORITY REQUIRED:** human merges (#863–#897 or the queue, media #20–#29, farm #14–#27);
ratification of CONTRACT-01/02; the entitlement-source, machine-identity and signed-head decisions;
any deployment or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with a live control). Not merged,
not deployed, not accepted.
