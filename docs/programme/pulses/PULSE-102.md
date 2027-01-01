# PULSE 102 — the open queue does not compose, and the composition closes the last two universal types

Programme: `ARK-ECOSYSTEM-001` · directive form: OpenHands × Hourly Weaver × Fresh-Sandbox Closure
Measured 2027-01-01 in a fresh sandbox. Arkadia `main` = `08898620a964f561410e5e600a8e48ca3dc6fc47`.

## 1. Pulse-start verification (re-read from GitHub, nothing inherited)

| Repo | `main` | open PRs | `main` CI |
|---|---|---|---|
| `Arkadia-Oversoul-Prism/Arkadia` | `08898620` | 4, all drafts: #914 (p98), #915 (p99), #916 (p100), #917 (p101) | green (root-doc-deployment-host, register-integrity, engineering-scheduler, secret scan, deployed-revision all `success`; `validate-workflow` `skipped`) |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10f` | 0 | green (`validate`, `Typecheck / lint / tests / build`) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac` | 1 (#28) | **red**, already claimed by #28 |

The four Arkadia drafts are four stacked links of one chain, each based on `08898620`
and each green against the tree it was built on. None of them is on `main`.

## 2. The move selected, and why it ranks first

Directive §F ranks *architectural dependencies* above missing universal capabilities.
Four independently-green drafts that have never been composed are a dependency risk of
exactly that rank: each one is evidence about its own tree and about no other. Every
one of them touches `solspire/platform_workspace_router.py`, `platform_entity_envelope.py`,
the exact-set boundary fixture and the programme register — the four surfaces where the
entity stack is actually bound — so the queue's value is conditional on a fact nobody had
measured: **do they compose?**

They do not compose as-is. Measured, not assumed (evidence `evidence/pulse-102/composition.txt`):

```
merge #916 (2af7ad02) onto #915 head (ebcc1624):
  CONFLICT docs/programme/ARK-ECOSYSTEM-001-REGISTER.md
  CONFLICT solspire/platform_entity_envelope.py
  CONFLICT solspire/platform_workspace_router.py
  CONFLICT tests/test_arkadia_one_foundation_acceptance.py
  CONFLICT tests/test_platform_entity_envelope.py
```

Merging the drafts in any order, one at a time, would have put that conflict on whoever
merged second, with no record of how it should be resolved. The bounded move is therefore
to **compose the queue once, resolve it by measurement, and prove the composed tree** — so
the human merge has a single verified artifact instead of three unresolvable ones.

## 3. What was composed

Branch `feat/platform-universal-entity-composition-01` from `08898620`, then each head
merged in:

| Merge | Head | Content | Conflict |
|---|---|---|---|
| `c6ad247a` | #914 | architecture evidence (docs only) | none |
| `7a3f3328` | #915 | ASSET, RESOURCE, PRODUCTION envelope — 9 of 11 bound | register only |
| `57e6e747` | #916 | PERSON — 10 of 11 | 5 files |
| `81d8157e` | #917 | EVENT — 11 of 11 | 5 files |
| `038fefc5` | — | the two gate repairs the composition compelled (§6) | — |

All four heads are now ancestors of the branch (`git merge-base --is-ancestor`, 4/4 yes).

## 4. Why the conflicts are not design conflicts

Every conflicting hunk is a **union of two additive sides**. This was established by
measurement rather than by reading intent: each head, diffed against `main`, is a *pure
insertion set* in the router —

```
#915  +472 = 2 imports + 2 schema lines + 72 body-class lines + 396-line EOF block
#916  +150 = 1 import  + 1 schema line  + 148-line EOF block
#917  +134 = 1 import  + 1 schema line  + 132-line EOF block
```

— so the composed router is arithmetically determined: `1350 (main) + 472 + 150 + 134`.
The composed file measures **2106 lines**, parses, and carries 92 route decorators. The
router was not hand-merged hunk by hunk; it was composed from `ours` plus each head's
three insertions with the anchors asserted, so a silent partial application is impossible.

The register conflict is chronological: `§16…§20` (pulses 94–99) precede `§21` (pulse 100)
and `§22` (pulse 101), and the composed document now carries them in that order.

The exact-set boundary fixture **auto-merged correctly** and is the strongest single
piece of evidence that these heads are additive: `431 (main) + 19 (#915) + 6 (#916) + 4 (#917)
= 460`, measured 460.

## 5. Resolution policy

Union the additive sides; never drop a named surface; never invent a new one. Two
consequences worth stating because they bound review:

- `BOUND_TYPES` is the full eleven, in the directive's own order.
- `UNIVERSAL_TYPES` is unchanged. No head added a type; the composition only binds the
  ones already declared.

## 6. The composition tripped a designed tripwire — and it was right

`tests/test_platform_entity_envelope.py::test_the_unbound_universal_types_are_named_not_implied`
asserted that at least one universal type was *unbound*, with the message:

> every universal type is bound, so the capability matrix row claiming a gap is stale and
> must be promoted rather than left as a passing skip

