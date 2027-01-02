# Pulse 116 — the integration adapter invented a workspace type the platform never sent

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 116
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — directive §D.2 / §E read-only integration adapter
**Directive §J report:** section 6

---

## 1. Pulse-start re-verification (nothing inherited)

Read from GitHub, not from a previous checkpoint:

| Repository | `main` (live, `git ls-remote`) | Open PRs (`pulls?state=open`) |
| --- | --- | --- |
| `Arkadia-Oversoul-Prism/Arkadia` | `c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` | **14** (#924, #926–#938) |
| `Arkadia-Oversoul-Prism/church-media-os` | `93acb10fec9466e01aef5335882129c1b4e31717` | **2** (#30, #31) |
| `Arkadia-Oversoul-Prism/rhema-farm-os` | `8c6c6ac8bdc12fde404cd7c346ca11f01934f3ef` | **3** (#28, #29, #30) |

Two inherited claims were checked rather than assumed:

- **Arkadia `main` still does not import.** Re-measured this pulse with the compiler, not by reading
  prose: `python -m py_compile solspire/platform_workspace_router.py` →
  `SyntaxError: expected 'except' or 'finally' block` at line 1554. `api/main.py:329` imports that
  router, so the application cannot boot. Introduced by `059d01af` (PR #917).
- **The register on `main` is seventeen pulses behind.** Its last section is §19 (measured by pulse
  98); pulses 99–115 each appended on their own branch, and none of those branches has merged. This
  section is appended at end-of-file under a number no open head claims, so it composes by union.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security — F-2 dev-mode token verification; anonymous key-write handlers | **No.** Authorization-model change, reserved to the owner. |
| 2 | CONTRACT-01/02 ratification; branch protection / required checks | No — owner authority. |
| 3 | Broken pipelines — Arkadia import, Farm `main`, Media migrations | **No.** Every repair exists and is green (#933, #28/#29, #30); human merges. |
| 4 | Missing universal capabilities (`EVENT`, `PERSON`) | No — carried by #933 itself. |
| 5 | Integration contracts — §E proof | **Partly.** Farm proven by execution (pulse 105); the deployed leg needs deployment authority. |
| 6 | Incomplete product workflows — Media domains, Farm domains | No — #30 and #29 claim them. |

Pulses 106–115 were documentation-and-evidence pulses because every ranked item was claimed or
human-blocked. That is a real condition, not a licence to write another document: **this pulse took
the one rank-5 item nothing claimed — the correctness of the product-side adapter itself — and
repaired it with code, on the only repository whose `main` is green and importable.**

## 3. The bounded move

**Prove, by execution, that the Media OS adapter grants integration eligibility only from a
workspace type the platform actually declared — and repair it where it does not.**

### 3.1 The defect, measured before any change

`src/lib/integration/arkadia/client.ts` read a workspace's type as:

```ts
workspace_type: item.workspace_type === "PERSONAL" ? "PERSONAL" : "ORGANISATION",
```

Anything not `PERSONAL` — including an **absent** field and a value neither side has agreed to —
became `ORGANISATION`, the only branch that carries an installation. `discovery.ts` then issued a
product-installation read for that workspace and could report `integrated: true`; the fall-through
branch relabelled every remaining workspace `PERSONAL`, stating a type the platform never sent.

The display layer already refused this input (`panel.ts` reads the type strictly and drops a
workspace whose type is not one of the two agreed values; `tests/unit/arkadia-integration-panel.test.ts`
feeds it `"TEAM"` for exactly that reason). The transport layer disagreed with it — and the panel's
strictness hid the disagreement from the UI while the `integrated` flag and the payload stayed wrong
for any other consumer.

The defect was reproduced **by execution** before the repair, with a new guard node driving the real
adapter over a real HTTP server (this suite never replaces `fetch`):

```
× Arkadia discovery > never promotes a workspace whose type the platform did not declare
  AssertionError: expected true to be false
  ❯ tests/unit/arkadia-platform-client.test.ts:452  expect(byId["ws-undeclared"].integrated).toBe(false)
  Tests  1 failed | 29 passed (30)
```

### 3.2 The repair

- `client.ts` — `ArkadiaWorkspaceType = "PERSONAL" | "ORGANISATION" | "UNKNOWN"` with a strict
  `asWorkspaceType()` reader; a declared value is carried through, anything else is `UNKNOWN`.
- `discovery.ts` — only `ORGANISATION` reaches the installation read (unchanged, and now the only
  typed path); the remaining branch carries the parsed type instead of hardcoding `PERSONAL`.
- The rule applied is the module's own docstring and CONTRACT-02 §9: *a product must not widen
  access on a partial predicate.*

Three files, `+85 / −5`. No schema change, no `src/lib/domain/**` change, so it is independent of
both open Media heads and is not stacked on either.

## 4. Verification

| Check | Result |
| --- | --- |
| Guard node, source reverted, guard kept (**live negative control**) | **1 failed / 29 passed** — then restored byte-identically |
| Guard node after the repair | **30 passed (30)** |
| `npx vitest run tests/unit` | **9 files, 101 passed** |
| `npx tsc --noEmit` | **exit 0** |
| `npx eslint <3 changed files>` | **exit 0** |
| `tests/integration`, head | 84 failed / 8 passed / 4 skipped |
| `tests/integration`, unmodified base (`git checkout main -- .`) | **identical** 84 failed / 8 passed / 4 skipped |
| Media OS CI at `f587aac` (`Typecheck, lint, tests, build`) | **197 passed** — the same integration suite, in an environment that has a database |
| Media OS CI at `f587aac`, all checks | **3/3 `completed/success`** |

The integration suite needs a PostgreSQL database this sandbox does not have. It was measured on
both trees so the number is attributed to the environment rather than to the change — and stated as
a limit, never as a pass.

## 5. What this does not do

- **No gate is closed.** G5 for the new Media head is read after the push; a green adapter unit
  suite is not an acceptance.
- **No acceptance, no deployment, no merge.** G7 (authorised operational acceptance with
  representative data) and G10 (commissioning) remain open for all three deliverables.
- **Arkadia `main` is untouched and still does not import.** This pulse could not work there: any
  branch from that base inherits the `SyntaxError`, and the repair is #933.
- **A contract decision is left to the owner:** if the platform ever declares a third workspace
  type, the adapter now reports `UNKNOWN` and withholds integration eligibility. That is the
  fail-closed direction, but naming a third type is a contract act, not an adapter act.

## 6. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 116
**SANDBOX:** fresh session; all three repositories' `main` and open queues re-read from GitHub first
**DELIVERABLE:** Media OS (Deliverable 2) — §D.2 / §E read-only integration adapter
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (the change); `Arkadia-Oversoul-Prism/Arkadia`
(this record)
**BASE SHA:** `93acb10fec9466e01aef5335882129c1b4e31717` (Media OS `main`);
`c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` (Arkadia `main`)
**FINAL SHA:** `f587aaca548026c7406fecab242ad621a60306db` (Media OS branch
`fix/mediaos-workspace-type-fail-open-01`)
**BOUNDED MOVE:** prove by execution that the Media OS adapter derives integration eligibility only
from a workspace type the platform declared, and repair the fail-open inference that let an absent or
unagreed type reach the installation read.
**IMPLEMENTATION:** `src/lib/integration/arkadia/client.ts` (strict `asWorkspaceType`, widened
`ArkadiaWorkspaceType`); `src/lib/integration/arkadia/discovery.ts` (parsed type carried through,
never relabelled `PERSONAL`); `tests/unit/arkadia-platform-client.test.ts` (+1 node, 3 assertions and
a declared-`PERSONAL` control; 29 → 30 collected).
**TESTS:** §4. Unit 101 passed, typecheck 0, lint 0, live negative control 1F/29P → 30P;
integration suite environmental on both trees.
**CI (read after the push, not assumed):** Media OS `f587aac` — **3/3 check-runs
`completed/success`** (`Typecheck, lint, tests, build`; `validate`; `Vercel Preview Comments`), and
the job log reads **`20 passed` test files / `197 passed` tests**, so the full suite executed rather
than merely concluding green — including the integration suite this sandbox could not run. Arkadia
`97cb341f` — **8/8 check-runs `completed/success`**, including `register-integrity` and
`Full-history secret scan`. The Vercel **commit status** on the Media head is `fail`, and it fails on
#30 and #31 too while `main` `93acb10f` — the commit #20 produced — is Vercel-`success`: pre-existing,
measuring the preview environment rather than the branch, which is why `mergeStateStatus` reads
`UNSTABLE` while every check-run is green. A green check is still not an acceptance.
**PR:** `church-media-os` **#32** — draft, base `main`, not stacked.
**EVIDENCE:** `docs/control-plane/evidence/prog-pulse-116-mediaos-workspace-type-01/`
(`negative-control-source-reverted.txt`, `after-repair.txt`, `unit-suite.txt`, `typecheck.txt`,
`eslint.txt`, `integration-no-database.txt`, `integration-base-control.txt`).
**GATES CLOSED:** none.
**GATES OPEN:** G5 (new Media head), G6 deployed leg, G7, G8, G9, G10; CONTRACT-01/02 unratified.
**BLOCKERS:** Arkadia `main` does not import — **#933 is the landable unit** (24/24 success,
`CLEAN`/`MERGEABLE`); Media #30/#31 and Farm #28/#29/#30 await human merges; `main` carries no
required checks, which is why #917 merged with 13 red checks; the deployed leg needs deployment
authority; the F-2 authorization decision and CONTRACT-01/02 ratification are the owner's.
**NEXT PULSE:** once a human merges **#933**, execute the post-merge baseline that pulses 113–115
wired and could not run (the queue's remaining heads re-measured **at their own heads**, not
repaired); if #933 is still unmerged, take the same class of unclaimed product-side correctness work
in Farm OS's adapter, which is the only other adapter with a green head to build on.
**AUTHORITY REQUIRED:** merges (human-only under GOV-03/GOV-04); required checks and branch
protection for `main`; CONTRACT-01/02 ratification; deployment authority; the F-2 decision.
**STATUS:** COMPLETE for the bounded move; no gate closed, nothing merged, nothing deployed.
