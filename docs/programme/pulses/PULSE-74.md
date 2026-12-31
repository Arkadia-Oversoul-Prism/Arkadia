# Pulse 74 — the Media stack's build gate was nondeterministic, and a flaky gate is worse than a red one

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 74
**Sandbox:** fresh session; all three canonical repositories re-read from GitHub before any work
**Deliverable:** Media OS (Deliverable 2) — §F rank 3, broken build pipeline
**Directive section J report:** section 9

---

## 1. Pulse-start re-verification

Nothing inherited was carried over. Every claim was re-read from GitHub.

| Claim inherited from pulse 73 | How re-measured | Result |
| --- | --- | --- |
| Arkadia `main` = `3716ef77`, 26 open drafts `#863`–`#888` | `commits/main`, `gh pr list --state open` | **`main` confirmed**, queue **advanced** to **27** drafts (`#863`–`#889`) — pulse 73's own `#889` is now in it |
| Media `main` = `df3dd60d`, 7 drafts + `#27` | `commits/main`, `gh pr list` | **confirmed** — 8 open drafts (`#20`–`#27`) |
| Farm `main` = `f8e10472`, 10 drafts | same | **confirmed** — 10 open drafts (`#14`–`#23`) |
| `#26` is red on `Typecheck, lint, tests, build` while `#20`–`#25` are green | `check-runs` at each exact head | **confirmed** — `#26` `eb494e07` **failure**, `#27` `9977ba78` **failure**, `#25` `1e78466a` `success` |
| Pulse 73: "the base head carries the identical failure, so it is not attributable" | read the failing log and diffed `#25`→`#26` | **misleading as written** — see §2 |

### The "not attributable" conclusion in pulse 73 was a category error

Pulse 73 compared `#26`'s failing run against `#26`'s own head and called the failure pre-existing. That
comparison cannot discriminate: it is the same tree. The discriminating comparison is `#25` (green)
against `#26` (red), and the diff between them contains **no font change at all** — five files, all
reporting-domain source, tests and a page:

```
src/app/(app)/reports/page.tsx | src/lib/domain/report-series.ts | src/lib/domain/reports.ts
tests/integration/reports.test.ts | tests/unit/report-series.test.ts
```

So the defect is neither attributable to that commit nor absent from the tree. It is a **latent
build-time network dependency** that any head can trip, and `#25` passed by luck.

## 2. Move selection (directive §F)

| Rank | Blocker | Eligible this pulse? |
| --- | --- | --- |
| 1 | Security / data integrity | **No** — F-1 and F-1b merged; the remaining rows (machine identity, entitlement source, rate-limit policy) are **owner decisions** |
| 2 | Architectural dependencies | **No** — CONTRACT-01/02 ratification is owner authority |
| 3 | **Broken build pipelines** | **Yes** — and two distinct slices exist, see below |
| 4 | Missing universal capabilities | No — all fifteen rows claimed (`#863`, `#864`, `#866`) |
| 5 | Missing integration contracts | No — `#881`, `#882` hold the open slices |
| 6 | Incomplete product workflows | No — pulse 72 took Media domain 11 on `#26` |
| 7 | Missing acceptance tests | No — pulse 73 took Media on `#27` |
| 8 | Documentation / operations | Blocked behind 3 |

Rank 3 has **three** open instances, and only one was eligible:

| Instance | Status |
| --- | --- |
| Media `main` does not typecheck | **BLOCKED on human merge** — repair `#20` is green and unmerged |
| Farm `main` is red | **BLOCKED on human merge** — repair `#14` is green and unmerged |
| **Media stack tip fails `next build`** | **Eligible** — unowned, unclaimed, and no open head repairs it |

Pulse 73's own §10 nominated this slice. It is the right one for a reason pulse 73 did not state: the
failure is **nondeterministic**, and a gate that passes or fails on the build runner's reachability of
a third party is worse than a deterministically red one, because a green run is then evidence of
nothing. The whole programme discipline — "a green check is not a proof" — is defeated by a gate that
is green by accident.

## 3. The bounded move

| Change | Path |
| --- | --- |
| `next/font/google` → `next/font/local`, same variables and `display: "swap"` | `church-media-os/src/app/layout.tsx` |
| Vendored `latin` subset variable fonts (Inter v21, Newsreader v26) | `church-media-os/src/app/fonts/*.woff2` |
| Provenance and licence | `church-media-os/src/app/fonts/README.md` |
| The guard: 4 nodes, one of them a control | `church-media-os/tests/unit/font-build-determinism.test.ts` |
| This record, the register section, the captured evidence | `docs/programme/` |

The families, the `latin` subset (already the only subset `subsets: ["latin"]` selected), the CSS
variables `--font-sans` / `--font-display` and `display: "swap"` are unchanged. This is a
build-determinism change, not a typography change.

## 4. What the measurement found

The defect, and the repair, measured on the **same machine at the same commit** `9977ba78` with
`fonts.googleapis.com` and `fonts.gstatic.com` resolving to `127.0.0.1`:

