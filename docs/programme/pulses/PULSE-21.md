# Pulse 21 — 2026-12-28 — Both product adapters read an error path the platform stopped serving

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 21
**Sandbox:** fresh automation session; all three canonical repositories re-read from GitHub before any
work, no pre-cloned state inherited
**Deliverable:** Media OS and Farm OS (Deliverables 2 and 3) — cross-product integration
**Directive section J report:** section 12 below

This record is append-only. It does not edit `ARK-ECOSYSTEM-001-REGISTER.md`, for the reason in
section 11 — the same reason pulses 16 to 20 gave.

---

## 1. Re-verification of pulse 20, before any work

| Pulse 20 claim | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `bbf6e67a` | `git rev-parse origin/main` | **confirmed** `bbf6e67a480377734d691d0b437d393d975c590b`; unchanged since pulse 20's base |
| 12 open programme drafts | `gh pr list` on all three repositories | **13** — Arkadia 4 (`#828`–`#831`), church-media-os 5 (`#12`–`#16`), rhema-farm-os 4 (`#7`, `#11`–`#13`). Pulse 20's count excluded its own `#831` |
| Both adapters read the pre-envelope error shape | read `client.ts` on `#13`'s head `512dda42` and `#14`'s head `b822222` | **confirmed, both**; section 3 |
| The oracle measures them non-conformant | ran it, section 6 | **confirmed** — `ERROR_ENVELOPE_PATH_UNRESOLVED`, exit 1 |
| `#831`'s red `persistence-contract` is not that branch's | `pytest tests/test_platform_idempotency.py` on `main` | **confirmed** — 3 failed / 9 passed / 1 skipped on `bbf6e67a` itself; `#830` repairs those three nodes |

Nothing in pulse 20's record was contradicted.

**A queue count that keeps drifting, and why.** Pulse 16 counted 11 open Arkadia pull requests, pulse
17 counted 12, pulse 20 counted 12, this pulse counts 4 in Arkadia and 13 across the three
repositories. These are not corrections of each other: each pulse opens a draft and counts the queue
before or after its own row. The only load-bearing fact is the disposition — **nothing has merged since
pulse 16** (`#827`, 2026-12-27), so every implementation slice named below is still unmerged.

---

## 2. Move selection

Directive section F ranking, applied to the blockers as measured rather than as summarised.

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | CONTRACT-01/02 unratified; entitlement source, machine identity, rate-limit policy unselected | **No** — owner decision |
| 2 | 13 open drafts, nothing merged since `#827` | **No** — merge execution is human-only; a fourteenth lane is forbidden |
| 3 | **Both product adapters read a path the platform stopped serving** | **Yes** — one function per product, a measured defect, and the oracle to confirm it |
| 4 | G6 live half (authorised identity + deployment access) | **No** — human/environment |
| 5 | G7 per-domain workflow acceptance (authorised test identities, real database) | **No** — human/environment |
| 6 | Universal entity projections (project / task / approval) | Yes, but needs a design decision CONTRACT-02 does not answer |
| 7 | Postgres DDL parity, webhook inventory drift, self-satisfying verdict step, asymmetric `push` filter | Yes — independent of every human decision |

Rank 3 was selected. It is pulse 20's own recommendation, it repairs the products rather than adding a
thirteenth Arkadia lane, and it consumes the oracle pulse 20 built. Rank 7 is the next move (section
10).

The reason this outranks product-domain work: the adapters currently report a **clean integration while
reading a path the platform no longer emits**. That is an absence that reads as a pass, in the one
surface the directive requires to prove authenticated, authorised, audited cross-product
communication.

---

## 3. The defect, measured

CONTRACT-02 section 6 fixes exactly one failure body, and the platform serves it from
`solspire/platform_contract.py::error_body`:

```python
{"error": {"code": "...", "message": "...", "request_id": "..."}}
```

Both adapters read `body.detail.code` **first**, which is the pre-envelope FastAPI shape:

| Repository | File | Pre-repair read order |
| --- | --- | --- |
| `rhema-farm-os` `#13` @ `512dda42` | `src/lib/integration/arkadia/client.ts` | `detail.code` → `detail` (string) → `code` |
| `church-media-os` `#14` @ `b822222` | `src/lib/integration/arkadia/client.ts` | `detail.code` → `detail` (string) → `code` |

