# MIE Studio — workstation + intelligent finishing engine (MVP 0.2.0)

Workstream: `mie-studio/workstation-engine-2026-12-22`
Base: `fa2432ac6198828015524e9bdf050730a8bf9210` (`origin/main` at the start of the pass)
Scope: `mie-android/` (the canonical MIE Studio app), one consolidated Android gate, one
repository-level contract guard. No merge, no deployment, no publication of audio.

This record is evidence, not a claim of production readiness. Everything below was measured in
this environment; §6 lists what was not.

---

## 1. What the app does now

Three screens, one product:

| Screen | Purpose |
| --- | --- |
| `MainActivity` | Project browser: create, rename, reopen, delete; survives restart. |
| `StudioActivity` | Timeline with real waveform lanes, transport, import, recording, per-track editing. |
| `FinishingActivity` | Analysis, suggestion engine, processing chain, A/B audition, approve/reject, version history, export. |

The acceptance path from the brief — create project → import or record → analyse → process →
audition → approve → export → reopen — is implemented end to end and is the subject of
`FinishingWorkflowTest`.

### Engine (`com.arkadia.mie.core`)

Pure Kotlin, no `android.*` import, therefore executable by the JVM suite the CI gate runs.

| Module | Responsibility |
| --- | --- |
| `AudioBuffer` | Channel-major float buffer + sample rate, peak/RMS helpers. |
| `WavCodec` | RIFF/WAVE parse (PCM 8/16/24/32-bit, float32), PCM16 writer, `verify()` re-read. |
| `Biquad` | RBJ low/high-pass, peaking, low/high shelf, plus `magnitudeDb()` for tests. |
| `Dynamics` | Compressor (attack/release/knee) and look-ahead limiter with a reported clamp count. |
| `ProcessingChain` | Fixed, reported stage order; deterministic; sanitised settings. |
| `Fft` | Radix-2 FFT, next-power-of-two, correlation. |
| `Analysis` | Measurements plus explicitly-labelled estimates (K-weighted loudness, true peak). |
| `Finishing` | `Advisor`: rule engine producing findings and suggestions; `Profiles`: 4 tested starting points. |
| `Mixdown` | Timeline render with offset/trim/gain/mute/solo and linear resampling. |
| `Waveform` | Min/max envelope for display. |
| `Project` / `ProjectStore` | Projects, assets, tracks, versions, lineage, atomic metadata, verified export. |
| `Format` | Display formatting. |

Processing order (asserted by `ProcessingChainTest.stagesAreReportedInExecutedOrder`):

```
DC offset removal -> input gain -> high-pass -> low shelf -> presence EQ -> high shelf
-> compressor -> output gain -> fade in -> fade out -> look-ahead limiter
```

## 2. Integrity invariants and where they are enforced

| Invariant | Enforcement | Evidence |
| --- | --- | --- |
| Originals are immutable | Import writes once through a `.part` file renamed into place; processing reads a working copy and writes a new candidate file | `ProjectStoreTest.importedAssetIsByteIdentical…`, `…candidateIsRenderedWithoutTouchingTheSource`, `test_the_engine_never_writes_to_an_imported_original` |
| A recording never overwrites an asset | Take written to a fresh file, registered only after the header is finalised, then copied with `overwrite = false` | `ProjectStoreTest.recordingRegistrationStoresTheTakeAsAnAsset` |
| Approval is required before export | `exportVersion` refuses anything not `ACCEPTED` | `ProjectStoreTest.pendingCandidateCannotBeExported`, `rejectedCandidateCannotBeAcceptedOrExported` |
| Rejection preserves history | Reject only flips state; candidate file and record remain | `FinishingWorkflowTest.rejectedCandidateLeavesTheOriginalAndHistoryIntact` |
| Lineage is traceable | Version stores source asset id, settings, stage list, both analyses, state, export record (size + SHA-256) | `FinishingWorkflowTest.completeFinishingWorkflowSurvivesARestart` |
| A failed export leaves nothing that looks finished | Export writes `.part`, re-reads and verifies, then renames; failure removes the partial | `ProjectStoreTest.failedExportLeavesNoFileThatLooksFinished` |
| Output never silently clips | Limiter ceiling holds every sample; real overshoots are counted | `FilterAndDynamicsTest.limiterKeepsEverySampleUnderTheCeiling`, `ProcessingChainTest.chainNeverClipsTheOutput` |
| Restart preserves work | Metadata committed atomically; corrupt metadata is reported, not turned into an empty project | `ProjectStoreTest.projectMetadataIsWrittenAtomically`, `createsAndReopensProjects` |
| Local-first | Manifest declares `RECORD_AUDIO` only — no `INTERNET`, no storage permissions | `test_app_does_not_ask_for_network_or_shared_storage` (+ live negative control) |

