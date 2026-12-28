# Pulse 22 — 2026-12-28 — The PostgreSQL render of a SQLite rowid primary key, and the gate that selected the translator without judging it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 22
**Sandbox:** fresh automation session; no pre-cloned state inherited, all three canonical
repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (durable substrate — the shared store layer every platform surface sits on)
**Directive section J report:** section 12 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`; the reason is
section 11, and it is the reason pulses 16 to 21 gave.

---

## 1. Re-verification of pulse 21, before any work

| Pulse 21 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git log -1 origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b` (PR #827, five gates now select stacked pull requests) |
| church-media-os `main` = `f53fe438` | commits API | **confirmed** |
| rhema-farm-os `main` = `241ae03c` | commits API | **confirmed** |
| Five open Arkadia drafts (#828, #829, #830, #831, #832) | `gh pr list --state open` | **confirmed**, five, all drafts; #829 is stacked on #828 (`baseRefOid` = #828's head) |
| The DDL parity node fails on `main` | `python -m pytest tests/test_durable_substrate.py -q` on `bbf6e67a` | **confirmed** `1 failed, 42 passed`; the failing node is `test_leading_comments_are_preserved_for_postgres_ddl` |
| Pulse 19 (#830) already repaired the three `test_platform_idempotency` nodes | `gh pr diff 830` | **confirmed** — #830 touches `tests/test_platform_idempotency.py` +23/-3. Those three nodes remain in `main`'s failing set and are **not** this pulse's work |
| `persistence-contract` is red on #831 | `gh pr checks 831` | **confirmed**, and attributable to the unmerged #830, not to #831: the job fails on `KeyError: 'detail'` in the three nodes #830 repairs |

Pulse 21 named this pulse's move in its own body: *"the SQLite→PostgreSQL DDL parity defect,
re-measured on `main` this pulse rather than cited"*. Pulse 19 had already deferred it as separate
work (`PULSE-19.md` §2, "a different defect (a DDL translation dropping `BIGSERIAL`). Recorded in §8
as separate work; not bundled"). The deferral is now discharged.

---

## 2. Move selection

Directive section F ranking, applied to the blockers as measured in this sandbox.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 — security / data integrity | machine identity for unattended callers, entitlement source, rate-limit policy, anonymous key-write fallbacks | **No** — owner decision / authorization change |
| 1 — security | `test_no_firebase_persistence_in_gate` (Living Gate `sessionStorage`) | **No** — self-declared F-01 proxy awaiting a sovereign decision |
| 2 — architectural dependencies | platform-owned project / task / approval projections | **No** — CONTRACT-02 defines no such entity; a design decision |
| 3 — broken build / migration pipeline | **the SQLite→PostgreSQL rowid render, and the gate that selected the translator but executed no test of it** | **Yes — selected** |
| 4 — missing universal capability | — | nothing eligible that rank 3 does not outrank |
| 5 — missing integration contract | conformance oracle exists (#831); the live half needs an authorized identity | **No** — external boundary |
| 6 — incomplete product workflows | Media OS and Farm OS drafts | **No** — human disposition of the open stacks |
| 7 — missing acceptance tests | Farm OS acceptance suite exists (#828) | blocked on merge |
| 8 — documentation / operations | adapter runbook, platform recovery | eligible, but rank 8 |

Rank 3 was selected, and it is the *narrowest* reading of it: one translator rule and the gate that
should have caught it. The two adjacent rank-3 candidates (`test_github_webhook_surface_inventory`,
`test_canonical_browser_report`) were left alone; they are different defects and bundling them would
make the change unattributable.

**Why this outranks product work rather than merely preceding it.** The durable substrate is the
layer every SolSpire, Weaver and Knowledge store is created through, and `DATABASE_URL` selects
PostgreSQL for the canonical deployment. A dialect translation that silently does not translate is a
data-integrity defect (an insert that works in the test suite and fails in the deployment), and the
guard for it existed, was red, and was executed by no gate.

---

## 3. The defect, measured

`persistence/durable.py` derives the PostgreSQL schema from each store's *existing* SQLite DDL, so the
two dialects cannot drift. Its `_TYPE_MAP` rewrote `INTEGER PRIMARY KEY AUTOINCREMENT` and left
`INTEGER PRIMARY KEY` untouched.

SQLite assigns a **rowid** to an `INTEGER PRIMARY KEY` column when the insert omits it. PostgreSQL
declares that column `NOT NULL` with no default. The same statement therefore admits the same data on
one backend and rejects it on the other.

Measured on `main` `bbf6e67a`, against a disposable PostgreSQL 17 container, using the translator
itself rather than a paraphrase of it:

```
SQLITE ids: [(1, 'x'), (2, 'y')]
RENDERED (pre-repair): CREATE TABLE IF NOT EXISTS parity_probe (id INTEGER PRIMARY KEY, note TEXT NOT NULL)
PG ID-LESS INSERT: REJECTED -> NotNullViolation null value in column "id" of relation "parity_probe" violates not-null constraint
```

That is the whole defect: one DDL, one insert, two different answers.

**Blast radius, stated rather than inflated.** A repository-wide scan for a rowid primary key that is
*not* `AUTOINCREMENT` finds exactly **two** occurrences at `bbf6e67a`: the test that demands the
render, and `runtime_worker/state.py` (`id INTEGER PRIMARY KEY CHECK (id = 1)`, a singleton row). That
module opens its own `sqlite3.connect` and never routes through the durable adapter, so **no
production schema today depends on the repaired rule**. The translator is the general contract, and a
store added tomorrow with a rowid key would have failed in the deployment with no test reporting it.
This pulse does not claim a live production incident; it closes a defect in a shared translator whose
guard was red on `main`.

---

## 4. The repair

One rule in `persistence/durable.py::_TYPE_MAP`, placed **after** the `AUTOINCREMENT` phrase so the
longer spelling wins, and before the bare-type rewrites:

```python
    # SQLite assigns a rowid to an ``INTEGER PRIMARY KEY`` column when the insert
    # omits it. PostgreSQL declares that column NOT NULL with no default, so the
    # same insert raises NotNullViolation. The render must carry the generator on
    # both spellings, or the derived schema is not a dialect translation at all.
    (
        re.compile(r"\bINTEGER\s+PRIMARY\s+KEY\b", re.IGNORECASE),
        "BIGSERIAL PRIMARY KEY",
    ),
```

`BIGSERIAL` is the same rendering the `AUTOINCREMENT` spelling already produced, so the two SQLite
spellings converge on one PostgreSQL shape instead of acquiring a second convention. An explicit-`id`
write stays legal (that is what keeps the singleton-row shape working), which is asserted rather than
assumed — see section 5.

Nothing else changed: `PRAGMA` skipping, the comment preservation, the trailing-comma strip and the
`ADD COLUMN IF NOT EXISTS` rewrite are untouched.

---

## 5. The guard, and its controls

`tests/test_durable_substrate.py` — **43 → 49 nodes** (`--collect-only` measured on both trees, not
inferred from the run totals). Six new nodes:

| Node | Property |
| --- | --- |
| `test_integer_primary_key_renders_with_a_generator` | the exact render, both spellings |
| `test_rowid_and_autoincrement_render_identically` | one PostgreSQL shape, not two |
| `test_rowid_render_is_idempotent` | a translated statement re-translates to itself |
| `test_rowid_with_a_check_constraint_keeps_the_constraint` | the singleton shape keeps its `CHECK` |
| `test_negative_control_untranslated_rowid_primary_key_is_not_a_translation` | fails against an inert translator |
| `test_postgres_and_sqlite_accept_the_same_idless_insert` | **live**: one DDL, one id-less insert, both backends, and the *untranslated* DDL rejected by the same server in the same node |

The last node is the one that matters. It skips without `ARKADIA_TEST_DATABASE_URL` (following
`tests/test_solspire_postgres_persistence_contract.py`), and it carries its own negative control: the
pre-repair DDL is executed on the same server and must raise `NotNullViolation`, so a server that
accepted everything could not satisfy it. It also inserts an explicit `id` into a `BIGSERIAL PRIMARY
KEY CHECK (id = 1)` table, so the generator cannot be "fixed" by forbidding explicit writes.

**Live negative control, on the real file.** The rule was removed from `persistence/durable.py` with
`git stash`, and restored:

| State | Result |
| --- | --- |
| rule removed | **6 failed**, 43 passed — all five new shape nodes *and* the live parity node, plus the node that was already red on `main` |
| rule restored | 48 passed, 1 skipped (no `ARKADIA_TEST_DATABASE_URL` in that shell) |
| rule restored **with** a PostgreSQL 17 server | **49 passed** |

`tests/test_durable_substrate_ci_wiring.py` — **10 nodes**, holding the gate:

1. some workflow executes the contract with pytest on `pull_request`;
2. that workflow is dispatchable;
3. every `paths` filter selects **every input the contract reads**, derived from the contract's AST
   (`persistence/__init__.py`, `persistence/durable.py`) rather than restated;
4. the executing step **and** its job can fail — no `continue-on-error`, no `if: false`;
5. the executing job supplies a non-empty `ARKADIA_TEST_DATABASE_URL`, because the live parity node
   otherwise skips and a gate whose strongest assertion always skips is an absence that reads as a
   pass.

Seven negative controls prove each detector bites: the mention-without-execution form
(`echo pytest <suite>`), a filter that omits an input, step-level and job-level
`continue-on-error`, `if: false`, an undispatchable gate, and a gate with no database. Each is proven
again **against the real workflow file**, not only against a synthetic fixture:

| Live control on `.github/workflows/knowledge-connection-lifecycle-guard.yml` | Result |
| --- | --- |
| contract removed from the executing step | `test_some_workflow_executes_the_contract` **failed**, 8 passed, 1 skipped |
| wiring guard removed from both `paths` filters | completeness node **failed**, 9 passed |
| `ARKADIA_TEST_DATABASE_URL` removed from the job | completeness node **failed**, 9 passed |
| `continue-on-error: true` on the executing step | completeness node **failed**, 9 passed |
| restored byte-identically (`sha256 718ea156…`) | **10 passed** |

---

## 6. The second defect: the gate selected the translator and judged nothing

`tests/test_durable_substrate.py` was executed by **no** workflow at `bbf6e67a`. The nearest surface
was `.github/workflows/knowledge-connection-lifecycle-guard.yml`, whose `paths` filters *selected*
`persistence/durable.py` while its step ran only the six Knowledge lifecycle files. A change to the
translator therefore ran a gate that never judged the translator — and the red node survived on
`main` because nothing executed it.

This is the class this programme has now recorded four times (console-contract domain, economic-seam
domain, `AGENTS.md`/`provider-routing`, the P1-A boot-syntax guard). It is not repaired here by
weakening anything:

- the two test files were added to **both** `paths` filters (the generic guards require them to stay
  identical) and to the executing step;
- `persistence/durable.py` became `persistence/**`, because the contract imports
  `persistence/__init__.py` **and** `persistence/durable.py`, and a filter that selects one input and
  not the other is the same masking hole one level down. This is strictly wider than what it replaced;
- the job now sets `ARKADIA_TEST_DATABASE_URL` against the PostgreSQL 17 service it *already*
  declares, so the live parity node executes instead of skipping.

---

## 7. Measurements

| Measurement | Command | Result |
| --- | --- | --- |
| the red node on `main` | `python -m pytest tests/test_durable_substrate.py -q` on `bbf6e67a` | `1 failed, 42 passed` |
| the same suite on this branch | same command | `43 passed` |
| the same suite, no database | same command | `48 passed, 1 skipped` |
| the same suite, PostgreSQL 17 | `ARKADIA_TEST_DATABASE_URL=… pytest tests/test_durable_substrate.py -q` | `49 passed` |
| the wiring guard | `pytest tests/test_durable_substrate_ci_wiring.py -q` | `10 passed` |
| the whole gate step, with PostgreSQL | the eight files the workflow executes | `103 passed, 2 skipped` |
| generic workflow + architecture guards | `pytest tests/test_ci_gate_trigger_coverage.py tests/test_workflow_injection_boundary.py tests/test_m02a_ci_gate_integrity.py tests/architecture -q` | `369 passed` |
| mutation boundary | `python scripts/cp10_mutation_boundary_policy.py --judge` on the changed paths | `PASS` |

**Regression attribution by node identity.** Full suite with
`PYTHONPATH=<repo>/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors`,
same sandbox, both trees:

| Tree | Result | Failing/error nodes | Node-set sha256 |
| --- | --- | --- | --- |
| `main` `bbf6e67a` (pristine worktree) | 18 failed, 6079 passed, 32 skipped, 2 xfailed, 1 error | **19** | `a8aef222…` |
| this branch | 17 failed, 6096 passed, 32 skipped, 2 xfailed, 1 error | **18** | `a3a618f7…` |

`comm -3` between the two sorted node lists reports **one** line, on the `main` side only:
`FAILED tests/test_durable_substrate.py::test_leading_comments_are_preserved_for_postgres_ddl`. The
branch introduces **zero** failing or erroring nodes and removes exactly the one it was written for.
The `+17 passed` decomposes as the 16 new nodes (6 + 10, by `--collect-only`) plus the repaired one.

The remaining 18 nodes are `main` debt this pulse did not touch and does not claim: the CE-01
`weaver.autonomy` collection error (sovereign-reserved), ten `test_mission_lifecycle_adapter_contract`
nodes (this sandbox has no `web/arkadia_console/node_modules/typescript`), three
`test_platform_idempotency` + one `test_arkadia_one_foundation_acceptance` node repaired by unmerged
#830, the Living Gate `sessionStorage` pin (F-01, sovereign), `test_canonical_browser_report`, and
`test_github_webhook_surface_inventory`.

The PostgreSQL used for the live measurement was a disposable `postgres:17-alpine` container on
`127.0.0.1:55432`, started for this pulse and removed afterwards. No production database, no shared
test database, no credential was touched.

---

## 8. State of the deliverables after this pulse

| Deliverable | Movement | Not claimed |
| --- | --- | --- |
| Arkadia One | the derived PostgreSQL schema now renders SQLite rowid keys with a generator, and the contract that proves it is executed by a gate with a live server | not merged, not deployed, not accepted |
| Media OS | none | adapter remains a draft on `church-media-os` #14 |
| Farm OS | none | adapter remains a draft on `rhema-farm-os` #13 |
| Cross-product integration | none | unchanged; the live half still needs an authorised identity |

---

## 9. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | advanced — one derived render, no second hand-written PostgreSQL schema |
| G2 Implementation | advanced — one translator rule; no product behaviour changed |
| G3 Security | advanced — a store added with a rowid key can no longer fail its inserts only in the deployment |
| G4 Testing | advanced — 16 new nodes, 8 negative controls (one executing the pre-repair DDL on a live server), 4 live workflow controls |
| G5 CI | pending on the pushed head; the gate that now executes this contract is dispatchable and can fail |
| G6 Integration | unchanged — static half only; the live half needs an authorised identity |
| G7 Operational acceptance | **OPEN** — needs authorised test identities |
| G8 Documentation | no movement — the delete/restore and dialect rules are documented in the module and here, but the platform recovery procedure is still owed |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

Nothing is `DELIVERED`.

---

## 10. Blockers, and the next eligible move

Blockers 1, 2, 4, 5 and 6 of the register's ranking are unchanged and remain human-decided or
externally blocked. What this pulse changed is only rank 3, and only its translator half.

**Next eligible move, in the order the evidence supports:**

1. **`test_canonical_browser_report` and `test_github_webhook_surface_inventory`** — the two other
   rank-3 nodes measured red on `main` this pulse. Both are pipeline-truth defects of the same family
   (a verdict decided in the wrong place; an inventory that no longer matches the live surface), both
   independent of every human decision, and neither overlaps an open draft.
2. **The platform recovery procedure and data-retention statement** (rank 8, blocker 8). G8 is a
   precondition for commissioning and has no owner.
3. **A second product domain** (Media OS editorial calendar / publishing; Farm OS procurement /
   forecasting) once the open product stacks are dispositioned — opening another product lane before
   that would break the one-bounded-move rule.

Do not re-open the translator: the `AUTOINCREMENT` and rowid spellings now converge, and the live
parity node pins both.

---

## 11. Register reconciliation owed

`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` is edited by three open drafts (**#828**, **#829**,
**#830**). A fourth copy from this pulse would contend on the same file for the same rows, so this
record states the rows instead:

| Register row | Value after this pulse |
| --- | --- |
| §0 verification table | Arkadia `main` `bbf6e67a`; church-media-os `f53fe438`; rhema-farm-os `241ae03c`; open Arkadia drafts **#828**–**#832** |
| §2 capability table | add: *durable substrate — derived PostgreSQL schema* → **IMPLEMENTED + TESTED** (`persistence/durable.py`, 49 nodes), gate `knowledge-connection-lifecycle-guard.yml` |
| §6 blocker 3 | the DDL-parity half is **closed in the tree, pending merge**; the webhook-inventory and browser-report halves remain open |
| §7 next eligible move | `test_canonical_browser_report` / `test_github_webhook_surface_inventory` (this section's item 1) |
| §10 pulse pointer | pulse 22 → `docs/programme/pulses/PULSE-22.md`, PR opened by this branch |

The register on `main` also carries two sections numbered §7 and two numbered §8 (an artefact of
pulses 05 and 08 appending rather than reconciling). That is a documentation defect for an
integration pass, not for this one; it is recorded here so the next register merge fixes it
deliberately instead of inheriting it silently.

---

## 12. Directive section J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 22
**SANDBOX:** fresh automation session; state re-read from GitHub, not inherited
**DELIVERABLE:** Arkadia One — durable substrate
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `bbf6e67a480377734d691d0b437d393d975c590b` (verified `origin/main`)
**FINAL SHA:** the head of `prog/pulse-22-postgres-rowid-parity-01` carrying this record
**BOUNDED MOVE:** render SQLite's implicit-rowid primary key as a PostgreSQL generator, and execute
the contract that proves it
**IMPLEMENTATION:** one `_TYPE_MAP` rule in `persistence/durable.py`; six nodes in
`tests/test_durable_substrate.py`; a new 10-node wiring guard; three edits to
`knowledge-connection-lifecycle-guard.yml` (paths, job env, executing step)
**TESTS:** `49 passed` (live PostgreSQL), `48 passed, 1 skipped` (no server), `103 passed, 2 skipped`
for the whole gate step, `369 passed` for the generic and architecture guards, `10 passed` for the
wiring guard, six-node live negative control, four live workflow controls
**CI:** on the pushed head of this branch (see the pull request); `persistence-contract` is expected
red on any branch cut from `main` until #830 merges, and that is recorded rather than smoothed over
**PR:** opened by this branch as a draft; **no merge, no deployment, no acceptance**
**EVIDENCE:** this document; `tests/test_durable_substrate.py`; `tests/test_durable_substrate_ci_wiring.py`;
the workflow diff; the measured runs in section 7
**GATES CLOSED:** none at programme level
**GATES OPEN:** G5 (this head), G6 live half, G7, G8, G9, G10
**BLOCKERS:** the human decisions in section 10 items 1–3 of the register ranking; the product stacks
await disposition
**NEXT PULSE:** `test_canonical_browser_report` **or** `test_github_webhook_surface_inventory`, one of
the two, re-measured before any edit
**AUTHORITY REQUIRED:** merge of #828–#832 and of this branch; CONTRACT-01/02 ratification and the §15
approvals; entitlement-source, machine-credential and rate-limit decisions; any `adapter_state`
change; every deployment, production data access and commissioning act
**STATUS:** PARTIAL — the bounded move is complete and verified in the tree; nothing is merged,
deployed or accepted
