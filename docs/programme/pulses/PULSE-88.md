# Pulse 88 — the migration engine read rows positionally, so no PostgreSQL store could connect

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 88
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — persistence, migration and tenant-isolation substrate
**Directive §J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. `main`'s register ends at **§13 / pulse 47**; the live queue was
at pulse 87. Every row below was re-read from GitHub at pulse start.

| Claim inherited from pulse 87's record | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main`, `git ls-remote` | **advanced** to `f604495d` (pulse 86's own merge, #902) |
| Arkadia open drafts = **0** | `gh pr list --state open --limit 60` | **stale** — **1** (**#903**, draft, head `63df4de5`, pulse 87) |
| Media OS `main` = `df3dd60d`, open = **10** | `gh api`, `gh pr list` | SHA unchanged; open = **10** (#20–#29) |
| Farm OS `main` = `f8e10472`, open = **14** | same | SHA unchanged; open = **14** (#14–#27) |
| Arkadia `main` carries six red gates | `commits/f604495d.../check-runs`, full 40-char SHA | **confirmed** — `adapter-conformance`, `security-metadata`, `router-composition`, `persistence-contract`, `register-integrity`, `Deployed revision is the pushed revision` |
| Both product `main`s red | `check-runs` | **confirmed** — Media `validate` + `Typecheck, lint, tests, build`; Farm `validate` + `validate-and-test` |

**One correction to the inherited record, stated rather than silently applied.** Pulse 87 selected the
`adapter-conformance` and `security-metadata` repairs and left them **unmerged** in **#903**. Those two
gates are therefore still red on `main` and are **BLOCKED on human merge**, not available to this pulse.
A green repair on a branch is not a repaired pipeline.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | **Security** — F-2 (dev-mode JWT verification) | **No.** Fail-closed changes when authentication is enforced: an authorization-model change, reserved to the owner. |
| 2 | Architectural dependencies — CONTRACT-01/02 ratification | No — owner authority. |
| 3 | **Broken pipelines** — `adapter-conformance`, `security-metadata` red on `main` | No — repaired in **#903**, unmerged. **BLOCKED on human merge.** |
| 3 | **Broken pipelines** — `persistence-contract` red on `main` | **Yes.** Cause is a defect in this repository, dependencies satisfied, no open head claims it. |
| 3 | Product `main`s red | No — repairs #20/#14 green and unmerged. **BLOCKED on human merge.** |
| 3 | `Deployed revision is the pushed revision` | No — a deployment/runtime observation, not a repository defect. |
| 3 | `register-integrity`, `router-composition` | No — both need document rewrites that other open heads also append to. Recorded, not repaired here. |
| 4 | Missing universal capabilities | No — not higher than a red gate on `main`. |

Rank 3 was selected, restricted to the red gate whose cause is a defect in this repository and whose
dependencies are satisfied.

## 3. The bounded move

`main` at `f604495d` cannot open a single PostgreSQL store connection. `persistence/durable.py::connect`
opens psycopg with `row_factory=dict_row`, so every row is a **mapping**; `persistence/schema_migrations.py`
read every row **positionally**. `reconcile_additive_columns` runs on **every** `connect`, so the first
store operation on any PostgreSQL deployment raises `KeyError: 0`:

```
persistence/durable.py:491: in connect
    reconcile_additive_columns(raw, schema, dialect="postgres")
persistence/schema_migrations.py:266: KeyError
E           KeyError: 0
```

Three read sites carried the defect, and they are not one site:

| Site | Pre-repair shape | Reached on PostgreSQL by |
| --- | --- | --- |
| `_live_columns` | `{row[0] for row in rows}` over `information_schema.columns` | every reconciler run |
| `_row_count` | `int(row[0])` over `SELECT COUNT(*)` | every reconciler run, both dialects |
| `applied_versions` | `tuple(row[0] for row in rows)` | every `apply_migrations` call |

| Change | Path |
| --- | --- |
| One accessor that reads a row by **name when it is a mapping, by position otherwise**, with every read site routed through it | `persistence/schema_migrations.py` (+21/−6) |
| The guard: mapping-row parity, a recorded-version read, and a negative control that restores the positional shape and asserts it reddens | `tests/test_schema_migrations.py` (+3 nodes) |
| Gate selection: `persistence/**` and the contract added to **both** `paths` filters, the contract added to the executing step | `.github/workflows/solspire-postgres-persistence.yml` |
| The wiring guard: 11 nodes over the real workflow corpus | `tests/test_persistence_migration_ci_wiring.py` (new) |

**The wiring half is not a tidy-up; it is why the defect reached `main`.**
`grep -rn "test_schema_migrations" .github/workflows/` returned **0** matches, and the gate's `paths`
filters named `solspire/**` but **not** `persistence/**`. A change to the shared migration engine
therefore triggered **no gate anywhere in the repository**, while the gate that reported the symptom
(`persistence-contract`) never ran the module that caused it. The gate now executes the contract, is
selected by it, and executes its own wiring guard, so a rewrite of the gate is judged by the gate.

## 4. What the measurement found

**The repair, measured on a real `postgres:17` service container, on the exact CI command:**

| Tree | Result |
| --- | --- |
| `main` `f604495d` (pre-repair), the seven files the gate ran | **1 failed, 32 passed, 29 errors** |
| This branch, the same seven files | **62 passed** |
| This branch, the nine files the gate now runs | **108 passed** |

The arithmetic is exact: 32 + 29 + 1 = 62. The repair closed every red node in the gate and nothing else
moved. Evidence: `docs/programme/evidence/pulse-88/baseline-prerepair.txt` and `gate-postgres.txt`.

**Live negative controls, each against the real source and the real workflow, restored byte-identically:**

| Control | Mutation | Result |
| --- | --- | --- |
| C1 | restore the positional accessor (`_cell` -> `row[position]`) | the two mapping-row nodes **failed**; `3 failed, 32 passed` |
| C2 | run the contract against pre-repair `schema_migrations.py` | `test_the_reconciler_reads_mapping_rows_as_well_as_positional_ones` and `test_recorded_versions_are_read_from_mapping_rows` **failed** |
| W-A | remove the contract from the executing step | `test_some_workflow_executes_the_contract` **failed** (`1 failed, 9 passed, 1 skipped`) |
| W-B | drop `persistence/**` from the `pull_request` filter only | `test_executing_workflow_is_a_complete_gate[solspire-postgres-persistence.yml]` **failed** |

`sha256sum` of the workflow before and after each control is identical — `317857bb...` on the final
workflow — so the controls measured the workflow and left it unchanged. (An earlier control round ran
against `0e7a559b`, the value before the wiring guard was added to the executing step; the controls were
re-run against the final file and that value is superseded.)

**What the guard does not prove.** The mapping-row nodes drive the **shared accessor** over SQLite with
mapping rows; they do not execute the `information_schema` query, which SQLite does not have. That
branch is covered only by the live `postgres:17` service in the gate, which is why the evidence above is
a server run and not a local one. Stated plainly rather than implied: a dialect-agnostic accessor test
is not a PostgreSQL integration test.

## 5. Authorisation surface, measured

The repair changes **no** route, no dependency and no permission. `_cell` is a read-shape accessor
inside the migration runner; the only caller-visible change is that PostgreSQL connections now
**succeed** where they previously raised. No operation entered `/api/platform/v1`, so
`tests/fixtures/openapi_auth_boundaries.json` is untouched and the `security-metadata` gate is not
affected by this move (it stays red for the reason pulse 87 recorded).

**Tenant isolation is the property this unblocks, not a property this proves.** The 29 erroring nodes
were the workspace-membership, ownership-transfer, invitation and cross-tenant tests — the suite that
holds the tenant predicate on PostgreSQL — and it could not execute at all. It executes now (14 nodes in
`tests/test_organisation_workspace_manager.py`, all passing against a live server), but G3 is **not**
closed by that: a green suite is evidence about the code path, and G3 also requires production-strength
identity, which F-2 still caps.

## 6. Regression

| Surface | Result |
| --- | --- |
| SQLite path over every persistence suite (11 files, `DATABASE_URL` unset) | **164 passed, 3 skipped** |
| `tests/test_durable_substrate.py` + its wiring guard | included above, all passing |
| CP10 mutation boundary (`--judge` over the changed and new paths) | **PASS** |
| `py_compile` over the three changed Python files | **ok** |

**One pre-existing failure set was re-measured, not inherited.** `tests/test_programme_register_structure.py`
is **3 failed / 9 passed** on `main` `f604495d` (the CI `register-integrity` log names exactly those three
nodes) and **3 failed / 9 passed** on this branch — the same three: chronological ordering, reassigned
headings, and the reconciliation record. Appending §14 to the register does not change that count
(re-measured after the append). It is register debt from pulses 32–69 appending out of order, and
repairing it rewrites a document that #903 also appends to, so it is recorded as a **separate bounded
move**, not executed here.

## 7. Gates

| Gate | State after this pulse |
| --- | --- |
| G1 Architecture | Contracts unchanged; one accessor replaces three positional reads; no layer inversion. |
| G2 Implementation | **CLOSED for this defect** — the reconciler executes on PostgreSQL. |
| G3 Security | **OPEN** — the tenant-isolation suite now executes and passes, but F-2 caps identity strength. |
| G4 Testing | **CLOSED for this defect** — 108 passed on a live server; 164 passed / 3 skipped on SQLite. |
| G5 CI | **CLOSED for this gate** — `persistence-contract` reports **success** on head `0b4a02f4`, the exact revision this record ships in. `register-integrity` remains red on the same head with the identical three nodes it carries on `main`. |
| G6 Integration | Unchanged by this move. |
| G7 Operational acceptance | **OPEN** — no authorised identity has exercised a product workflow. |
| G8 Documentation | This record and register §14. |
| G9 Human acceptance | **OPEN.** |
| G10 Commissioning | **OPEN.** |

## 8. What has NOT changed

CONTRACT-01 and CONTRACT-02 remain unratified, so no deliverable can be `ACCEPTED`. `adapter-conformance`
and `security-metadata` remain red on `main` pending the human merge of **#903**; `router-composition`
and `register-integrity` remain red pending separate bounded repairs; `Deployed revision is the pushed
revision` is a runtime observation this pulse did not make. Both product `main`s remain red pending the
human merge of #20/#14. No adapter was written, no contract was ratified, no gate was closed that this
move did not close. **A repair is not an acceptance, and a local green run is not a CI result.**

## 9. Directive §J report

| Field | Value |
| --- | --- |
| PROGRAMME | Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`) |
| PULSE | 88 |
| SANDBOX | fresh session; three repositories re-read from GitHub |
| DELIVERABLE | Arkadia One |
| REPOSITORY | `Arkadia-Oversoul-Prism/Arkadia` |
| BASE SHA | `f604495dded5b6c295fe565dddfdf362e1130dde` |
| FINAL SHA | the branch head carrying this record (a document cannot contain its own hash) |
| BOUNDED MOVE | make the additive-migration reconciler row-shape agnostic, and make the gate select and execute it |
| IMPLEMENTATION | `persistence/schema_migrations.py`, `tests/test_schema_migrations.py`, `tests/test_persistence_migration_ci_wiring.py`, `.github/workflows/solspire-postgres-persistence.yml` |
| TESTS | 108 passed on `postgres:17` (exact CI command); 164 passed / 3 skipped on SQLite; 4 live negative controls |
| CI | head `0b4a02f4`: `persistence-contract` **success**; 14 other checks `success`; `register-integrity` **failure** with the same three pre-existing nodes as `main`. Evidence: `docs/programme/evidence/pulse-88/ci.txt` |
| PR | opened from `fix/persistence-migration-row-shape-01` |
| EVIDENCE | `docs/programme/evidence/pulse-88/` |
| GATES CLOSED | G2, G4 for this defect |
| GATES OPEN | G1 (unchanged), G3, G6, G7, G9, G10; G5 open for the rest of `main`'s red set, closed for this gate |
| BLOCKERS | human merge of #903 (two red gates), human merge of Media #20 / Farm #14, F-2, CONTRACT-01/02, `router-composition` + `register-integrity` debt |
| NEXT PULSE | `router-composition` reports `TASK publishes no envelope` — a shared-entity-envelope capability gap — alongside a capability-matrix node naming a test that exists nowhere. Diagnose both before selecting; the matrix defect is the cheaper of the two. |
| AUTHORITY REQUIRED | merge execution (GOV-04 operator only); CONTRACT-01/02 ratification; F-2 authorization-model change |
| STATUS | **COMPLETE** for the bounded move; the programme is not complete |

## 10. Deterministic next-action block

- **Current state:** `main` `f604495d` carries six red gates; this branch repairs the one whose cause is
  in-repository and unclaimed. 108/108 green on a live PostgreSQL service.
- **Evidence:** `docs/programme/evidence/pulse-88/` (baseline, gate, regression, register gate).
- **Blocker:** none for this move. CI on the pushed head is the next evidence, not an assumption.
- **Authorised action:** push this branch and open a **draft** pull request; no merge.
- **Forbidden:** merging, deploying, mutating production data, enabling auto-merge, force-push.
- **Completion condition:** `persistence-contract` reports **success** on the PR's exact head, and
  register §14 matches the state recorded here.