## 3. Verified

Environment: JDK 17.0.21.1 (Temurin), Android SDK platform 34 / build-tools 34.0.0, Gradle 8.4
via the committed wrapper, Linux x86_64.

### Android app

```
cd mie-android
./gradlew clean testDebugUnitTest lintDebug assembleDebug --no-daemon
-> BUILD SUCCESSFUL in 57s (46 tasks)
```

| Suite | Tests | Failed |
| --- | --- | --- |
| `WavCodecTest` | 10 | 0 |
| `AnalysisTest` | 13 | 0 |
| `FilterAndDynamicsTest` | 13 | 0 |
| `ProcessingChainTest` | 10 | 0 |
| `MixdownAndWaveformTest` | 7 | 0 |
| `FinishingAdvisorTest` | 10 | 0 |
| `ProjectStoreTest` | 17 | 0 |
| `FinishingWorkflowTest` | 4 | 0 |
| `WavFileTest` (pre-existing, preserved) | 1 | 0 |
| **Total** | **85** | **0** |

Lint: `0 errors, 75 warnings`
(`app/build/intermediates/lint_intermediate_text_report/debug/lint-results-debug.txt`).
Warnings are `SetTextI18n` for the programmatic UI strings (67), AGP/Kotlin version notices (6),
`UseTomlInstead`, `DataExtractionRules`; `MissingApplicationIcon` was fixed by adding
`res/drawable/ic_mie.xml`. The one **error** lint found was real and was fixed rather than
suppressed: `Recorder` constructed `AudioRecord` without handling a revoked permission, which is
now caught and reported as "Microphone permission is not granted".

APK (build artifact, not committed — see §6):

```
mie-android/app/build/outputs/apk/debug/app-debug.apk
size     2,678,823 bytes
sha256   1bf81b3624ccb663e718be5cb28384aa91a6d26585bd5d72d3463df30d1483a5
versionCode 2 / versionName 0.2.0, minSdk 29, targetSdk 34
```

`apkanalyzer manifest print` confirms the three activities and only the microphone permission;
`apkanalyzer dex packages` confirms the engine classes ship in the APK.

### Repository guards

```
python -m pytest tests/test_ci_gate_trigger_coverage.py tests/test_gate_filter_selection.py \
  tests/test_workflow_injection_boundary.py tests/test_ci_suite_collection_continuation.py \
  tests/test_android_unit_test_classpath.py tests/test_m02a_ci_gate_integrity.py -q -rEf
-> 560 passed
```

(480 of those passed on the untouched tree before the workflow change; the 80-node difference is
`test_m02a_ci_gate_integrity.py`, which was not in the first selection. The delta is from the
changed file selection, not inferred from the count.)

```
python -m pytest tests/test_mie_studio_android_contract.py -q
-> 10 passed
```

```
python scripts/cp10_mutation_boundary_policy.py --judge < changed-paths
-> Mutation boundary PASS (M02A legitimate-surface + constitutional denylist)
```

### Full-suite regression, measured on both trees

Run once on the branch and once in a detached worktree at the base commit, same environment,
same command:

```
PYTHONPATH=$PWD/archive/legacy_python python -m pytest tests/ -q -rEf --continue-on-collection-errors
```

| Tree | Result |
| --- | --- |
| branch (`c54b263a`) | 14 failed, 5782 passed, 25 skipped, 2 xfailed, **1 error** in 396 s |
| base (`fa2432ac`) | 14 failed, 5771 passed, 26 skipped, 2 xfailed, **1 error** in 394 s |

The failing/error **node set** is identical on both trees — 15 nodes, `sha256`
`b52b1192685045631cce6185800d3132eb83455d6cb1792743bde3b731e62415`, `comm -3` empty. The single
error is the sovereign-reserved CE-01 `weaver.autonomy` module-vs-package collision, pre-existing.

The `+11 passed` was attributed by `--collect-only`, not inferred from the count. Collected nodes
go 5812 → 5822 (net **+10**):

