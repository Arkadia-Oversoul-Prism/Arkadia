# Pulse 119 — the landing unit was never adversarially verified

**Programme:** Arkadia Ecosystem Integration Programme
**Sandbox:** fresh session, isolated clone at `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e`
**Deliverable:** Arkadia One (universal foundation) — gate closure, not new capability
**Status:** PARTIAL — the bounded move is complete and recorded; the blocker it describes is
BLOCKED on human merge authority, and nothing in this pulse claims a merge, a deployment or an
acceptance.

---

## 1. Basis of this pulse

The directive requires reconstruction before implementation, so every claim below is a measurement
taken in this sandbox, not a restatement of a prior pulse.

| Observation | Value |
| --- | --- |
| `origin/main` at pulse start | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` |
| Local worktree | clean, identical to `origin/main` |
| Open PRs on Arkadia | 17 |
| `packages` installed | `pip install -r requirements.txt` succeeded |

The canonical register (`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`) and the pulse records
`PULSE-81` … `PULSE-105` were read first. The register's last own-measured section is §19 (pulse 98);
pulses 99–118 are recorded in PR bodies and pulse files rather than in a register section, which is
the staleness PR #940 addresses and is not re-litigated here.

## 2. The blocker, re-established from the tree

`main` does not import.

```
$ python -c 'import api.main'
  File ".../solspire/platform_workspace_router.py", line 1554
    @router.post("/organisation-workspaces/{workspace_id}/assets/{asset_id}/maintenance")
SyntaxError: expected 'except' or 'finally' block
```

`record_event` opens `try:` and is followed immediately by the next route decorator. Artifact 01
also records a control worth keeping: **`api/main.py` itself compiles**. A guard that compiles only
the boot file sees nothing; what makes the defect decidable is the boot guard's domain being
*every tracked `.py` file*.

This is why Arkadia One is 0 % testable on `main` and why no verified new capability can be built
on a branch cut from it. Under directive §F this is rank 3 (broken build pipeline), and it is the
highest-ranked blocker whose dependency — a repair — is satisfied.

## 3. The repair is NOT the open question. Completeness is.

Four heads address this defect and they are not equivalent. The programme had recorded that they
differ, but had never recorded *what a partial repair leaves broken*. Artifact 02 measures it by
applying each source shape to a detached worktree at `main`, probing **both** importability and
`app.openapi()`, and reverting:

| Shape | `import api.main` | `app.openapi()` |
| --- | --- | --- |
| A — `except` clause only (PR #927 scope) | **OK** | **FAILED → `PydanticUserError`** |
| B — `except` + `CreateEventBody` + `_events()` (PR #928 scope) | OK | **OK, 386 paths** |

The merge discarded three things, not one: the `except`, the request model, and the store accessor.
Shape A produces a tree that boots and then cannot describe itself — `/openapi.json`, `/docs` and
every schema derivation raise. **An import-only repair is therefore not a landing candidate.**

PR #927 already records this in its own evidence
(`docs/engineering/diagnostics/AO-INTEGRITY-01/R01/evidence/openapi-probe.txt` reads
`openapi: FAILS -> PydanticUserError`), so it is a *declared* import-only stage rather than a
competing complete repair. Recorded here because the distinction is what selects the landing unit,
and because a future pulse reading the queue must not treat "restores import" as "repairs the boot".

## 4. Independent verification of the landing unit (PR #933)

Pulse 118 measured the landing path. This pulse verified the survivor adversarially rather than
inheriting that conclusion. Artifact 03:

| Property | Result |
| --- | --- |
| Ancestry | `main` is an ancestor of `1b04b5a6`, **0 commits behind** |
| `import api.main` | OK |
| `app.openapi()` | **392 paths** |
| EVENT route | `/api/platform/v1/organisation-workspaces/{workspace_id}/events` present, `post` **and** `get` |
| Foundation acceptance + boot boundary | **139 passed** |
| Boundary inventory, determinism, workspace router, event entity | **46 passed** |
| Register structure guard | **18 passed** |
| CI on `1b04b5a6` | **24 success / 1 failure** — the failure is `provider-routing` |

The single red is a **bootstrap refusal, not a defect**: the gate derives its baseline from
`BASE_SHA`, which is an unimportable `main`, so a repaired module's nodes resurface as
"newly failing". PR #941 implements the `INCONCLUSIVE` rule and is red on the same check for the
same reason. Treating `INCONCLUSIVE` as a pass would weaken a gate to manufacture green, so this
pulse does not do it and does not claim `provider-routing` is green.

## 5. The finding this pulse adds: the queue does not compose

Every pulse appends a section to the register, so the register is the only path all heads touch —
and it is where the landing breaks. Artifact 04 measures the **whole queue**, which no earlier pulse
had done:

* **§20 is claimed by three heads** — #931, #933, #934.
* **§41 is claimed by two heads** — #933, #942.
* #942 and #934 each report `mergeable=true / state=clean` against `main`.
* Composing the landing unit with **either** one produces a **textual conflict** on
  `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`.

`mergeable=clean` is a statement about one head against `main`. It is not a statement about the
queue. This is the class pulse 64 recorded — appends at end-of-file conflict pairwise while every
head looks clean — recurring on the same path.

Two consequences, stated as constraints rather than as a merge:

1. **Landing order is load-bearing.** The landing unit must land first; every register-appending
   sibling must then be rebased onto the new `main` before it can be judged. Landing a sibling first
   does not avoid the collision, it relocates it.
2. **The §41 collision is measured, not asserted** (artifact 05). #933's §41 names pulse 117 and
   #942's names pulse 118. Because a textual merge is impossible, the two appends were composed the
   way both heads author them — as an end-of-file union — on a detached worktree at `1b04b5a6`. The
   result carries **two** `## 41.` headings and the existing guard
   (`tests/test_programme_register_structure.py::test_no_new_duplicate_heading_identifiers`, with
   `KNOWN_DUPLICATE_HEADINGS = {"0.4": 2, "7": 2, "8": 2}`) reddens on both duplicate-heading
   nodes, while the same guard reads **18 passed** on the landing unit alone. That guard is executed
   by `.github/workflows/programme-register-integrity.yml`, whose filter selects
   `docs/programme/**`, so the collision is decidable rather than silent. No new guard was needed,
   so none was written.

   A first attempt at this control was **mis-designed and is recorded as such**: it rewrote §42 to
   §41 in the working tree and the guard stayed green, because no §41 exists on `main`'s register —
   the number only becomes a duplicate once #933 is in the tree. A control must be run against the
   tree that carries the collision.

