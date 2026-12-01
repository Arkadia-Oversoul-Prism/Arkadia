# ARK-OPS-CONTINUOUS-001 — cycle 51: the Sonata draft queue composes, and one conflict has a determined resolution

**Contract:** `docs/control-plane/openhands/hourly-weaver/2026-11-22-continuous-reconciliation-contract.md`
**Cycle:** 51 (`…-cycle-51-sonata-queue-composition-01`, a fix/record slug — the bare
`…-cycle-51/` path is deliberately not used, per `LEDGER.md`'s "never add a bare
`…-cycle-NN/` directory" rule)
**Recorded:** 2026-11-29
**Authority:** read-only observation of the three portfolio repositories, plus local git
composition in a throwaway clone. **No merge, no push to a canonical branch, no deployment,
no acceptance.** This record is evidence, not authority.

## Why this cycle exists

Cycle 50's `portfolio-state.json` (carried by `#744`) classified Sonata as blocked, and named
one reason as "#9 x #10 MainActivity.kt conflict is a semantic owner decision". A recorded
block is a claim, and this cycle tested it. The claim is **partly right and materially
wrong**: the conflict is real, but its resolution is *determined by the source*, not a
discretionary design choice. Treating it as an owner decision keeps Sonata's queue frozen for
no reason, and treating it as a naive union silently reverts a documented bug fix.

## Reconstructed state (all re-derived this cycle, not inherited)

| repository | default branch | head SHA | open PRs | open issues |
|---|---|---|---|---|
| `Arkadia-Oversoul-Prism/Arkadia` | `main` | `8f746f9eab6df51733f6d43c8bab26af63eb6471` | 64 (all draft) | 10 |
| `Arkadia-Oversoul-Prism/sonata` | `feature/sonata-tts-app` | `7c4e6a64e39e34685b06e2e1698cf9eb896b9720` | 5 (all draft, 0 reviews) | 1 (`#1`) |
| `Arkadia-Oversoul-Prism/family-safety-network` | `main` | `18c729735fd428622ea70b76571aa38e518a9774` | 14 (all draft) | 9 |

Sonata's default branch is **`feature/sonata-tts-app`**, not `main`. Recorded because a
reader who assumes `main` will look at the wrong tree.

## Measurement 1 — the Sonata queue, pairwise

Five draft PRs. Every pair composed with `git merge --no-commit --no-ff` in a throwaway
clone (`git clone --depth 50`), each pair from a clean checkout of the first PR's head.

| pair | result |
|---|---|
| `#9 x #10` | **CONFLICT** — `app/src/main/kotlin/com/arkadia/sonata/MainActivity.kt` |
| `#9 x #11` | clean |
| `#9 x #12` | clean |
| `#9 x #13` | clean |
| `#10 x #11` | clean |
| `#10 x #12` | clean |
| `#10 x #13` | clean |
| `#11 x #12` | clean |
| `#11 x #13` | clean |
| `#12 x #13` | clean |

**Nine of ten pairs compose textually. One does not.** So "the Sonata queue is blocked"
is too strong as a general statement: four of the five PRs compose with every other PR.

## Measurement 2 — the one conflict, classified

The `#9 x #10` conflict has exactly two hunks.

**Hunk 1 — disjoint field declarations.** `#9` appends read-tracking fields
(`readPreparing`, `readCompleted`, `readFailure`, `preparingSince`); `#10` appends
narration/library fields (`narrationEngine`, `saveScope`, `savingNarration`, `libraryStore`,
`libraryPlayer`, `libraryScope`, `unplayablePaths`). Neither references the other's members.
A union is mechanically correct here — and was applied and verified: all eleven members are
present in the resolved file.

**Hunk 2 — one shared call site in `onResume()`.** This is where the classification
matters.

- `#9` (HEAD) has:
  ```kotlin
  if (PlaybackPhasePolicy.keepsTicking(surfacePhase())) startTicker()
  ```
- `#10` (the incoming side) has:
  ```kotlin
  refreshLibrary()
  if (speechService?.isPlaying == true || speechService?.isPaused == true) startTicker()
  ```

`#9`'s own docstring on `startTicker()` states why the second form is wrong:

> The continue test is the phase policy, not the engine's own
> `isPlaying || isPaused`: during preparation the engine is neither, so that
> test stopped the ticker on its first pass and nothing was left to notice the
> read starting — or the wait expiring.

So `#10` carries the **pre-fix** predicate at that site. `#10` was branched before `#9`
landed its fix, so its line is stale, not a competing design. `keepsTicking` is strictly
wider than `isPlaying || isPaused` (`PlaybackPhase.kt`: true for `BUFFERING`, `PLAYING`,
`PAUSED`, `PREPARING`; false for `STARTING`, `READY`, `COMPLETED`, `FAILED`).

## Measurement 3 — the naive union is wrong, and it looks resolved

A union that keeps both sides of hunk 2 clears every conflict marker and still produces a
broken tree:

```kotlin
if (PlaybackPhasePolicy.keepsTicking(surfacePhase())) startTicker()
refreshLibrary()
if (speechService?.isPlaying == true || speechService?.isPaused == true) startTicker()
```

Measured in the composed tree: **zero** conflict markers, and two `startTicker()` calls at
one site, one of which reintroduces the exact predicate `#9` removed. A resolver that
"keeps both" reports success and regresses the fix. This is the merge-loss shape already
recorded in this repository: a hand-resolved merge can produce a state present in neither
parent.

## The determined resolution

```kotlin
        settlePreparation()
        render()
        refreshLibrary()
        if (PlaybackPhasePolicy.keepsTicking(surfacePhase())) startTicker()
```

Take `#10`'s added `refreshLibrary()` call; keep `#9`'s policy predicate as the single
ticker-start condition. Neither side's intent is overridden: `#10` wanted the library
refreshed on resume, `#9` wanted the ticker driven by the phase policy.

Verified after applying it to the composed tree:

- conflict markers: **0**
- `startTicker()` calls in `onResume()`: **1**
- both sides' fields present: `readPreparing` 14, `preparingSince` 3, `narrationEngine` 5,
  `saveScope` 3, `libraryStore` 3, `unplayablePaths` 3, `libraryPlayer` 4

## Recommended merge order

`#11`, `#12`, `#13` compose with everything and can land in any order. For the `#9`/`#10`
pair, **land `#9` first**. `#10` then conflicts at exactly one hunk, and the resolution above
is the whole of it. Landing `#10` first would put the stale predicate on the default branch
and leave `#9` to remove it again — recoverable, but it makes the regression transiently
real on the branch the others build from.

## Limitations — stated, not glossed

- **No compile, no test run.** This sandbox has no `java` and no Android SDK
  (`which java` → not found; `ANDROID_HOME`/`ANDROID_SDK_ROOT` unset; `./gradlew` →
  `ERROR: java not found`). The resolution is a **source-level** determination. It has not
  been compiled and no Kotlin test has executed. Do not read this record as build evidence.
- The matrix is pairwise, not a five-way simultaneous composition. Pairwise cleanliness
  does not prove the five-way tree composes.
- `--depth 50` clone: full history was not fetched. Sufficient for these five heads
  (all within 50 commits of the default branch head).

## Portfolio reconciliation — the Arkadia queue

Measured over all **64** open Arkadia PRs (`compare/main...<head>.ahead_by` per PR):

- **zero** PRs are already landed (`ahead_by == 0` → 0 of 64). Every open PR still carries
  unique work; none is obsolete by integration.
- ahead distribution: 32 PRs one file, 16 two, 7 three, 6 four, 2 five, 1 forty.
- base drift: most sit 7–10 commits behind `main`.

So the 64-PR queue is **not** stale-work accumulation and cannot be reduced by closure on
integration grounds. Reduction requires human review of 64 distinct slices, or consolidation
of slices that touch the same files. That is a human-authority question, not an agent one.

Cycle-directory collisions were also checked: 41 cycle directories across open PRs, with
numbers 06/07/08/09/25/29 reused, but **no two PRs use the same directory path** — every
reuse is the documented bare-plus-slug convention. No add/add conflict exists in the queue.

## Next legal action

1. Human: land `#9`, then resolve `#10` with the hunk above (one hunk), then `#11`/`#12`/`#13`
   in any order. This drains Sonata's queue from 5 drafts to 0 without a design decision.
2. If a compile-verified claim is required before landing, a runner with a JDK and Android
   SDK must execute `./gradlew test` on the composed tree. Not available here.
3. The four-5xx-handler PRs (`#729`, `#745`, `#735`, `#718`) were checked for duplication:
   they touch **disjoint** files (`api/http_failure.py`+`api/main.py`; `api/plan_routes.py`;
   `api/source_routes.py`; `api/knowledge_routes.py`+`api/economic_seam_routes.py`). Not
   duplicates. Whether the three later ones should adopt `#729`'s `api/http_failure.py`
   helper is a design question for whoever merges `#729` first — recorded, not decided here.

## Forbidden in this cycle (unchanged)

No merge, no push to `main` or `feature/sonata-tts-app`, no force-push, no branch-protection
bypass, no deployment, no acceptance, no reinterpretation of GOV-03/GOV-04, no editing of
another PR's branch to absorb this resolution.