- added 14: the 10 contract tests plus four `test_ci_gate_trigger_coverage.py` parametrizations
  for `mie-studio-android.yml`, which entered that suite's domain because the consolidated gate
  now runs pytest (the classpath guard);
- removed 4: the parametrizations for the deleted `mie-studio-apk.yml` in
  `test_ci_suite_collection_continuation.py` (2), `test_gate_filter_selection.py` (1) and
  `test_workflow_injection_boundary.py` (1).

One previously-skipped node now executes and passes (skips 26 → 25). That change was **not**
isolated to a named node: the five suites that parametrize over workflows report no skip
difference, so it lies elsewhere in the suite. The direction is a skip becoming a pass and the
failing set is unchanged, so it is recorded as measured-and-unattributed rather than claimed as
caused by this change.

### Negative controls (the guards bite)

| Control | Result |
| --- | --- |
| Add `android.permission.INTERNET` to the manifest | `test_app_does_not_ask_for_network_or_shared_storage` FAILED (8 passed) → restored, 9 passed |
| Re-introduce a second workflow that builds `mie-android` | `test_exactly_one_workflow_builds_the_mie_android_app` FAILED → workflow removed, 9 passed |
| `git check-ignore` on the built APK, the Gradle cache and `local.properties` | all ignored; the wrapper and sources are not |

`test_microphone_permission_is_declared` exists so the "no network" assertion cannot pass
vacuously on a manifest that declares nothing at all.

## 4. Changed surfaces

Added (engine): `core/{Json,AudioBuffer,WavCodec,Biquad,Dynamics,ProcessingChain,Fft,Analysis,`
`Finishing,Mixdown,Project,ProjectStore,Format}.kt`

Added (app): `StudioActivity.kt`, `FinishingActivity.kt`, `AudioDecoder.kt`, `PlaybackEngine.kt`,
`Recorder.kt`, `ui/{WaveformView,UiKit}.kt`, `res/drawable/ic_mie.xml`, `gradle/` + `gradlew`
(wrapper copied from `sonata-android/` so the build is pinned in-repo)

Added (tests): `app/src/test/java/com/arkadia/mie/core/*Test.kt` (8 files),
`tests/test_mie_studio_android_contract.py`

Rewritten: `MainActivity.kt` (scaffold list → project browser), `README.md`

Modified: `AndroidManifest.xml` (3 activities, icon), `app/build.gradle.kts` (version),
`.github/workflows/mie-studio-android.yml`, `scripts/cp10_mutation_boundary_policy.py` (comment
only), `tests/test_m02a_ci_gate_integrity.py` (pinned changeset refresh), `.gitignore`

Removed: `TrackStore.kt` (superseded by `core/ProjectStore` — a single-session store with no
projects, versions or lineage), `.github/workflows/mie-studio-apk.yml` (duplicate build)

Preserved deliberately: `WavFile.kt` + `WavFileTest.kt` (the streaming writer the recorder uses),
`gradle.properties`, `settings.gradle.kts`, package id, `minSdk 29`, and all of `sonata-android/`
including its own gate `mie-android-build.yml`.

### Duplicate build trigger, repaired

Two workflows built the same APK with the same tasks. `mie-studio-android.yml` was path-filtered
and ran on `main`; `mie-studio-apk.yml` triggered on **every** `feature/**` push with no path
filter, so a frontend-only push started a full Android build and the two could disagree about
which revision was verified. One gate remains: it runs the committed wrapper (`./gradlew`) rather
than a runner-supplied `gradle`, runs tests + lint + APK, is dispatchable, has identical push and
pull-request filters, and selects the `mie-studio/**` branch namespace. The guard
`test_exactly_one_workflow_builds_the_mie_android_app` fails if a second builder appears.

## 5. Deferred, with reasons

| Capability | Status | Reason |
| --- | --- | --- |
| Stem separation / source separation | Not implemented | Needs a licensed model that runs locally. A dummy or generated stem would be a fabricated result, which the brief forbids. |
| AI restoration / vocal replacement | Not implemented | Same: no license-compatible local model here, and a cloud call is forbidden. |
| LUFS target enforcement | Not implemented | Loudness is reported as an estimate; enforcing a target meaningfully needs a certified meter and an oversampled limiter. |
| Native (C++/JNI) engine | Not implemented, not needed | The Kotlin engine already runs off the UI thread, processes PCM without extra copies in the hot path, and is unit-testable on the JVM. JNI would add an ABI surface with no measured benefit at this scale. |
| VST3 / desktop adapter | Not implemented | Out of MVP scope. `core/` is plain Kotlin and portable — that is the extension point. |
| Time-stretch, pitch shift, automation, MIDI | Not implemented | Out of MVP scope. |
| Cloud sync / accounts / distribution | Not implemented | Explicitly outside scope; the app has no network permission. |

