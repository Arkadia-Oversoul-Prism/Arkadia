# MIE Studio 0.4.0 — workstation engine (clips, mixer, effects, public export)

Branch: `mie-studio/workstation-engine-2026-12-22`
Base: `main` @ `fa2432ac` (docs(architecture): formalize Arkadia ecosystem and universal core boundary (#802))
Predecessor commit on this branch: `1a644c19` (MIE Studio 0.3.0)

## 1. What this change is

0.3.0 delivered a working single-track workstation: import or record a take, analyse it, run a
fixed processing chain, approve or reject a candidate, export an app-private WAV. It was a
finishing engine with a timeline attached.

0.4.0 makes the workstation real, and makes the export reachable by a human:

| Area | 0.3.0 | 0.4.0 |
| --- | --- | --- |
| Track audio | one offset + one trim window | **clips** (`startMs`, `sourceStartMs`, `sourceEndMs`, gain, fades) |
| Editing | sliders | move / trim / **split at playhead** / duplicate / join / delete, all with **undo+redo** |
| Mixer | per-track gain, mute, solo | **channel strips**: fader, constant-power pan, mute/solo, **modular insert chain**, master |
| Effects | fixed 11-stage chain | fixed chain **plus** 13 insert effects, reorderable and bypassable |
| Timeline | envelopes, playhead | **zoomable** lanes, clip blocks with fade ramps, loop region, markers, ruler |
| Transport | play/pause/stop/seek | + **loop**, **synthesised click**, **count-in**, bar.beat readout |
| Analysis | 12 measured values | + loudness range, six-band balance, silence, onsets, dynamic range, **tempo**, **key**, **phase warnings**, plain-language narrative |
| Export | app-private only | **Music / Downloads / user-chosen folder**, staged, `IS_PENDING`, read-back verified, Open/Share, per-project history |
| Project schema | `arkadia.mie.project/1` | `arkadia.mie.project/2` with v1 to v2 migration (offset+trim becomes a clip) |

## 2. The invariants, and where they are enforced

1. **Originals are immutable.** `ProjectStore` remains the only writer of assets, and its only
   stream writes are the import copy (to a partial file, renamed) and the atomic metadata commit.
   `tests/test_mie_studio_android_contract.py::test_the_engine_never_writes_to_an_imported_original`
   still pins exactly two `FileOutputStream(` sites; the new export path stages a *derived* file
   and never opens an asset for writing.
2. **A master is only "exported" when it is readable at a destination.**
   `ProjectStore.prepareExport` stages and verifies; `PublicExport` writes with
   `IS_PENDING = 1`, reads the bytes back, compares SHA-256, and only then clears pending.
   A failed publish deletes the row/document. `recordExport` refuses a `PUBLISHED` record
   without a URI or without a verified file, with a negative control in
   `test_a_published_export_record_requires_a_uri_and_a_verified_file`.
3. **Approval stays human.** `prepareExport` throws unless the version state is `ACCEPTED`
   (`test_exportRequiresAnAcceptedVersion`).
4. **Nothing is fabricated.** Tempo, key, loudness and true peak are labelled estimates with a
   confidence; the analysis screen separates `MEASURED` from `ESTIMATED` blocks.

## 3. Verified commands and measured results

Environment: JDK 17 (`/workspace/tools/jdk-17.0.21.1+2`), Android SDK 34
(`/workspace/android-sdk`), Gradle wrapper 8.4, no device attached.

```
cd mie-android
./gradlew testDebugUnitTest lintDebug assembleDebug
```

- `BUILD SUCCESSFUL in 53s`
- **159 unit tests, 0 failed** (`app/build/test-results/testDebugUnitTest/*.xml`):
  117 at 0.3.0, plus 38 new in `EffectsAndEditingTest` (16), `ExportAndAnalysisTest` (18) and
  `WorkstationWorkflowTest` (4).
- **lint: 0 errors**, 123 warnings (111 `SetTextI18n`, 6 `GradleDependency`,
  1 `DataExtractionRules`, 1 `UseTomlInstead`, 4 others). The hardcoded-string class is
  pre-existing app-wide; no new correctness warning was introduced.
- **APK**: `app/build/outputs/apk/debug/app-debug.apk`, 3 262 199 bytes,
  sha256 `5f8462cbb4d6cf77fb5f3f34b481ff3badc2639ac56b8655c8066d7bcf433ea1`.

Repository contract (Python):

```
python -m pytest tests/test_mie_studio_android_contract.py -q   # 21 passed
```

The contract gained four assertions this pass: public export must use `IS_PENDING`, read back and
delete a failed publish; a published record must carry a URI and a verified file; the schema must
be versioned and migrate v1 projects; the mixer and the click must exist and be wired. The engine
module list now includes `Effects.kt`, `Editing.kt`, `Export.kt`, `AnalysisDeep.kt` and
`Metronome.kt`, so each is held to the "no Android framework imports" rule.

Hosted APK (local http server, port 12000):

```
curl -o /tmp/dl.apk -w '%{http_code} %{size_download}\n' http://127.0.0.1:12000/MIE-Studio-0.4.0-debug.apk
200 3262199
sha256sum /tmp/dl.apk
5f8462cbb4d6cf77fb5f3f34b481ff3badc2639ac56b8655c8066d7bcf433ea1
```

## 4. Defects this pass found in its own new code, and fixed

The new tests were written to fail on the defect, and did:

| Defect | Symptom | Fix |
| --- | --- | --- |
| `AnalysisDeep.tempo` flux buffer sized `FFT_SIZE/2` against a `FFT_SIZE/2+1` magnitude spectrum | `ArrayIndexOutOfBoundsException: Index 1024 out of bounds for length 1024` on **every** analysis, which broke 26 pre-existing tests | allocate `FFT_SIZE/2 + 1` |
| `TrackRenderSpec.trimmedDurationMs` returned `0.0` for a spec with no clips | a whole-buffer track rendered as 0 frames (silence) | return `buffer.durationMs()` |
| `Editing.trimEnd` used `coerceIn(floor, floor + delta)` | `IllegalArgumentException: Cannot coerce value to an empty range` when shrinking | clamp to `[sourceStart+MIN_CLIP_MS, current sourceEnd]` |
| `AnalysisDeep.phase` reported `monoLossDb = 0.0` for a complete cancellation | an out-of-phase mix looked harmless in mono | report the `-120 dB` floor |
| Metronome downbeat differed only in pitch | the accent was inaudible against the beat | +6 dB on the downbeat |

The first is the instructive one: a new analysis field silently disabled analysis for *all*
material, and it was caught only because the existing suite asserts on analysis output.

## 5. Limitations (honest)

- **No device was available.** Instrumentation tests were not run, no screenshot was captured from
  a running app, and MediaStore/SAF publication is verified by code and unit tests, not by an
  observed write to a device's `Music/` folder. Environmental limitation, stated not worked around.
- No stem separation, restoration or generative replacement. Deferred deliberately: no
  license-compatible local model ships here, and substituting silence or synthesised stems for
  real separation is not acceptable.
- Tempo and key are estimates (onset-flux autocorrelation; Krumhansl-Kessler chroma correlation)
  with reported confidence, not a transcription engine.
- Clip positioning is slider-driven rather than free-hand drag on the timeline.
- Reverb is a Schroeder network; delay is a single tap with feedback. No convolution.
- No time-stretch, pitch-shift, automation lanes, MIDI, plugin host, VST3, desktop adapter, cloud,
  accounts or publishing.

## 6. Review path

1. `git switch mie-studio/workstation-engine-2026-12-22`
2. `cd mie-android && ./gradlew testDebugUnitTest lintDebug assembleDebug`
3. Install `app/build/outputs/apk/debug/app-debug.apk` (`adb install -r …`).
4. Walk the acceptance path in `mie-android/README.md` section "Primary workflow".

## 7. The Android gate was unparseable, and now runs (found during delivery)

While checking the PR, `gh run list --workflow mie-studio-android.yml` showed **three** failures —
on `fa2432ac` (main), `61f248e0` and this head — each with `created_at == updated_at` and **zero
jobs**. That signature is a workflow GitHub cannot parse, not a failing build:

```
gh workflow run mie-studio-android.yml --ref <branch>
could not create workflow dispatch event: HTTP 422: Invalid Argument - failed to parse workflow:
(Line: 32, Col: 21): Unrecognized named-value: 'runner'. Located at position 1 within expression: runner.temp
```

The workflow declared `ANDROID_HOME: ${{ runner.temp }}/android-sdk` in a **job-level** `env:`,
where the `runner` context does not exist. So the repository's "single canonical Android gate" had
never executed a single step on any revision, including `main` — while all 21 source-level
assertions in `tests/test_mie_studio_android_contract.py` passed, because they read the file's text
rather than proving GitHub accepts it. This is the documented "a guard no workflow executes is
decoration" class, one level up: the gate existed, was selected, and could not start.

Repair (one file): drop the job-level `env` and export `ANDROID_HOME` / `ANDROID_SDK_ROOT` from the
provisioning step through `$GITHUB_ENV`, which later steps inherit.

Guard (one test): `test_the_gate_is_parseable_and_does_not_use_out_of_scope_contexts` rejects any
job-level `env` value that uses a context unavailable there (`runner`, `steps`, `job`, `strategy`,
`matrix`) and requires the SDK root to be exported from a step. Contract suite: **22 passed**.

Runtime proof that the repair works — first successful execution of this workflow on record:

```
gh run view 50985729015 --json status,conclusion,jobs
{"status":"completed","conclusion":"success","jobs":[{"name":"build","conclusion":"success"}]}

build  Verify JVM unit-test classpath rule   7 passed in 0.06s
build  Unit tests                           BUILD SUCCESSFUL in 1m 18s
build  Static analysis                      BUILD SUCCESSFUL in 34s   (lint report written)
build  Build debug APK                      BUILD SUCCESSFUL in 14s
artifact: mie-studio-android-debug-* (1 052 214 B)
```

The push-triggered run for the same head (`50985725645`) is also `success`.
