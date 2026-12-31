# Pulse 76 — the queue composition was five heads stale, and the newest head collides with the queue in two gate files

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 76
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Arkadia One (Deliverable 1) — integration of the open queue
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub.

| Claim inherited from pulse 75 / the register | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77` | `gh api .../commits/main` | **confirmed** — `main` has not moved since pulse 46 |
| Arkadia open drafts = 28 (`#863`–`#890`) | `gh pr list --state open` | **stale** — **29** open (`#863`–`#891`) |
| Media `main` = `df3dd60d`, open `#20`–`#28` | same | **confirmed** — 9 open |
| Farm `main` = `f8e10472`, open `#14`–`#23` + `#24` | same | **confirmed** — 11 open |
| `main` is green | `commits/3716ef77.../check-runs` (full 40-char SHA) | **confirmed** — 19 `success`, 4 `skipped`, 0 failures |
| Media `#26`/`#27` are red, Farm `#21`/`#22` are red | `commits/<head>/check-runs` | **confirmed** — and attributed in §2 |

Two corrections to the register, stated rather than silently applied: the Arkadia queue is **29**
heads, not 28; and **`main` is green**, so this programme's blocking condition is the unmerged queue
rather than a red default branch.

## 2. Two recorded causes were checked, and one was wrong

Pulse 75's next-pulse note said `#22`'s own-head failure "is expected to be this same e2e defect" and
that `#21` "is not explained by it". Both expectations were read against the jobs' own step lists
rather than against the logs' loudest line:

| Head | Job | Red step | Actual error |
| --- | --- | --- | --- |
| Farm `#21` (`6540e6f1`) | `validate` / `validate-and-test` | step 9 `Run npm run typecheck` / step 7 `Typecheck` | `tsc --noEmit` |
| Farm `#22` (`d0f4c8d5`) | same | same | `tsc --noEmit` |
| Media `#26` (`eb494e07`) | `Typecheck, lint, tests, build` | step 11 `Production build` | `An error occurred in next/font` |
| Media `#27` (`9977ba78`) | same | same | same |

So **`#22` is not the e2e defect**. Both Farm heads fail at `scripts/arkadia-integration-proof.ts`
(`211,37`, `211,45`, `286,56`, `286,94`) — the proof script `#14`
(`fix/farmos-proof-script-typecheck-01`) repairs. `#21` and `#22` have base `main`, which is red; the
stack `#15`–`#20` is green because it is based on `#14`. Both Media heads fail in `next/font`, which
`#28` (`fix/mediaos-deterministic-font-build-01`) repairs. **Neither is a defect in the head's own
change, and both are instances of the same unmerged-repair blocker**, so neither is this pulse's move.

## 3. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No** — F-1 and F-1b merged (#852, #856); what remains (machine identity, entitlement source, rate-limit policy) is owner authority |
| 2 | Architectural dependencies | **No** — CONTRACT-01/02 ratification is owner authority |
| 3 | **Broken build pipelines / integration** | **Yes** — see below |
| 4–7 | Capabilities, contracts, workflows, acceptance | Claimed by open heads: `#863` carries `/approvals`, `#864` the entity envelope, `#881` version negotiation, `#882` failure isolation. A new slice would duplicate an open head. |
| 8 | Documentation | Behind 3 |

Within rank 3 the two largest instances (both product `main`s) are BLOCKED on human merges `#20` and
`#14`. The eligible instance is the one nobody owned: **the Arkadia queue's composition was measured
at pulse 70 over 24 heads and never re-measured after five more landed.** Directive §D item 4 requires
reviewing integration rather than individual pull requests, and this is the only surface that answers
"if a human merged this queue, what happens?"

## 4. The bounded move

Re-run the programme's own composition oracle over the **current** queue, and produce the composed
head that a human can merge as one unit.

| Change | Path |
| --- | --- |
| The composed head: `#886` + `#887`–`#891`, with every conflict resolved by a declared rule | branch `prog/pulse-76-queue-composition-current` |
| The full-queue measurement (28 heads, `#884` excluded) | `docs/programme/evidence/pulse-76/composition-full-queue.{md,json}` |
| This record and the register append | `docs/programme/` |

## 5. What the measurement found

Running the oracle over the current queue from `main` reports **two unresolved conflicts**, and one of
them is a defect no pulse had measured:

```
| 23 | origin/pr/886 | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 24 | origin/pr/887 | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md,
|                                        tests/test_openapi_boundary_determinism.py,
|                                        tests/test_openapi_security_production_contract.py |
```

`#886`'s conflict is expected: it *is* the reconciled head, so a section-union cannot decide between a
reconciled document and the accumulated appends it reconciled. `#887`'s second and third conflicts are
**not** documentation. They are a semantic collision between two independent pulses:

| Side | `test_openapi_boundary_determinism.py` | `test_openapi_security_production_contract.py` |
| --- | --- | --- |
| composed queue (`:2:`) | `assert len(live) == 415` | `assert len(operations) == 415` |
| `#887` (`:3:`) | `assert len(live) == len(pinned)` | `assert len(operations) == len(adjudicated)` |
| `main` (base) | `== 392` | `== 392` |

The composed queue grew the inventory 399 → 411 → 414 → 415 (Task entity, Organisation entity,
membership restore) and pinned the new number in two places. `#887` removed the literal entirely so
the two gates cannot disagree about which inventory they judge — its own comment names the defect it
repairs (`both pinned 392 while the fixture held 399`, red from `3f117dff`). Each side is self-consistent;
together they are a conflict, and **a human merging the queue in dependency order would have hit it**.