## 6. Not verified (honest gaps)

1. **No physical device or emulator run.** This environment has no `/dev/kvm`, and the Android
   emulator requires hardware acceleration on x86_64, so no AVD can boot. Consequently microphone
   capture, platform codec decoding of MP3/AAC/FLAC, real `AudioTrack` output, touch interaction
   and output latency are **unmeasured on hardware**. The code paths are written and compile; the
   JVM tests cover the engine and the store, not the Android integration.
2. **No screenshots.** A screenshot has to come from a running device. None were produced and none
   were fabricated. A reviewer with a device can capture one per screen with
   `adb exec-out screencap -p > studio.png`.
3. **Instrumentation tests not run** — same cause. There are none in the tree.
4. **The APK is not committed.** It is a build artifact (2,678,823 bytes, sha256 `1bf81b36…`),
   reproducible with one command, and the CI gate uploads it as an artifact for 14 days.
   Committing binaries contradicts the repository's ignore convention.

## 7. Known issues

| # | Issue | Severity | Reproduction |
| --- | --- | --- | --- |
| 1 | No file locking across `ProjectStore` instances. Two activities cannot write the same project at once in normal use (the finishing desk is opened from the paused studio), but a future concurrent surface would need a lock. Metadata writes are atomic, so the failure mode is a lost update, not corruption. | Low | Construct two stores and call `updateTrack` concurrently. |
| 2 | Monitoring is PCM16 through `AudioTrack`; the engine is float internally, so auditioning is 16-bit even when the source is 24-bit. | Low | Compare a float source with its monitor path. |
| 3 | Resampling is linear interpolation, used only when a track's rate differs from the project rate. Adequate for monitoring, not a mastering-grade SRC. | Low | Import a 48 kHz file into a 44.1 kHz project. |
| 4 | Imports longer than 20 minutes are rejected by `AudioDecoder` to bound memory. | Documented limit | Import a 25-minute file. |
| 5 | `SetTextI18n` lint warnings: UI strings are built in code and are not in `strings.xml`. | Cosmetic | `./gradlew lintDebug`. |
| 6 | `GradleDependency` / `UseTomlInstead` warnings: the module keeps the AGP/Kotlin versions it shipped with; upgrading is a separate change with its own verification. | Cosmetic | `./gradlew lintDebug`. |

## 8. Review instructions

1. **Install**

   ```bash
   cd mie-android && ./gradlew assembleDebug
   adb install -r app/build/outputs/apk/debug/app-debug.apk
   ```

2. **Run the primary workflow** — New project → Import audio (or Record) → tap the lane → play →
   *Finishing desk* → read the analysis → apply a suggestion or profile → *Render candidate* →
   *▶ Original* / *▶ Candidate* → *Approve version* → *Export approved WAV* → back → reopen the
   project.

3. **Where exports are** —
   `/data/data/com.arkadia.mie.debug/files/mie-studio/projects/<projectId>/exports/*.wav`.
   No storage permission is requested; use `adb exec-out run-as com.arkadia.mie.debug cat …`.

4. **Inspect lineage** — `projects/<projectId>/project.json` holds `assets[]` (sha256 of the
   original), `tracks[]`, and `versions[]` with `sourceAssetId`, `settings`, `stages`,
   `sourceAnalysis`, `candidateAnalysis`, `state`, `decidedAt` and `export` (file name, bytes,
   sha256). `candidates/<versionId>.wav` is the render; `assets/` is never written after import.

5. **Reproduce the verification**

   ```bash
   cd mie-android && ./gradlew clean testDebugUnitTest lintDebug assembleDebug
   cd .. && python -m pytest tests/test_mie_studio_android_contract.py -q
   ```

## 9. Next authorized action

This branch is ready for human review. It is **not** merged, **not** deployed, and makes no
production claim. The single next action is a human review of the diff and of the APK on a device,
with particular attention to microphone capture and platform codec decoding — the two paths this
environment could not exercise.