Consequence, not cosmetic: the platform's machine codes (`workspace_forbidden`,
`idempotency_key_conflict`, `subject_unresolved`, `NOT_FOUND`, …) were dropped on every failure, so
`platform_code` fell back to `null` and the adapter kept only its own status-derived classification.
The adapter's own tests could not catch it because they mocked `{detail: {code}}` — each side asserted
against its own restatement of the contract, which is exactly the gap pulse 20 named.

---

## 4. The repair

One change per product, identical in shape: consult the contract path first, then the legacy shapes.

```ts
function readErrorEnvelope(body: unknown): string | null {
  if (!body || typeof body !== "object") return null;
  const error = (body as { error?: unknown }).error;          // CONTRACT-02 §6
  if (error && typeof error === "object") {
    const code = (error as { code?: unknown }).code;
    if (typeof code === "string") return code;
  }
  const detail = (body as { detail?: unknown }).detail;       // pre-envelope deployments
  ...
}
```

The legacy reads are **kept, after** the contract path. A product may call a deployment that predates
the envelope (Arkadia's deployed revision can lag `main`), so dropping them would trade one
compatibility defect for another; ordering them second means a legacy body cannot mask a compliant
one. `platform_code` is metadata only — it never upgrades or downgrades the status-derived failure, so
this cannot turn *unavailable* into an empty success.

Test changes in both products: the fixtures now serve the envelope the platform actually emits, and
three properties are pinned — the contract path supplies the code, it wins when a legacy `detail` is
also present, and a pre-envelope body is still readable.

| Repository | Branch | Before | After |
| --- | --- | --- | --- |
| `rhema-farm-os` | `feat/farmos-arkadia-readonly-integration-adapter` (PR `#13`) | `512dda42` | **`109a8132`** |
| `church-media-os` | `feat/arkadia-readonly-integration-adapter` (PR `#14`) | `b822222` | **`3f74ea7c`** |

Both pushed to the **existing** pull-request branches. No new branch, no second adapter lane, no
product's `adapter_state` changed.

---

## 5. Tests, with live negative controls

**Farm OS** — `node --import tsx --test` (the repository's own `test:unit` runner):

| Measurement | Result |
| --- | --- |
| `tests/unit/arkadia-platform-client.test.ts` at `512dda42` | **14 tests, 14 passed** |
| same file after the repair | **18 tests, 18 passed** (+4 = the new nodes) |
| `npm run test:unit` at `512dda42` | 118 nodes, **115 passed / 3 failed** |
| `npm run test:unit` after the repair | 122 nodes, **119 passed / 3 failed** |
| negative control: the contract-path read removed from the real `client.ts` | **4 failed / 14 passed** — the served-envelope test, the status matrix, the contract-path test and the precedence test |
| control restored byte-identically (`sha256 a42dd8de5010…`) | **18 passed** |

The 3 failures are `tests/unit/aquaculture-{feeding,holdings,visibility}.test.ts`, unchanged in count
and identity on both trees: they need a generated `@prisma/client`, which this sandbox does not have.
They are not attributable to this change and were not repaired.

**Media OS** — `vitest run` (the repository's own runner):

| Measurement | Result |
| --- | --- |
| `tests/unit/arkadia-platform-client.test.ts` at `b822222` | **25 tests, 25 passed** |
| same file after the repair | **28 tests, 28 passed** (+3) |
| `vitest run tests/unit` at `b822222` | **52 passed** |
| `vitest run tests/unit` after the repair | **55 passed** |
| negative control: the contract-path read removed from the real `client.ts` | **10 failed / 18 passed** |
| control restored byte-identically (`sha256 2de5608d3d62…`) | **28 passed** |

The control fails more nodes in Media OS than in Farm OS because that file's status matrix is driven by
the same envelope mock, so every case that asserts `platform_code` collapses with the source reverted.
That is the intended discrimination, not a broader regression: with the fix in place all 28 pass.

---

## 6. The oracle, before and after

`solspire/platform_adapter_conformance.py` (pulse 20, PR `#831`) judges a manifest's declared
dependencies against the platform as it actually is. Run from a detached worktree at `#831`'s head, so
the oracle itself is pulse 20's, unmodified:

```
$ python scripts/arkadia_adapter_conformance.py
…/church-media-os.json: NON-CONFORMANT
  ERROR_ENVELOPE_PATH_UNRESOLVED: reads the failure code at ['detail', 'code'], which does not
  resolve in the platform's error envelope {"error": {"code": "PROBE", …}}
…/rhema-farm-os.json: NON-CONFORMANT
  ERROR_ENVELOPE_PATH_UNRESOLVED: …
EXIT=1
```

With both manifests regenerated from the repaired source (`error_envelope_path` → `["error","code"]`,
`product_commit` → the new heads, `derived_at` → 2026-12-28; nothing else changed):

```
$ python scripts/arkadia_adapter_conformance.py \
    --manifest /tmp/manifests/church-media-os.json --manifest /tmp/manifests/rhema-farm-os.json
/tmp/manifests/church-media-os.json: CONFORMANT
/tmp/manifests/rhema-farm-os.json: CONFORMANT
EXIT=0
```

**What each half proves, stated separately.** The oracle proves the *declaration* agrees with the
platform; it is static and never reads the product's source, so it cannot prove the adapter reads what
it declares. The product test suites and their negative controls are what prove the code. Neither
substitutes for the other, and this pulse claims both only because both were measured.

---

## 7. CI on the exact heads

| Repository | Head | Result |
| --- | --- | --- |
| `rhema-farm-os` | `109a8132` | `validate` **success**, `validate-and-test` **success**, `Vercel Preview Comments` success — **3/3** |
| `church-media-os` | `3f74ea7c` | `validate` **success**; `Vercel Preview Comments` success; `Typecheck, lint, tests, build` **failure on attempts 1 and 2, success on attempt 3** — see below |

**The Media OS red was a pre-existing ~5% flake, and it is already repaired on an unmerged branch.**
Measured, not assumed:

| Measurement | Result |
| --- | --- |
| `vitest run tests/unit/firebase-session.test.ts`, 40 consecutive runs, repaired head | **2 failures / 40** |
| the same 40 runs with both changed files reverted to `b822222` | **2 failures / 40** |
| the same file in CI on `b822222` (the parent of this change) | `success` — one run, so it proves only that the flake did not fire there |
| CI attempts 1 and 2 on `3f74ea7c` | both failed on the **same node** |
| CI attempt 3 on `3f74ea7c`, unchanged source | **all three checks success** |

The mechanism is in the test, not in the adapter: `cookie.slice(0, -1) + "b"` flips the last base64url
character of a 32-byte HMAC, whose final two bits are unused, so the decoded signature can be
byte-identical and the tampered cookie is legitimately accepted. PR **`#12`**
(`feat/mediaos-review-approval-domain`, open, unmerged) already carries the repair, with a comment
naming the same 1-in-20 rate, and it tampers with the payload and a significant signature byte
instead. This pulse did **not** duplicate that edit: two open pull requests editing the same assertion
is the composition hazard this programme has recorded four times.

Consequence: G5 for `#14` is **PASS on `3f74ea7c`**, with the flake recorded rather than smoothed
over — the check went red twice and green once on byte-identical source. The green attempt is not a
repair and must not be read as one; the repair is `#12`.

---

## 8. Gates

| Gate | Movement |
| --- | --- |
| G1 Architecture | none — the adapters' shape is unchanged; one read order corrected |
| G2 Implementation | **advanced**: both adapters now read the one error body the platform serves |
| G3 Security | **advanced**: a platform refusal now carries its machine code to the product, so a policy denial is no longer indistinguishable from a generic status |
| G4 Testing | **advanced**: +4 and +3 nodes, three new properties per product, two live negative controls against the real source |
| G5 CI | **green on both heads** — Farm OS 3/3 on `109a8132`; Media OS 3/3 on `3f74ea7c` at attempt 3, after attempts 1 and 2 went red on a measured pre-existing flake (section 7) |
| G6 Integration | **partially advanced, still `BLOCKED`**: the static half is now conformant for both products; the live half needs an authorised identity and deployment access |
| G7 Operational acceptance | none — needs authorised test identities on a real database |
| G8 Documentation | none — the adapter runbook is still owed |
| G9 Human acceptance | **OPEN** |
| G10 Commissioning | **OPEN** |

**Nothing is `DELIVERED`.** No merge occurred; both pull requests remain drafts. The programme state
vocabulary is unchanged: these adapters are `IMPLEMENTED` and `TESTED` on unmerged branches, and the
contracts that authorise them are still unratified.

---

## 9. Blockers, re-ranked

1. **GOVERNANCE (human).** CONTRACT-01/02 remain unratified. Every acceptance claim for Deliverables
   1–3 is gated on this. Unchanged.
2. **HUMAN DISPOSITION OF THE QUEUE.** 13 open drafts across three repositories; nothing merged since
   `#827`. `#828`/`#829` are a stack. This is now the programme's dominant cost and it grows with every
   pulse that cannot merge.
3. **PRODUCT-SIDE CONFORMANCE — CLOSED IN THE TREE, open until merged.** Both adapters read
   `error.code`; the oracle reports both manifests conformant once `#831`'s fixtures are regenerated
   (owed, section 11).
4. **G6 LIVE HALF (human/environment).** Needs an authorised identity and deployment access.
5. **G7 PER-DOMAIN WORKFLOW ACCEPTANCE.** Needs authorised test identities on a real database.
6. **MISSING UNIVERSAL CAPABILITY.** Platform-owned project / task / approval projections — a design
   decision CONTRACT-02 does not answer.
7. **MACHINE IDENTITY + ENTITLEMENT SOURCE.** CONTRACT-02 section 4.2 selects no machine credential.
8. **SEPARATE TECHNICAL DEFECTS.** The Postgres DDL parity failure, the webhook inventory drift, the
   workflow that decides its own verdict, `provider-routing`'s asymmetric `push` filter.
9. **ENVIRONMENT (human).** Media OS Vercel Preview has no `DATABASE_URL`; a `Vercel` check on a Media
   OS pull request is pre-existing.
10. **TEST-SIDE FLAKE (measured).** `tests/unit/firebase-session.test.ts > rejects a modified cookie`
    fails ~5% of runs on every Media OS tree; the repair exists on unmerged `#12`.

---

## 10. Next eligible bounded move

**Pulse 22 — the SQLite→PostgreSQL DDL parity defect in `tests/test_durable_substrate.py`.** Directive
section F rank 3, independent of every human decision, and re-measured on `main` at this pulse rather
than cited:

```
$ python -m pytest tests/test_durable_substrate.py -q
FAILED tests/test_durable_substrate.py::test_leading_comments_are_preserved_for_postgres_ddl
1 failed, 42 passed in 0.18s
```

`to_postgres_ddl` leaves `id INTEGER PRIMARY KEY` where PostgreSQL needs `BIGSERIAL PRIMARY KEY`. It is
a **migration-parity** defect: the translated DDL is what a product deployment would execute, so a
wrong translation is a data-layer risk, not a test cosmetic. Pulse 19 recorded it and deliberately did
not bundle it; it is still open and still unowned.

**What must not happen:** a second adapter pull request on either product; any edit to the
`firebase-session` tamper test (owned by `#12`); any change to `adapter_state` without a live
conformance run; any weakening of a conformance check to make a product pass.

---

## 11. Register pointers and manifest regeneration — owed, not applied

`ARK-ECOSYSTEM-001-REGISTER.md` is edited by three open drafts (`#828` repoints sections 0/5/10,
`#829` adds 5.6 and a section 10 row, `#830` names its own pointers). This pulse does not become a
fourth editor. The debt, so whoever lands the stack applies it mechanically:

- **§0.0** — one line: "Pulse 21 repaired both product adapters' error-envelope read; both are
  measured conformant by `scripts/arkadia_adapter_conformance.py` once `#831`'s fixtures are
  regenerated."
- **§2 Deliverables 2 and 3, "Integration adapter"** — change `NON-CONFORMANT on the error envelope`
  to "reads `error.code`; manifest regeneration owed on `#831`".
- **§5 index** — a row for pulse 21.
- **§9 queue** — the 13-draft inventory in section 9.

**Manifest regeneration, owed on `#831`.** Two fields change per fixture, nothing else:

```diff
-  "error_envelope_path": ["detail", "code"],
+  "error_envelope_path": ["error", "code"],
-  "product_commit": "512dda42…",   (rhema-farm-os)   /  "b822222…"  (church-media-os)
+  "product_commit": "109a8132edc0a4bb02f054f2c8baf77cb802bd10"  /  "3f74ea7c5a198b0eb4f4f29d8c447ac7b2f0b2e6"
```

It is owed rather than applied because `#831` **adds** `tests/fixtures/adapter_conformance/*.json` and
this pulse would add the same paths with different content — an add/add conflict against the very
oracle that produced the measurement. Applying it on `#831`'s branch would instead make that branch's
record (which states both adapters are non-conformant) disagree with its own fixtures. Neither edit is
safe while both are unmerged; the human disposition of the queue resolves it.

---

## 12. Directive section J report

```
PROGRAMME: Arkadia Ecosystem Integration Programme
PULSE:     21
SANDBOX:   fresh session; three canonical repositories re-read from GitHub, no state inherited
DELIVERABLE: Media OS and Farm OS (Deliverables 2 and 3) — cross-product integration
REPOSITORY: Arkadia-Oversoul-Prism/church-media-os, Arkadia-Oversoul-Prism/rhema-farm-os
BASE SHA:  Arkadia main bbf6e67a480377734d691d0b437d393d975c590b
           church-media-os #14 b822222 (main f53fe438)
           rhema-farm-os  #13 512dda42 (main 241ae03c)
FINAL SHA: church-media-os 3f74ea7c5a198b0eb4f4f29d8c447ac7b2f0b2e6
           rhema-farm-os  109a8132edc0a4bb02f054f2c8baf77cb802bd10
           Arkadia: the commit carrying this file on prog/pulse-21-adapter-envelope-read-01
BOUNDED MOVE: repair the error-envelope read in the two open adapter pull requests so both
              read the one failure body CONTRACT-02 section 6 fixes, and confirm with the
              platform's own conformance oracle
IMPLEMENTATION: church-media-os and rhema-farm-os src/lib/integration/arkadia/client.ts
              readErrorEnvelope() consult `error.code` before the legacy `detail` shapes;
              the two client test files serve the envelope the platform emits and pin
              contract-path-read, contract-path-precedence and pre-envelope-compatibility.
              No production route, model, migration or permission changed.
TESTS:        Farm OS adapter file 14 -> 18 nodes (18 passed); unit suite 118 -> 122 nodes,
                115P/3F -> 119P/3F, the 3 aquaculture failures unchanged on both trees
              Media OS adapter file 25 -> 28 nodes (28 passed); unit suite 52 -> 55 passed
              negative controls: Farm 4/18 fail with the read removed, Media 10/28 fail;
                both sources restored byte-identically and re-verified
              oracle: exit 1 with 2 NON-CONFORMANT (ERROR_ENVELOPE_PATH_UNRESOLVED) before;
                exit 0 with 2 CONFORMANT after the manifests are regenerated
CI:           rhema-farm-os 109a8132 — validate, validate-and-test, Vercel Preview: 3/3 success
              church-media-os 3f74ea7c — 3/3 success at attempt 3; attempts 1 and 2 failed on
                tests/unit/firebase-session.test.ts > rejects a modified cookie, a pre-existing
                ~5% flake (2/40 on this head, 2/40 on its parent), repaired on unmerged #12.
                G5 for #14 is PASS, with the flake recorded: the green attempt is not a repair.
PR:           existing #13 (rhema-farm-os) and #14 (church-media-os) updated; no new product
              branch. This record is a new Arkadia draft.
EVIDENCE:     this file; the two commits; the two negative-control transcripts; the oracle
              before/after transcripts; the 40-run flake measurements on both trees
GATES CLOSED: none at programme level; blocker 3 closed in the tree pending merge and the
              owed manifest regeneration
GATES OPEN:   G1 (projections), G2 (governed writes), G3 (machine identity, rate limiting,
              pen test), G6 (live half), G7, G8, G9, G10
BLOCKERS:     contract ratification; 13 open drafts and nothing merged since #827; live G6
              needs an authorised identity and deployment access; G7; platform projections;
              machine identity and entitlement source; four separate technical defects;
              Media OS Vercel Preview; the measured firebase-session flake
NEXT PULSE:   the SQLite-to-PostgreSQL DDL parity defect (to_postgres_ddl must emit
              BIGSERIAL PRIMARY KEY), measured failing on main at this pulse
AUTHORITY REQUIRED: merge of #828/#829/#830/#831 and of the two adapter pull requests;
              disposition of the Media OS and Farm OS stacks (#12 before #14 resolves the
              measured flake); CONTRACT-01/02 ratification and the section 15 approvals;
              entitlement-source, machine-credential and rate-limit decisions; any change
              to a product's adapter_state; every deployment, production data access and
              commissioning act
STATUS:       COMPLETE for the bounded move. The programme is not complete and nothing is
              DELIVERED or ACCEPTED.
```
