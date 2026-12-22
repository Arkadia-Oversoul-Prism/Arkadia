# MIE Studio — device feedback remediation (render failure + operation states)

- **Branch:** `mie-studio/workstation-engine-2026-12-22`
- **Base:** `main` @ `fa2432ac` (branch was at `c5d95d32` — MIE Studio MVP 0.2.0 — when this pass began)
- **Scope:** remediation of the on-device render failure, plus transparent and responsive
  operation states for import, analysis and render. Not a product rewrite: the workstation,
  the engine, the chain, the profiles and the version model are unchanged.
- **Status of this record:** repository-source and JVM-test evidence only. No physical device
  or emulator was available in this environment (`/dev/kvm` absent), so the device observation
  that motivated the pass is **not** re-verified here. Nothing in this document claims it is.

---

## 1. Reported behaviour

On a real device, running the finishing workflow ended with the application returning to the
project list — the render workflow did not complete, and no message explained why. The full
report was truncated after the first item of an inspection list, so the only hard observation
available is: **the app leaves the finishing desk instead of reporting a render outcome.**

## 2. Diagnosis

### 2.1 What the code did

`FinishingActivity.renderCandidateNow()` (0.2.0) ran `ProjectStore.createCandidate()` on a
worker thread and wrapped it in `catch (e: Exception)`.

`createCandidate()` held, simultaneously:

| # | Allocation | Lifetime |
|---|------------|----------|
| 1 | `WavCodec.read(sourceFile)` — the whole take as planar float | until the method returns |
| 2 | `ProcessingChain.apply()` → `input.copy()` — a second full copy | until the method returns |
| 3 | `Analyzer.analyze()` → K-weighted `buffer.copy()` | transient, per analysis |
| 4 | `WavCodec.read(target)` — **re-read of the file it had just written** | until the method returns |
| 5 | `WavCodec.read(candidateFile)` in the activity — a fourth copy kept as `candidateBuffer` | for the life of the screen |
| 6 | `sourceBuffer` — the original, kept for A/B | for the life of the screen |

For a four-minute stereo take at 44.1 kHz one copy is `240 s × 2 ch × 4 B = 84.7 MB`. Steps
1, 2, 4, 5 and 6 are five live copies ≈ **424 MB**, on a device whose heap was capped at the
default (no `android:largeHeap`). The studio screen additionally kept a `bufferCache` of every
track plus the mixdown.

### 2.2 Why that produced "back to the project list" with no message

`OutOfMemoryError` is a subclass of `Error`, not `Exception`. `catch (e: Exception)` cannot see
it, so the worker thread died with an uncaught `Throwable`, the process was killed, and the
artist was returned to the launcher — which, on relaunch, shows the project browser. This is
consistent with every detail of the report: no error text, no partially saved version, and the
project itself intact (metadata writes are atomic and no version is recorded until the render
finishes).

### 2.3 What is measured and what is modelled

- **Measured (JVM, this pass):** the copy counts in the render path, the byte arithmetic of the
  budget (`AudioBudget.renderPeakBytes = frames × channels × 4 × 2`), the previous decode
  strategy's peak (`AudioDecoder` accumulated *every* decoded chunk in `ArrayList<FloatArray>`
  and then copied them into a second array — 2× the audio for a compressed import), and the
  fact that `catch (Exception)` does not catch `OutOfMemoryError`.
- **Modelled, not traced:** the 424 MB figure above is arithmetic over the code, not a heap
  trace from the device that failed. No device trace exists.
- **Not measured:** the failing device's actual heap limit, and the actual take length that
  triggered it. The fix does not depend on either: it removes the extra copies, streams instead
  of buffering, checks the budget before allocating, and converts an `Error` into a message.

## 3. What changed

### 3.1 New: `core/Operations.kt` (pure Kotlin, no `android.*`)

- `OperationKind`, `ImportStage`, `AnalysisStage`, `RenderStage` — named stages with plain-language
  labels; `OperationProgress` carries stage, message, **optional** fraction (null = not
  measurable) and elapsed time.
- `Cancellation` / `OperationCancelled` — cooperative cancellation.
- `OperationGate` — single-flight guard (a second picker result cannot start a second import).
- `OperationRecord` + `OperationJournal` — one journal file per install; written before a render
  starts, cleared when it ends, `takeInterrupted()` reports it **once**.
- `AudioBudget` — byte arithmetic for every live copy, the heap fraction an operation may plan
  to use (`0.6`), the longest take that fits, and a refusal message that names the take, the
  device's limit and the remedy.

### 3.2 `core/ProjectStore.kt`

- `createCandidate(...)` now takes `budgetBytes`, `cancellation`, `onProgress`; refuses up front
  when the take cannot fit; clamps to full scale **in place** and analyses that buffer instead of
  re-reading the written file (removes copy 4); writes through `.part`, verifies the shape,
  renames, and only then records the version; deletes the partial **and** the target on any
  `Throwable` (including `Error`), so a failed or cancelled render leaves no version and no
  orphan.
- `recoverInterruptedWork(projectId)` — deletes unrecorded candidate audio and `.part` files,
  reports how many versions are missing their audio and which are still pending.
- `cachedAnalysis` / `storeAnalysis` — analysis cached per asset, keyed by the recorded
  `workSha256` **and** an `ANALYZER_VERSION`, and revalidated against the file's header
  (frames/channels/rate) so a replaced or truncated working copy cannot reuse a stale
  measurement. Cache writes are atomic.