The composition bound the eleventh type, so the node failed. That is the tripwire doing
its job: the row in `tests/test_arkadia_one_foundation_acceptance.py` still advertised
"the other six … still have no universal contract". Two obligations followed, and both are
real work rather than test churn:

1. **Promote the row.** `Universal entity contracts` moves `PARTIAL` → `PRESENT`, naming
   the executable evidence in its own module
   (`test_every_universal_entity_carries_the_shared_envelope`, which drives the real
   router and asserts `observed & UNIVERSAL_TYPES == set(BOUND_TYPES)`).
2. **Make the tripwire two-directional instead of deleting it.** A promotion is only
   correct while the gap stays closed, so the node now fails if a type becomes unbound
   while the row still claims `PRESENT` — reading the row's state from the matrix source
   rather than importing a test module.

The composition also exposed the recurring hand-maintained-list defect: `person` and
`event` were producers the fixture builds but that `CONFORMANCE_PRODUCERS` and
`LEGACY_KEYS` did not name, so two producers would have escaped both the conformance check
and the additive-envelope assertion. Both lists now carry them, and the additive pin for
each was verified against the live payload.

## 7. Measured results

| Suite | Result |
|---|---|
| `tests/test_platform_entity_envelope.py` + foundation acceptance + both boundary suites | **196 passed** |
| `tests/architecture` + `test_solspire_route_composition.py` + its wiring guard | **43 passed** |
| adapter conformance, manifest derivation, person/event/asset/resource/production/deliverable entities, both wiring guards | **142 passed** |
| programme register structure + CI wiring | **34 passed** |
| CP10 mutation boundary judge over all 78 changed paths | **PASS** |
| `python -m py_compile api/main.py` | OK (`api/main.py` untouched, 2600 lines) |
| full suite, composed tree | **11 failed, 7042 passed, 43 skipped, 2 xfailed, 1 error** (522 s) |

Regression attribution by **node identity**, never by count — the failing/error set is
**12 nodes** (`sha256 650b48ac…`) and is byte-identical to the same three files re-run on
`main` `08898620`: `comm -3` empty. The three files are the known classes:

- `tests/test_autonomy.py` — the CE-01 `weaver.autonomy` module-vs-package collision, reserved to the sovereign.
- `tests/test_mission_lifecycle_adapter_contract.py` (10) — environment-only; needs `web/arkadia_console/node_modules/typescript`.
- `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate` (1) — pre-existing on `main`.

Zero failures in any platform, entity, envelope, boundary, adapter, register or
architecture suite.

## 8. What this does not do

- It does **not** merge anything. GOV-04 governs merge execution; this is a draft for a human.
- It does **not** deploy or commission. `api/main.py` is untouched and no runtime was observed.
- It does **not** close D.1 item 8's *acceptance* gate. `PRESENT` means eleven types carry
  one envelope and a live producer emits each — G1/G2/G4 evidence. G9 human acceptance and
  G10 commissioning remain open, as they do for the whole platform.
- It does **not** prove the two **product** adapters. Their manifests derive cleanly and
  identically from both product `main` branches, but no adapter was run against this
  composed API. Defect recorded rather than papered over: the Media manifest fixture pins
  `9a01f19a`, a commit that has since diverged from that repo's `main`, so the pin is
  evidence of *shape* and not of provenance.
- Farm OS `main` stays **red** (claimed by #28) and Media OS was not touched.

## 9. Queue state at pulse end

The four drafts (#914–#917) are superseded as *merge candidates* by this one composition:
merging them individually reproduces the conflicts measured in §2. The human decision is
therefore one merge, not four. Their branches remain on the remote and are not deleted or
force-pushed.

## 10. Pulse report

```
PROGRAMME:   Arkadia Ecosystem Integration Programme (ARK-ECOSYSTEM-001)
PULSE:       102
SANDBOX:     fresh, 2027-01-01
DELIVERABLE: Arkadia One
REPOSITORY:  Arkadia-Oversoul-Prism/Arkadia
BASE SHA:    08898620a964f561410e5e600a8e48ca3dc6fc47
FINAL SHA:   feat/platform-universal-entity-composition-01 (see PR)
BOUNDED MOVE: compose the four open entity drafts into one verified tree
IMPLEMENTATION: 4 merges + union resolution + capability-row promotion +
                two producer key/coverage pins + two-directional tripwire
TESTS:       196 / 43 / 142 / 34 passed across the gates above; full suite
             11F 7042P 43S 2xfail 1E, failing-node set identical to main
CI:          pending on the pushed head
PR:          opened from this branch (base main)
EVIDENCE:    docs/programme/evidence/pulse-102/
GATES CLOSED: G1 architecture, G2 implementation (D.1 item 8), G4 tests
GATES OPEN:  G3 (adapter-level auth proof), G6 (product adapters vs this API),
             G9 human acceptance, G10 commissioning
BLOCKERS:    human merge authority (GOV-04); Farm OS main red, claimed by #28;
             Media adapter fixture provenance pin
NEXT PULSE:  run the Media OS read-only adapter against this composed API
             surface, or repair Farm OS main (whichever the register ranks higher)
AUTHORITY:   merge of this PR; any decision about the four superseded drafts
STATUS:      COMPLETE
```