## 6. The resolution is mechanically determined

The composed fixture holds **415** operations and the composed app composes **415**, so the derived
form and the literal assert the same number on this tree. The derived form is strictly better, because
it is the one that does not have to be edited by the next pulse that adds a route. Resolution:

* take `#887`'s derived assertion in both files;
* keep the **composed** fixture (415), not `main`'s (399).

That is loss restoration rather than design: nothing from either side is discarded, and the choice
between them does not change the verdict on this tree.

## 7. Tests, controls and CI

Every measurement was taken in this sandbox on the composed tree. `main`'s dependency set was
installed from `requirements.txt`; no deployed origin and no production data were touched.

| Measurement | Result |
| --- | --- |
| The two OpenAPI gates | **5 passed** |
| `tests/architecture` + register structure + queue-composition + register CI wiring | **60 passed** |
| `tests/` selection `-k "platform or programme or register or queue or gate or openapi"` | **1473 passed**, 1 failed, 1 error |
| Register pulse coverage on the composed tree | every composed pulse 47–75 present; `#884` absent by construction |

The one failure and one error are **pre-existing on `main`** and are not attributed to the
composition: `tests/test_ais_w2_living_gate_grove_handoff.py::test_no_firebase_persistence_in_gate`,
and the CE-01 collection collision in `tests/test_autonomy.py` (sovereign-reserved).

**Live negative control** (`evidence/pulse-76/negative-control-openapi.txt`). Replacing the composed
415-operation fixture with `main`'s 399-operation fixture reddens **both** gates with their own derived
messages —

```
AssertionError: the live app composes 415 operations, the adjudicated fixture holds 399; ...
AssertionError: the live app composes 415 operations, the adjudicated inventory holds 399; ...
```

— so the derived assertion genuinely reads the fixture rather than restating a number, and it is not
vacuous on this tree. The fixture was restored byte-identically
(`sha256 b160e249824b52d16d13d605a9f4448dda6ad3d98453b7833d2c2fb7e8783573` before and after,
`git status --short` empty) and the gates returned to 5 passed.

**Resolution of the register conflicts** was declared, not guessed: sections `12.1` (`#887`), `12.2`
(`#888`) and `12.3` (`#889`) were appended by section identity; the accumulated reconciled bodies of
`0.4`, `7` and `8` were kept, because those are the pulse-05 blocker/next-move blocks that every later
pulse already supersedes. `#890` and `#891` merged cleanly.

## 8. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | — | **11 passed** on the composed tree |
| G2 Implementation | unchanged | unchanged — this pulse adds no capability |
| G3 Security | unchanged | unchanged |
| G4 Testing | the queue's integration was measured once, at 24 heads | **re-measured at 30 heads**, with the one new conflict resolved and controlled |
| G5 CI | — | **PASS** — 23/23 check-runs `completed/success` at `6ab6d477`, read from GitHub |
| G6 Integration | unchanged | unchanged — no deployed origin contacted |
| G7 / G8 / G9 / G10 | OPEN | OPEN |

**No programme gate was closed.** A composed, tested head is a precondition for a trustworthy merge;
it is not an acceptance, and this pulse merges nothing.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 76
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Arkadia One (Deliverable 1) — integration of the open queue
**REPOSITORY:** `Arkadia-Oversoul-Prism/Arkadia`
**BASE SHA:** `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** this branch's head (recorded in the PR; the register cannot contain its own hash)
**BOUNDED MOVE:** re-run the composition oracle over the current 28-head queue, resolve the one new
code conflict by its mechanically determined rule, and produce a composed head containing all 30 open
Arkadia pull requests.
**IMPLEMENTATION:** the composed branch (`#886` + `#887`–`#891`); two test files resolved to `#887`'s
derived inventory assertion against the composed 415-operation fixture; the register resolved by
section identity with the superseded blocks recorded; this record, the register append and the
captured evidence.
**TESTS:** OpenAPI gates 5 passed; architecture + programme gates 60 passed; broad selection 1473
passed / 1 pre-existing failure / 1 pre-existing CE-01 error; negative control reddens both gates and
restores byte-identically.
**CI:** PASS — 23/23 check-runs `completed/success` at `6ab6d47734bee7c838534b08d28f08e75ed1adc1`
(`gh api .../commits/<full sha>/check-runs`); `mergeStateStatus = CLEAN`, draft.
**PR:** draft, this branch, base `main`.
**EVIDENCE:** `docs/programme/evidence/pulse-76/` (full-queue composition report, gate logs, the
negative control, register coverage).
**GATES CLOSED:** none — G5 is a per-commit reading, not a programme gate.
**GATES OPEN:** G1/G4/G5 advanced (G5 PASS at `6ab6d477`); G6/G7/G8/G9/G10 open; CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 and 2 are owner authority; rank 3's two largest instances remain BLOCKED on
human merges (media `#20`, farm `#14`); ranks 4–7 are claimed by open heads; `#884` sits outside the
composition and needs a human decision.
**NEXT PULSE:** read this head's CI. If it is green, the next eligible move is the same treatment for
the **Media OS** queue, whose tip `#28` is green but whose composition has never been measured as a
whole — then re-compose this branch onto whatever `main` has become, because a composition is only
current at the instant it is measured.
**AUTHORITY REQUIRED:** human merges (Arkadia `#863`–`#891`, media `#20`–`#28`, farm `#14`–`#24`);
ratification of CONTRACT-01/02; the entitlement-source and machine-identity decisions; any deployment
or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with a live control). Not merged,
not deployed, not accepted.