| Tree | `next build` | Output |
| --- | --- | --- |
| base `9977ba78` | **exit 1** | `Failed to compile` / ``Failed to fetch `Inter` from Google Fonts`` / ``Failed to fetch `Newsreader` from Google Fonts`` |
| this head | **exit 0** | `✓ Compiled successfully in 7.2s`, both assets emitted into `.next/static/media/` |

This is the same failure class CI reported as `TypeError: Cannot read properties of null (reading '1')`
at `next/dist/compiled/@next/font/dist/google/loader.js:122`. The loader's *manifestation* differs with
the transport error — ECONNREFUSED here, an unparsable response in the runner — but both are "the
build could not fetch the font".

The build is the only gate that exercised the network. `typecheck`, `lint` and the whole test suite
never did, which is why a red build was the only symptom.

## 5. Tests, controls and CI

Measured against a disposable `postgres:17` container with the CI environment variables
(`evidence/pulse-74/suite-*.log`):

| Measurement | Base `9977ba78` | This head `78059e7c` |
| --- | --- | --- |
| `npm run db:migrate` | — | exit 0 |
| `npx tsc --noEmit` | — | exit **0** |
| `npx eslint` | — | exit **0** |
| `npx vitest run` | **31 files, 361 tests** | **32 files, 365 tests** |

The `+1` file and `+4` tests are **exactly** the new guard, measured by running the same command on the
same tree with the change stashed, not inferred from a count delta. No other node changed.

### The guard had to be proved to bite

A source-level assertion that merely restates the file can pass on a broken tree. This one derives the
font paths **from the layout source**, so a declared font with no file reddens, and it carries a
control that feeds the detector the pre-repair import form.

Live negative control — the real `layout.tsx` replaced by its pre-repair blob, then restored
byte-identically (`sha256 80ec531b…` verified, `git status` clean):

| Node | Pre-repair |
| --- | --- |
| `no source file imports next/font/google` | **FAIL** |
| `the root layout loads its fonts locally` | **FAIL** |
| `every font the layout declares is a real woff2 file` | pass (it is vacuously satisfied — no font is declared) |
| `the detector flags the remote-font form it exists to catch` | **FAIL** |

`3 failed | 1 passed`. The third node passing is correct and is recorded rather than hidden: with no
local font declared there is nothing to check, which is why the other three carry the verdict.

## 6. Gates

| Gate | Before | After |
| --- | --- | --- |
| G1 Architecture | build depended on a third-party fetch | **dependency removed**; the guard states the invariant |
| G2 Implementation | unchanged | unchanged — no product behaviour changed |
| G3 Security | a build-time third-party request | **removed** (small supply-chain and privacy improvement, not a security gate closure) |
| G4 Testing | no guard for the dependency | **+4 nodes** including a control |
| G5 CI | red on the stack tip, nondeterministically | **UNKNOWN at this head** until its checks are read; the base is red |
| G6 Integration | deployed leg unmeasured | unchanged |
| G7 Operational acceptance | OPEN | **OPEN** |
| G8 Documentation | — | font provenance recorded |
| G9 / G10 | OPEN | OPEN |

**No programme gate was closed.** A deterministic build is a precondition for trusting G5, not G5.

## 7. What this does not claim

- **No visual parity is claimed from inspection.** Same families and subset, same variables, same
  `display`. No screenshot comparison was taken; rendering should be confirmed by a human.
- **CI at this head is not a statement about the stack.** The base is red, so a green run is evidence
  about this head only.
- **The defect is still latent at the bottom of the stack.** `layout.tsx` is identical on `#20`–`#25`,
  so any of them can flake the same way. This PR is scoped to the tip because that is where CI observed
  the failure; carrying it to `#20` would edit another pulse's open PR.
- **No merge, no deployment, no data mutation, no credential change, no acceptance.**

## 8. Queue state at the end of this pulse (measured)

| Repository | `main` | Open drafts | Note |
| --- | --- | --- | --- |
| Arkadia | `3716ef77` | **27** (`#863`–`#889`) + this branch | `main` is 28 pulses behind the programme |
| church-media-os | `df3dd60d` | **8** (`#20`–`#27`) + `#28` | `main` does not typecheck; `#20` repairs |
| rhema-farm-os | `f8e10472` | **10** (`#14`–`#23`) | `main` red; `#14` repairs |

### Two unowned rank-3 defects recorded, not repaired

One move per pulse, so these are recorded for selection rather than taken:

1. **Farm `#23` `validate` is red on its own head** while `validate-and-test` is green on the same
   head. The log shows `FATAL: database "rhema" does not exist` — the `validate` job's PostgreSQL
   service is created with a different database name than the job's `DATABASE_URL` expects. That is a
   workflow defect, deterministic, and it is on the composition head a human would merge.
2. **Farm `#21` and `#22` are red on their own heads** on both `validate` and `validate-and-test`,
   while `#14`–`#20` are green. Unowned.

### The register is still 28 pulses behind `main`, and this pulse adds to the problem

