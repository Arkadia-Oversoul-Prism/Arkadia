# Pulse 120 — the canonical register had stopped being current, and nothing asked it

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 120
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** cross-cutting — directive §B (durable programme memory), prerequisite to 1/2/3
**Directive §J report:** this document

---

## 1. Pulse-start re-verification (nothing inherited)

Reconstructed from GitHub, not from the previous pulse's prose.

| Repository | `main` at pulse start | Open PRs | Notes |
| --- | --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` | **19** (all drafts) | `main` **does not import** |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10f` | **3** (all drafts) | `main` green; six §D.2 domains absent from `main` |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac8` | **3** (all drafts) | all three `MERGEABLE`/`CLEAN` |

Queue shape (measured, `/pulls?state=open`): Arkadia's 19 heads include four that address the same
boot break (#927, #928, #929, #933) and two that claim the same register section number (`§41`:
#933, #942) and three that claim `§20` (#931, #933, #934). Media OS #30 carries the domains `main`
lacks. Farm OS #28→#29→#30 is a stack.

## 2. The highest-ranked blocker, measured

### 2.1 `main` cannot import — proven three ways

```
python  ->  ast.parse(solspire/platform_workspace_router.py)
            SyntaxError: expected 'except' or 'finally' block, line 1554
whole tracked corpus (956 .py files)  ->  1 file does not parse (the same one)
tests/test_boot_syntax_boundary.py    ->  FAILED test_every_tracked_python_file_parses
```

The EVENT handler at `solspire/platform_workspace_router.py:1545` opens `try:` and the next
statement is the `@router.post(...)` decorator for the maintenance route — the `except` clause, the
`CreateEventBody` model and the `_events()` helper were all discarded by a merge resolution.

### 2.2 The gate worked; the boundary did not

`boot-syntax.yml` fires on `push: branches: [main]`, `paths: **/*.py`, and it **did** fire:

| commit | event | conclusion |
| --- | --- | --- |
| `059d01af` ("Bind the universal EVENT entity") | push | **failure** ← the break was caught |
| `52bbb2e7` | push | failure |
| `3a44a6ed` (Pulse 105) | push | failure |
| `c49f6e6d` (`main` head) | push | **no run** — docs-only, filter correctly silent |

So this is **not** a detection gap and **not** a selection gap. The gate detected a boot-broken
`main` continuously from 2027-01-01T21:26 and `main` stayed broken anyway: `main` has **no branch
protection and no rulesets**, so a red required gate blocks nothing. That is a human-authority
item (§8), not an agent-repairable one.

### 2.3 The repair exists, twice, unmerged — therefore BLOCKED

#928 (4 files: the `except` + body model) and #933 (36 files: the composed landing) both exist and
both are drafts. Pulse 119 measured #927 as import-only and therefore **not** a complete repair
(`app.openapi()` still raises `PydanticUserError`). This pulse may not merge and may not open a
third competing repair, so rank 3 is **BLOCKED on human merge authority**.

## 3. Move selection (directive §F)

| rank | blocker | disposition |
| --- | --- | --- |
| 1 | security / data-integrity | no open finding surfaced this pulse; Farm OS's discovery handler authenticates the caller and derives Farm authorization from Farm tables (read, not assumed) |
| 2 | architectural dependency | **selected** — see §4 |
| 3 | broken build pipeline (`main` cannot import) | BLOCKED on human merge (§2.3) |
| 4 | missing universal capabilities (ASSET/RESOURCE/PERSON/EVENT unbound) | implementations live on #930/#932; BLOCKED on merge |
| 5 | missing integration contracts | CONTRACT-01/02 ratification is human |
| 6 | incomplete product workflows | Media OS §D.2 gaps live on #30; Farm OS domains exist; BLOCKED on merge |
| 7 | missing acceptance tests | the integration proof depends on a platform that cannot import |
| 8 | documentation and operational readiness | partially repaired here as a precondition |

Rank 2 applies because **the programme's own durable memory was not being maintained**, and that is
what directive §B makes mandatory and what every fresh-sandbox pulse depends on to reconstruct
state without re-deriving it from GitHub.

## 4. The bounded move

### 4.1 What was measured

```
python scripts/programme_register_currency.py --derive
  register frontier: 98
  records present:   105
python scripts/programme_register_currency.py --check
  the register is behind the tree: unreported pulse records 99, 100, 101, 102, 103, 104, 105
  exit 1
```

Seven successful pulses landed with a record file and **no register section**. The existing guard
(`tests/test_programme_register_structure.py`) stayed green through all seven, because every one of
its assertions asks **register → record** (`every named pulse has a record file`). Nothing asked
**record → register**, which is the direction that failed.

Two commits show the gap was invisible rather than unmade — their messages assert a register update
their diffs do not contain:

| commit | message | actually changed |
| --- | --- | --- |
| `ba0998c7` | "**Programme register §25** and pulse 104 …" | `pulses/PULSE-104.md` only |
| `3a44a6ed` | "Pulse 105 — …" | evidence + `pulses/PULSE-105.md` + code; **0** lines to the register |

### 4.2 What was implemented

1. **`scripts/programme_register_currency.py`** — derives the register's *frontier* (the newest
   pulse any section claims) and the pulse records present in the tree, and reports every record
   newer than the frontier that no section reports. Parses both title forms:
   `measured by pulse 98` and `measured by pulses 99-105`.
2. **`tests/test_programme_register_currency.py`** — 22 nodes: the live frontier invariant, the
   parser (singular, range, five separators), positive and negative controls, the CLI's exit code
   in both directions, and its own executes-to-selects wiring proof parametrized over every
   workflow that runs it.
3. **Register `§26`** — reconstructs pulses 99–105 as **one** range section rather than seven,
   because every head appends at end-of-file and two appends at one position are mutually exclusive
   (pulse 69's finding, re-measured by pulse 119 as the `§41` collision). Titles are read from each
   record's own heading, not restated from memory.
4. **`programme-register-integrity.yml`** — the new guard and its script added to **both** `paths`
   filters and to the executing step (5 added lines).

Why the range matters: a pulse that reconstructs several missed records cannot restate them as
singular claims without authoring one section per pulse, and that is the shape the register cannot
compose.

## 5. Tests actually run

```
python -m pytest tests/test_programme_register_structure.py \
                tests/test_programme_register_ci_wiring.py \
                tests/test_programme_register_currency.py -q       -> 56 passed
python scripts/programme_register_currency.py --check              -> exit 0 ("register is current")
python -m pytest tests/architecture -q                             -> 15 passed
python -m pytest tests/test_workflow_injection_boundary.py \
                tests/test_ci_gate_trigger_coverage.py \
                tests/test_ci_suite_collection_continuation.py \
                tests/test_ci_verdict_step_integrity.py -q         -> 469 passed
printf '<4 paths>' | python scripts/cp10_mutation_boundary_policy.py --judge
                                                                   -> PASS (exit 0)
```

### 5.1 Live negative controls (both restored byte-identically)

| control | planted | result | restored |
| --- | --- | --- | --- |
| register reverted to `main`'s blob | the exact pre-repair state | **2 failed**, 20 passed — exactly the two defect-detecting nodes | 22 passed |
| currency test removed from the real executing step | the mention-vs-execution defect | **1 failed**, 21 passed — `test_every_workflow_that_runs_this_guard_satisfies_the_invariant` | 22 passed |

A guard that is silent on the defect and silent on its absence is not a guard; both controls run
against the **real** files, not a synthetic fixture.

### 5.2 Regression: node identity, not counts

Same ten suites, same environment, `-rEf --continue-on-collection-errors`:

| tree | result | failing/error node set |
| --- | --- | --- |
| `main` `c49f6e6d` | 1 failed, 609 passed | 1 node, sha256 `f4fd8a45c12de6462e204d19402b197ffb069ef1134032522bee719771f43ae0` |
| this branch | 1 failed, 609 passed | **identical** (same sha256) |

The single node is `tests/test_boot_syntax_boundary.py::test_every_tracked_python_file_parses` —
`main`'s own boot defect, present on both trees. `--collect-only` attributes the new work: the
currency guard collects **22**, and the two existing register suites collect **34 on both trees**.

Pre-existing and not attributable: `tests/test_repo_hygiene_gitignore.py` reports 2 failures on
`main` and on this branch identically (`lab/model.py` ModuleNotFound — an environment dependency
gap, not a tree defect).

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme

**PULSE:** 120

**SANDBOX:** fresh session; three repositories re-read from GitHub before any work

**DELIVERABLE:** cross-cutting — Arkadia One governance memory (§B); prerequisite to 1, 2 and 3

**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`

**BASE SHA:** `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`

**FINAL SHA:** recorded on the pull request for this pulse (`gate-hygiene/programme-register-currency-01`)

**BOUNDED MOVE:** make the canonical programme register's currency derivable and enforced, and
close the seven-pulse gap it had accumulated.

**IMPLEMENTATION:** `scripts/programme_register_currency.py`; `tests/test_programme_register_currency.py`
(22 nodes); register `§26`; `programme-register-integrity.yml` (+5 lines).

**TESTS:** 56 passed (register guards), 15 passed (architecture), 469 passed (workflow scanners),
CP10 `PASS`, live negative controls red→green as recorded in §5.

**CI:** not yet run at this head; this pulse does not claim a green gate. The gate that will judge
it is `programme-register-integrity.yml`, which this change also extends — so the change is judged
by the gate it modifies, and `tests/test_programme_register_currency.py` asserts that gate selects
the script, the guard and `docs/programme/**`.

**PR:** draft, on `gate-hygiene/programme-register-currency-01`

**EVIDENCE:** this document; `§26` of `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`; the two live
control transcripts in §5.1.

**GATES CLOSED:** none. G8 is *partially* addressed: the durable-memory precondition now exists and
is enforced. This pulse closes no acceptance gate and claims none.

**GATES OPEN:** G1 (Arkadia One cannot be imported, so its contracts are unexercised), G2, G3, G4,
G5, G6 (no adapter proof against a running platform), G7, G8 (commissioning/recovery procedures),
G9, G10.

**BLOCKERS:**
1. **`main` cannot import** — the highest-ranked engineering blocker. Repair exists on #928/#933;
   landing is human-only. Nothing in Arkadia One can be verified until it lands.
2. **`main` has no branch protection and no required checks**, so a red `boot-syntax` gate blocked
   nothing and `main` stayed broken for hours while three more commits merged over it.
3. **All 25 open PRs across three repositories are drafts**; the dominant finding across pulses 99,
   102, 103 and 104 is one class: *merged, and never on `main`*.
4. CONTRACT-01/02 unratified; ASSET/RESOURCE/PERSON/EVENT unbound on `main`.

**NEXT PULSE:** the single highest-value eligible move remains outside an agent's authority
(landing the boot repair). The recommended bounded move is therefore **not** another repair head:
re-measure the frontier of each repository's queue as a composition after the boot repair lands,
because every queued regression claim was measured against an unimportable baseline and is not
transferable.

**AUTHORITY REQUIRED:**
1. Land the Arkadia boot repair (#928 or #933) — human merge.
2. Add branch protection / required checks to `main` (Arkadia), so a red boot gate blocks.
3. Land the Media OS and Farm OS queues (#30→#31→#32; #28→#29→#30) — human merge.
4. Ratify CONTRACT-01 / CONTRACT-02.

**STATUS:** **PARTIAL** — one bounded architectural repair implemented and measured; the
programme's primary blocker is BLOCKED on human merge authority and is recorded, not concealed.