- `importAsset(...)` gained `totalBytes`, `cancellation` and `onProgress(copied, total)`, and its
  cleanup now catches `Throwable`.

### 3.3 `core/WavCodec.kt`

- `WavStream` — seekable chunked reader (playback never holds a take).
- `Pcm16Writer` — streaming writer with a patched header (decoding never holds a take).
- Both are covered by JVM tests, including byte-identity with the in-memory writer.

### 3.4 `core/ProcessingChain.kt`, `core/Analysis.kt`

- `apply(input, settings, onStage, cancellation)` reports `done/total` per executed stage and
  checks cancellation between stages; `plannedStages(settings)` makes the fraction exact rather
  than estimated. The old two-argument `apply` still exists and delegates.
- `Analyzer.analyze(buffer, cancellation)` checks between channels.

### 3.5 App layer

- `AudioDecoder` — rewritten: WAV is not decoded at all (it *is* the working copy), other
  containers are decoded by the platform codec straight into a `Pcm16Writer` on disk with
  progress from the container's declared duration. The accumulate-then-copy pattern is gone.
- `PlaybackEngine` — plays from a `WavStream` (`loadFile`) or an in-memory buffer (`load`).
- `ui/OperationPanel.kt` — stage, message, determinate-or-indeterminate bar, elapsed clock and a
  Cancel button that is only shown when the operation actually checks cancellation.
- `StudioActivity` — import lifecycle with the seven stages, byte-accurate copy progress, cancel,
  `OperationGate` duplicate prevention, actionable failures (unsupported, unreadable, moved,
  out of memory), mix built from the **work** file with a budget check, and no long-lived
  buffer cache.
- `FinishingActivity` — analysis lifecycle with cache reuse, render lifecycle with per-stage
  progress, cancel and elapsed time, journal + interrupted-render report, `catch (Throwable)` on
  every worker path, A/B audition streamed from disk, and **no navigation on failure**: the only
  `finish()` calls left are the two missing-extra exits and the back button.
- `AndroidManifest.xml` — `android:largeHeap="true"` (an audio app holds real buffers; this
  raises the ceiling, it does not replace the budget check).

## 4. Verification

### 4.1 Commands run

```
cd mie-android
./gradlew clean testDebugUnitTest lintDebug assembleDebug
```

### 4.2 Unit tests

117 JVM tests, 0 failures (was 85 before this pass; +32).

| Suite | Tests | Focus |
|-------|------:|-------|
| `ImportLifecycleTest` | 8 | stage order, measurable vs indeterminate progress, copy progress against file size, empty file, cancelled import + retry, duplicate-import gate, non-WAV rejection, truncated WAV |
| `RenderLifecycleTest` | 15 | monotonic stage sequence ending COMPLETE, complete traceable version, original unchanged, cancelled render leaves nothing, budget refusal message, retry after failure, distinct versions + reproducible audio, reopen after render, interrupted-work recovery, missing audio reported, analysis cache reuse + invalidation, journal once-only, corrupt journal, unwritable candidate directory |
| `StreamingAndBudgetTest` | 9 | stream read == whole read, seek, clamp at end, streaming writer byte-identical to in-memory writer, clamping count, budget arithmetic, fits/max agree, refusal wording, unit formatting |
| existing suites | 85 | unchanged, still green |

### 4.3 Negative controls (guards proven to bite)

`tests/test_mie_studio_android_contract.py` gained 8 guards. Each was proven against the live
file, then restored byte-identically (`sha256` unchanged) and the suite re-run to 17 passed:

| Control | Mutation | Guard that failed |
|---|---|---|
| 1 | `catch (e: Throwable)` → `catch (e: Exception)` | `test_a_failed_render_is_reported_and_never_closes_the_screen` |
| 2 | remove `android:largeHeap="true"` | `test_the_workstation_asks_for_the_heap_an_audio_app_needs` |
| 3 | reintroduce `private var candidateBuffer` | `test_audio_is_streamed_rather_than_held_in_memory` |

### 4.4 Build, lint, APK

- `lintDebug`: **0 errors** (92 warnings, all pre-existing classes: `SetTextI18n`,
  `GradleDependency`, `DataExtractionRules`, `UseTomlInstead`).
- `assembleDebug`: APK produced at `mie-android/app/build/outputs/apk/debug/app-debug.apk`.
  Size and SHA-256 for the 0.3.0 build are recorded in the delivery report, not here, because
  this record must not carry a number that a later rebuild changes.

## 5. Limitations of this pass

1. **No device or emulator run.** The render workflow, the new panels and cancellation are
   exercised by JVM tests over the engine and the store; the Android layer (AudioTrack, the
   platform decoder, the panels themselves) is compiled and lint-clean but not executed.
2. **The failure is diagnosed, not reproduced.** The evidence is the copy count in the old code
   plus the `Error`-vs-`Exception` gap; the exact device heap and take length are unknown.
3. **The render still needs two copies of the take.** It is now bounded, checked and refused
   with an explanation instead of attempted blindly. A chunked/streaming processor would remove
   the bound entirely and is a separate workstream.
4. **The studio mix re-decodes tracks on each edit.** Correct, but slower than incremental
   mixing on large projects.
5. **Export is not cancellable** and therefore shows no Cancel button; it keeps the existing
   write-to-`.part`, verify, rename discipline.