## 6. Why this pulse did not open another repair

A twentieth repair PR would repeat the pattern pulse 118 already named. The defect that blocks the
programme is not a missing repair — it is that the repair cannot be landed by an agent. Under
GOV-03/GOV-04 all merge execution is human-only, so the correct output is the evidence a human needs
to land safely, plus a durable record. That is what this pulse produced.

## 7. Gates

**Closed by this pulse:** none. A verification is not an acceptance.

**Open, with the reason each remains open:**

| Gate | State | Reason |
| --- | --- | --- |
| G1 architecture | DESIGNED | Landing unit verified, not landed |
| G2 implementation | IMPLEMENTED on a branch | `main` cannot import |
| G3 security | — | Cannot be measured on an unimportable `main` |
| G4 testing | TESTED on the landing unit | 139 + 46 + 18 passed; not on `main` |
| G5 CI | 24/25 on `1b04b5a6` | `provider-routing` bootstrap refusal |
| G6 integration | — | Deployment leg unmeasured |
| G7 operational acceptance | — | No authorised identities exercised |
| G8 documentation | — | Deployment/recovery/permissions procedures not re-verified |
| G9 human acceptance | — | Owner has not accepted |
| G10 commissioning | — | Not authorised |

## 8. Blocker, next move, authority

**Blocker.** `main` cannot import; the complete repair exists only on branch heads and landing it is
a human act.

**Next eligible bounded move.** After the landing unit is merged and `main` imports: re-derive the
failing/error node set on the new `main` **before** any other PR is rebased, because every queued
PR's regression claim was measured against an unimportable baseline and none of those claims is
transferable.

**Authority required (human).**
1. Merge of the landing unit — GOV-03/GOV-04, human-only.
2. A decision on the four competing AO-INTEGRITY heads (#927, #928, #929, #933): close the three
   superseded by the landing unit rather than leaving them open as false candidates.
3. Ratification of CONTRACT-01/CONTRACT-02 — nothing can be `ACCEPTED` before it.
4. Branch protection / required checks for `main`, which this pulse again observes to be absent.

**Forbidden to agents.** Merge, deployment, production data mutation, credential rotation,
acceptance, commissioning.

## 9. CI observation on this pulse's own head

Recorded after the branch was pushed, at head `f8524cbd`, so that the two red checks are not
mistaken for regressions by a later pulse.

| Check | Result |
| --- | --- |
| `register-integrity` | **success** — the gate that judges this change executed and passed |
| `Full-history secret scan` | success |
| `provider-forensics` | success |
| `root-doc-deployment-host` | success |
| `beta-beta-02-hausa` | **success** |
| `beta-beta-01-english` | **failure** |
| `bundle-beta-evidence` | **failure** |
| `native-arkadia-golden-workflow` | skipped |

Both failures are the **live external N-ATLAS beta** jobs, not repository gates. The discriminator is
inside one run: `beta-02-hausa` returned `PASS` and `beta-01-english` returned `FAILED` **on the same
tree**. A diff that touches only `docs/programme/**` cannot make one language pass and another fail,
and `bundle-beta-evidence` fails only because it asserts both artefacts are `PASS`. Classified
**environmental / external-provider, not attributable to this change** — the class already recorded
for this workflow. This pulse does not claim those checks are green and does not weaken them.