`docs/programme/ARK-ECOSYSTEM-001-REGISTER.md` on `main` carries pulses up to 46. Pulses 47–73 exist
only on unmerged branches, and pulse 70 measured **204 of 231** head pairs conflicting on that one
file. This pulse appends a uniquely numbered section (`§12.74`, keyed to the pulse number so it cannot
collide with a sibling's `§12.N`) rather than creating a second competing copy, and states the defect
instead of pretending the append resolves it. Directive §B asks for durable programme memory in the
canonical repository; a register that only lands with a merge is durable only if merges happen.

## 9. Directive §J report

**PROGRAMME:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**PULSE:** 74
**SANDBOX:** fresh session; three repositories re-read before any mutation
**DELIVERABLE:** Media OS (Deliverable 2) — §F rank 3, broken build pipeline
**REPOSITORY:** `Arkadia-Oversoul-Prism/church-media-os` (product) + `Arkadia-Oversoul-Prism/Arkadia` (record)
**BASE SHA:** media `9977ba7856129e675db00bbd4a6352a318d3c375`; Arkadia `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
**FINAL SHA:** media `78059e7c76dfaa7c6e65cc2fe0a3d6c2f5e53315`; the register cannot contain its own hash
**BOUNDED MOVE:** remove the Media OS production build's dependency on a live Google Fonts fetch, so
the `Typecheck, lint, tests, build` gate stops being nondeterministic.
**IMPLEMENTATION:** `layout.tsx` moved from `next/font/google` to `next/font/local` over two vendored
`latin` variable woff2 files, provenance recorded, and a 4-node guard with a control added.
**TESTS:** `tsc` 0; `eslint` 0; `vitest run` base **361** → head **365** (exactly the new file) against a
disposable `postgres:17`; `next build` fails at base and passes at head **with the font hosts blocked**;
guard control `3 failed | 1 passed`, layout restored byte-identically.
**CI:** `UNKNOWN` at `78059e7c` until its checks are read; the base head is red.
**PR:** `church-media-os#28` (draft, stacked on `#27`); this docs PR.
**EVIDENCE:** `docs/programme/evidence/pulse-74/` (both blocked-host builds, both suite runs, the guard
control).
**GATES CLOSED:** none.
**GATES OPEN:** G1/G3/G4/G8 advanced; G5 UNKNOWN at head; G6 unchanged; G7, G9, G10 open;
CONTRACT-01/02 unratified.
**BLOCKERS:** §F rank 1 and 2 are owner authority; rank 3's two largest instances are BLOCKED on human
merge (`#887`, media `#20`, farm `#14`); ranks 4–7 are claimed by open heads.
**NEXT PULSE:** rank 3 is still the highest-ranked eligible class. Two unowned, deterministic instances
are now recorded: **Farm `#23`'s `validate` job creates the wrong database name** (the composition head
a human would merge, and `validate-and-test` already proves the code is fine), and Farm `#21`/`#22` red
on both jobs. The Farm `#23` `validate` repair is the smaller and more valuable of the two: it is
one workflow file, it is deterministic, and it makes the head a human would merge trustworthy.
**AUTHORITY REQUIRED:** human merges (Arkadia `#863`–`#889`, media `#20`–`#28`, farm `#14`–`#23`);
ratification of CONTRACT-01/02; the entitlement-source and machine-identity decisions; any deployment
or commissioning act.
**STATUS:** COMPLETE (the bounded move landed on a branch, tested, with controls). Not merged, not
deployed, not accepted.

---

## 10. Post-push CI measurement — G5 is green on the gate that was red

Read after `church-media-os#28` was pushed, at head `78059e7c`, and it **supersedes the `UNKNOWN`
recorded in §9**. Nothing above is rewritten.

| Check | Base `eb494e07` / `9977ba78` | This head `78059e7c` |
| --- | --- | --- |
| `Typecheck, lint, tests, build` | **failure** | **pass** (2m26s) |
| `validate` | pass | **pass** (2m35s) |
| `Vercel` (commit status, not a check-run) | failure | **failure** — identical, therefore pre-existing |

The job's own step list is the evidence, not the conclusion. All eleven substantive steps ran and
succeeded, including the one that was failing:

```
7 Typecheck: success      9 Apply migrations to the isolated PostgreSQL service: success
8 Lint: success          10 Unit and integration tests: success
                         11 Production build: success
```

and the build log reads `✓ Compiled successfully in 10.5s`. This is not a skipped step read as a
pass.

`Vercel` is a **commit status**, not a check-run, so a `check-runs` query does not see it — which is
why §9's table listed three checks and `gh pr checks` lists four. It fails identically at `eb494e07`,
`9977ba78` and `78059e7c`, so it is a property of the Preview project configuration and not of this
change. Recorded rather than dismissed, because "pre-existing" is a claim that needs the same
measurement as any other.

**G5 at this head is `PASS` for the two gates the repository defines.** That is a statement about one
head on one branch, not about the Media stack: `main` `df3dd60d` still does not typecheck until a
human merges `#20`.
