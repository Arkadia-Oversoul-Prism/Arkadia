# Pulse 83 — a database could be migrated but never asked whether it needed to be

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 83
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — capability 15, second slice
**Directive section J report:** section 9
**Depends on:** PR **#898** (pulse 82). This branch is stacked on its head `98c63858`, because the
migration runner it reports on does not exist on `main`. Nothing here is mergeable before #898.

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Each claim was re-read from GitHub.

| Claim inherited from the register (§12.82, pulse 82) | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `git rev-parse`, `git ls-remote origin main` | **confirmed**, unchanged |
| Arkadia open drafts = **35** | `gh pr list --state open --limit 200` | **stale** — **36** (#863–#898) |
| `main` is green | `commits/3716ef77.../check-runs` (full 40-char SHA) | **confirmed** — 20 `success`, 4 `skipped`, **0 failure** |
| Media OS `main` = `df3dd60d`, red | `commits/main`, `pulls` | **confirmed**; 10 open drafts (#20–#29) |
| Farm OS `main` = `f8e10472`, red | same | **confirmed**; 14 open drafts (#14–#27) |
| Pulse 82's migration substrate is unmerged | `persistence/` on `main` holds only `__init__.py` and `durable.py` | **confirmed** — no `schema_migrations.py`, no `PRAGMA user_version`, no record table |
| Pulse 82's guards are executed by CI | `grep -rn "schema_migrations" .github/workflows/` | **false** — **0 matches**. 427 lines of new guards had never run under CI |

The last row is the correction this pulse records rather than applies silently: pulse 82 landed a
substrate and its guards, and **no workflow named either**. That is the class this repository has
already recorded twice (the baseline-fingerprint guard, the boot-syntax guard): a guard no workflow
executes is decoration.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No — closed.** Pulse 82 verified `pulls/852` and `pulls/856` are merged and every route in `api/key_routes.py` carries `_require_auth` or `_require_sovereign`. Re-read here: `merged: true` on both. |
| 2 | Architectural dependencies | No — CONTRACT-01/02 ratification is owner authority. |
| 3 | **Broken build / migration pipelines** | **Partly.** Both product `main`s are red and their repairs (#20, #14) are green but unmerged → **BLOCKED on human merge**. Arkadia's own migration pipeline is eligible and unclaimed. |
| 4 | Missing universal capabilities | No — every open technical row is claimed by an open head (#863–#898). |
| 5–8 | Integration proofs, product workflows, acceptance, ops docs | Blocked by rank 3 or contended. |

Rank 3 was selected, in its Arkadia half. Pulse 82 named the slice itself: *"The two inline
`ALTER TABLE` call sites were not converted, so no database can yet report whether it is current —
that is the prerequisite for any deployment-time migration check."*

**No open head touches `solspire/project_store.py`, `solspire/project_manager.py`,
`scripts/schema_status.py`, or `.github/workflows/schema-migration-contract.yml`** — measured by
querying `pulls/{n}/files` for all 36 open PRs. Only #898 touches `persistence/`.

## 3. The bounded move

One property — *a database can report whether it is current, without being written to* — plus the
declaration repair that makes the report true, plus the gate that executes both.

| Change | Path |
| --- | --- |
| The report: `schema_status`, `recorded_versions`, `pending_versions`, `SchemaStatus` | `persistence/schema_migrations.py` |
| The deployment-time surface: read-only CLI with exit codes `0/1/2/3` | `scripts/schema_status.py` (new) |
| The root table declares its whole shape instead of hand-writing `ALTER` | `solspire/project_manager.py` |
| The corpus tables declare the four authorization columns instead of hand-writing `ALTER` | `solspire/project_store.py` |
| The guards: 14 nodes | `tests/test_schema_currency_report.py` (new) |
| The gate that judges itself: 10 nodes | `tests/test_schema_migration_ci_wiring.py` (new) |
| The gate | `.github/workflows/schema-migration-contract.yml` (new) |
| This record, the register append, the captured evidence | `docs/programme/` |

### 3.1 The defect, measured on `main`

Two stores bypassed the substrate entirely:

```
solspire/project_manager.py:28   for column_sql in ("ALTER TABLE projects ADD COLUMN owner_uid TEXT", ...):
                                     try: conn.execute(column_sql)
                                     except sqlite3.OperationalError: pass
solspire/project_store.py:142    conn.execute(f"ALTER TABLE project_repositories ADD COLUMN {column} {ddl}")
```

Both connect with **raw `sqlite3.connect`**, not `durable.connect`, so neither is reconciled by the
substrate. And because the columns were absent from their own `CREATE TABLE` declaration, **no
derived report could see them**: a report reading declarations would have called those databases
current while they were missing four columns the store reads on every repository read. The
`except sqlite3.OperationalError: pass` is the second half of the defect — it cannot distinguish
"already present" from any other failure, so a real migration failure was silent.

The repair is that the **declaration is the single description**: both tables now declare every
column they use, and `reconcile_additive_columns` adds what an older database lacks. The hand-written
`ALTER`s are gone, and a guard reddens if one returns.

## 4. What the measurement found

**The report is read-only, and that is structural rather than promised.** The CLI opens the database
as `file:<path>?mode=ro`, so it cannot write; the tests additionally compare the file's sha256 across
the call and assert the record table is still absent afterwards, because a report that created
`schema_migrations` would be a write dressed as a read.

| Property | Measured |
| --- | --- |
| Legacy database (pre-dates the four columns) | `PENDING`, naming exactly `verified_state`, `verified_at`, `verified_permissions`, `default_branch` and `projects.owner_uid`, `projects.deleted_at` |
| The report against that database | sha256 unchanged; `schema_migrations` still absent |
| The report against a `chmod 444` file | still reaches `PENDING` — it cannot have written |
| `project_store._migrate` on the legacy database | columns added, `PENDING` → `CURRENT`, and **the rows survive**: `[('p1','Legacy')]`, `[('r1','Arkadia-Oversoul-Prism')]` |
| `project_manager.ensure_projects_table` alone | root table `CURRENT`, `owner_uid`/`deleted_at` present |
| An empty declaration | `UNKNOWN`, not `CURRENT` — the report abstains rather than claiming parity |
| A declared migration never applied | `PENDING` with `pending_versions == (1, 2)`, `record_present False` |
| After `apply_migrations` | `CURRENT`, `applied_versions == (1, 2)`, `record_present True` |
| A version recorded for one store | invisible to another store (`store_b` still pending) |
| CLI on a migrated database | exit **0** |
| CLI on a pending database | exit **1** |
| CLI on an absent database | exit **2**, `reason: database_not_present` |
| CLI usage error (`--db` with no `--store`) | exit **3** |

Two design decisions are recorded because they are contract questions, not preferences:

* **Absent database → `UNKNOWN`, not `CURRENT`.** A missing file is not a current schema. The
  abstention is deliberate: a deployment check that reads "nothing to migrate" for a database that
  is not there would pass in exactly the case it exists to catch.
* **Empty declaration → `UNKNOWN`.** Nothing was inspected, so nothing is claimed. The alternative
  is a check that passes because it looked at nothing.

## 5. Tests, controls and CI

| Measurement | Command | Result |
| --- | --- | --- |
| The currency report's guards | `pytest tests/test_schema_currency_report.py -q` | **14 passed** |
| The gate's own wiring guard | `pytest tests/test_schema_migration_ci_wiring.py -q` | **10 passed** |
| Pulse 82's substrate guards | `pytest tests/test_schema_migrations.py -q` | **32 passed** |
| Store-adjacent regression | `pytest tests/ -k "project_store or project_manager or workevent or organisation_workspace"` | **66 passed**, 1 pre-existing collection error (CE-01) |
| The generic workflow scanners | `test_ci_gate_trigger_coverage`, `test_workflow_injection_boundary`, `test_gate_filter_selection` | **358 passed** |
| CP10 mutation boundary on every new path | `scripts/cp10_mutation_boundary_policy.py --judge` | **PASS** |
| Full-suite regression, node identity | see §5.1 | see §5.1 |

### 5.1 Full-suite regression, attributed by node identity

Both trees were run in this sandbox with the same command and dependency set, on the **same base**:
this branch against **#898's head `98c63858`**, not against `main`. Comparing against `main` would
have attributed #898's changes to this pulse.

| Tree | Result | Failing/error nodes |
| --- | --- | --- |
| base `98c63858` (#898), detached worktree | 16 failed, **6480** passed, 34 skipped, 1 error, 419.9 s | **17**, `sha256 a97df1c0…` |
| this branch | 15 failed, **6516** passed, 33 skipped, 1 error, 408.7 s | **16**, `sha256 6375b90c…` |

`comm -3` between the two sorted lists has exactly **one** line, and it is indented on the **base**
side: `test_forge_openapi_security_boundary.py::test_forge_uses_the_declared_sovereign_header_not_a_body_secret`
fails on the base run and does **not** fail on the branch run. It passes in isolation on the branch
(`1 passed in 0.83s`), which places it in the order-dependent class already recorded for this
repository — the branch adds three test files, which changes collection order. **Zero nodes fail on
the branch that pass on the base, and no pre-existing failure is masked.** The `+36 passed` is not
the new node count (24); the remainder is that recovered node plus nodes that skipped on one run and
executed on the other. The claim that holds is the node-set comparison.

### 5.2 A discovered integration defect, attributable to #898 and **not repaired here**

`tests/architecture` is **1 failed, 10 passed** on this branch, and the failure is not this pulse's —
the same node is in the **base** full-suite run at `98c63858`:

```
docs/programme/evidence/pulse-82/legacy-db-probe.py: Layer 5 imports from Layer 2:
'solspire.organisation_workspace_manager' (violation of ADR-015)
```

`git diff --stat 98c63858 -- docs/programme/evidence/pulse-82/` is empty, so the file is byte-identical
to the base this branch is stacked on: **#898 introduces the violation**. It was invisible there
because `tests/architecture` is executed only by `provider-routing.yml`, which is path-filtered to
`weaver/**`, `providers/**`, two named test files and one document — a pull request touching
`persistence/` and `tests/test_schema_migrations.py` runs it nowhere. This is the same "a guard no
workflow executes" class, one layer up.

It is **recorded, not repaired**, for two reasons: it is another pulse's committed evidence artifact,
and editing it here would create a cross-branch conflict on a file this pulse does not own. The
minimal remedy, for whoever holds #898, is to store the probe as `legacy-db-probe.py.txt` (it stays
verbatim and remains runnable via `python -`) and update its reference in `PULSE-82.md`; registering it
in `REGISTERED_ARCHITECTURAL_DEBT` would be wrong, because the freeze rule says fix the import rather
than register it. The consequence is stated plainly: **merging #898 turns `main`'s architecture suite
red** until that one file is renamed.

### 5.3 Live negative controls

`evidence/pulse-83/negative-control.txt`. Both controls edit the **real** file, run the **real**
suite, and restore the file byte-identically (sha256 recorded before and after).

* **Control 1** — remove `verified_permissions` from `project_store._SCHEMA`: **2 failed, 12 passed**,
  and the two that reddened are exactly the declaration assertions. Restored to
  `3e394199312fe6a5f0eabfd583cefd4fd4fc0c31823ac72689567376078fe7c6`.
* **Control 2** — replace an executing step with `echo python -m pytest …`: **2 failed, 8 passed**,
  the coverage check and the real-file control. Restored; **10 passed**.

A third defect was found in this pulse's own detector while writing control 2: the first cut
accepted `pytest` when the token before it was `-m`, so `echo python -m pytest tests/x.py` counted
as an execution — the same mention-versus-execution hole recorded for other wiring guards. The
detector now requires the interpreter to be the command word, and that shape is a permanent negative
control.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | capability 15 had a repair path but no verdict | **bound** — the report derives from declarations, so a store cannot describe its schema twice |
| G2 Implementation | migration substrate (unmerged) | **+ a read-only currency surface** and two stores that declare their full shape |
| G3 Security | hand-written `ALTER` swallowed every `OperationalError` | **removed**; the additive classifier now guards those additions |
| G4 Testing | 0 currency nodes | **+24 nodes** (14 + 10) |
| G5 CI | pulse 82's 32 guards executed by **no workflow** | **a gate exists that executes them and selects itself**; CI status at this head is read in the PR, not asserted here |
| G6 Integration | unchanged | unchanged — no product or deployed database was contacted |
| G7 Operational acceptance | OPEN | **OPEN** — the CLI is a deployment check, not an accepted operational workflow |
| G8 Operations | no way to ask a database whether it is current | **a documented, read-only, exit-coded check exists**; the runbook entry is not written |
| G9 / G10 | OPEN | OPEN |

**No programme gate was closed.** G8 advanced and G5 gained an execution surface; neither is
acceptance.

## 7. What this does not claim

- **No deployed database was inspected**, so no deployed database is claimed current.
- **`solspire/project_db.py` was deliberately not converted.** Its path is PostgreSQL-only and its
  statements include `ALTER COLUMN … TYPE … USING`, which is a column retype — refused by the
  additive classifier by design. Converting it would require a separately authorised non-additive
  migration, so it is recorded as outstanding rather than smuggled into an additive slice.
- **The report proves structure, not data.** A database with every column present can still hold
  rows a store cannot interpret. Nothing here reads values.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **36** (#863–#898) + this branch | `main` green; #898 is this branch's base |
| church-media-os | `df3dd60d` | **10** (#20–#29) | `main` red; #20 green |
| rhema-farm-os | `f8e10472` | **14** (#14–#27) | `main` red; #14 green |

This branch touches no file any other open head touches, **except** the register append, which is
purely additive so it composes by union with the other open appends.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
**PULSE:** 83
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — capability 15, currency reporting
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `98c638585b422aef33473d30e0eed272af342094` (PR #898 head; `main` is `3716ef77`)
**FINAL SHA:** this branch's head (recorded in the PR; a document cannot contain its own hash)
**BOUNDED MOVE:** make a database able to report whether its schema is current, read-only, with a
deployment-consumable exit code; declare the two stores' full shapes so the verdict is true; wire the
gate that executes both.
**IMPLEMENTATION:** `schema_status`/`recorded_versions`/`pending_versions`/`SchemaStatus`;
`scripts/schema_status.py`; `_SCHEMA` declarations in `solspire/project_manager.py` and
`solspire/project_store.py` replacing hand-written `ALTER`s; `.github/workflows/schema-migration-contract.yml`.
**TESTS:** 14 + 10 + 32 passed; 66 store-adjacent; 358 workflow-scanner; CP10 PASS; two live
negative controls.
**CI:** UNKNOWN at this head until its check-runs are read; the gate that executes the guards also
selects itself and every input they read.
**PR:** draft, stacked on `#898`, base `prog/pulse-82-backward-compatible-migrations`.
**EVIDENCE:** `docs/programme/evidence/pulse-83/`.
**GATES CLOSED:** none.
**GATES OPEN:** G5 gained an execution surface; G8 advanced; G6's deployed leg, G7, G9, G10 open;
CONTRACT-01/02 unratified.
**BLOCKERS:** rank 3 product half (Media `main` red, repair #20 unmerged; Farm `main` red, repair #14
unmerged) — human merge; rank 2 contract ratification; rank 4 every remaining row claimed.
**NEXT PULSE:** the deployment-time check now exists but nothing consumes it. The next bounded move is
to **call it from the deploy path** — a pre-deploy step that refuses to deploy against a `PENDING`
database — *only if* #898 has merged; otherwise convert `solspire/project_db.py`'s retype into a
separately authorised, recorded migration, since it is the last store whose shape the report cannot
see.
**AUTHORITY REQUIRED:** human merges (#898 first, then this branch; the Media and Farm repairs);
ratification of CONTRACT-01/02; any deployment, commissioning or acceptance act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.

## 10. What CI found that this sandbox could not — and the repair

The PR's check-runs at head `86a8016d` returned **21** checks, 18 `success` and 3 `failure`.
`main` at `3716ef77` has **zero** failing check-runs, so each failure had to be attributed rather
than excused. Two are pre-existing and one was this work.

| Check | Attribution | Evidence |
| --- | --- | --- |
| `schema-migration-contract` | **success** — the gate this pulse adds executes and passes | run `53000183783`'s sibling job |
| `persistence-contract` | **THIS PULSE** — see below | `solspire/**` is in its `paths`, so editing `project_store.py` selected it |
| `router-composition` | pre-existing | `test_arkadia_one_foundation_acceptance.py::test_no_row_claims_progress_without_an_executable_assertion` is in the `main` node list measured by pulse 82 |
| `security-metadata` | pre-existing | `test_openapi_boundary_determinism.py::test_every_composed_operation_keeps_its_adjudicated_boundary` ("expected the 392-operation inventory, got 399") is in the same `main` node list |

Neither pre-existing failure is repaired here: both are on `main`, neither is in this pulse's scope,
and repairing an unrelated red is exactly the scope expansion the contract forbids.

### The defect every SQLite test passed over

`persistence-contract` (`.github/workflows/solspire-postgres-persistence.yml`) runs against a real
PostgreSQL service and failed with:

```
persistence/schema_migrations.py:273: KeyError: 0
  return {row[0] for row in rows}
```

`persistence/durable.py:489` connects to PostgreSQL with **`row_factory=dict_row`**. A `dict_row` row
has no key `0`, so `row[0]` — a *positional* read — raises `KeyError: 0` there while the identical
query returns a tuple on SQLite. **Every test in this pulse's own suite used a tuple-row SQLite
connection, so all of them passed while the derivation was broken on the dialect the deployment
actually uses.** This is the local-pass/production-fail shape, caught by a gate rather than by review.

The repair is `_scalar(row, index, name)`: read by name with a positional fallback, applied to all
**five** positional reads in the module (`applied_versions`, `_live_columns` in both dialects,
`_row_count`, `recorded_versions`). Two nodes pin it by running the whole derivation against a
connection whose rows are dicts, and asserting it agrees with the tuple-row one:

* `test_the_report_reads_rows_by_name_because_the_deployment_does_not_use_tuples`
* `test_a_mapping_row_connection_reports_a_pending_database_pending`

**Control 3** proves they bite: reduce `_scalar` to `return row[index]` and exactly those two fail,
raising at `persistence/schema_migrations.py:161` — the same `KeyError: 0` CI reported from line 273.
Restored byte-identically (`sha256 f8818b2d…`), **16 passed**.

Two notes worth carrying forward. The defect was in **pulse 82's** `_live_columns`, not in this
pulse's new code: my report called it and inherited the crash. And it was invisible on #898 because
`solspire/**` is the trigger path and #898 touched only `persistence/` and `tests/` — so a latent
cross-dialect defect sat one path filter away from the job that would have found it.
