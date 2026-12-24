# MIE Studio for Android

MIE Studio is a local-first Android music workstation with an integrated intelligent
finishing engine. An artist imports or records a take, works with it on a timeline,
analyses it, improves it with real DSP, auditions the result against the original,
approves a version and exports a verified WAV.

Standalone app, separate from Sonata and from the historical Musical Intention Engine
instrument prototype.

## What works today (0.4.0)

**Workstation**

- Project browser: create, rename, reopen, duplicate, delete. Projects and their tracks survive
  an application restart. A project now carries a tempo, a time signature, song markers, a
  master bus and an export history, and is stored in schema `arkadia.mie.project/2`
  (version-1 projects are migrated on read, with their offset/trim window turned into a clip).
- Import audio through Android's document picker. WAV (PCM 8/16/24/32-bit and float) is read
  by the app's own codec; other containers are decoded by the platform codec (AAC/M4A, MP3,
  OGG/Opus, FLAC on devices that ship those decoders). Unsupported or truncated files are
  rejected with a message, never replaced by silence.
- Record the microphone to a PCM16 WAV take. A take is only registered as an asset after its
  header has been finalised, so an interrupted recording cannot overwrite anything.
- Timeline: real min/max waveform envelopes per track, **zoomable and draggable**, with clips
  drawn as separate blocks, fade ramps, loop region, markers and a playhead that follows the mix.
  Tap a lane to select the track and the clip under your finger; tap the ruler to seek.
- Transport: play, pause, stop, seek, loop, a synthesised click (1.5 kHz beat, 2 kHz downbeat,
  +6 dB) and a bar.beat readout that follows the project tempo.
- Recording: microphone capture with an optional **count-in** (bars at the project tempo) and
  the click audible while you play; the click is monitoring only and is never recorded.
- Clip editing: move, trim start/end, clip gain, fade in/out, **split at playhead**, duplicate,
  join adjacent clips (refused when joining would change the audio), delete. All non-destructive:
  the asset is never written, and every edit is undoable (**Undo/Redo**, 60 steps).
- Mixer screen: per-track fader, constant-power pan, mute/solo, and a **modular insert chain**
  you can add to, reorder, bypass and remove — plus a master fader. The meters are measured by
  rendering the project, not animated.

**Finishing engine** (`com.arkadia.mie.core`)

- Analysis: duration, sample rate, channel count, peak, RMS, crest factor, clipping count and
  percentage, DC offset, spectral centroid, low/mid/high band energy split, noise floor,
  stereo correlation. Integrated loudness (BS.1770 K-weighting) and true peak are reported
  separately and labelled **estimated**, because they are not a certified meter.
- Deeper measurement, each labelled by kind: momentary/short-term loudness and a loudness range
  (10th-95th percentile of short-term values), six-band spectral balance (sub 20-60 Hz, low
  60-250, low-mid 250-500, mid 500-2k, high-mid 2k-6k, high 6k-20k), silence share and longest
  gap, dynamic range, onset count, and inter-channel phase with explicit warnings when material
  cancels in mono or the image is too narrow.
- Tempo and key are **estimates** with a reported confidence: tempo from an onset-flux
  autocorrelation with a harmonic check (so a half-tempo peak does not win), key from a chroma
  vector correlated with the Krumhansl-Kessler profiles. The screen says "estimated" and shows
  the confidence.
- A plain-language "what this means" readout names the measurement behind every claim.
- Processing chain, in fixed and reported order: DC offset removal -> input gain -> high-pass ->
  low shelf -> presence peak -> high shelf -> compressor -> output gain -> fade in -> fade out ->
  look-ahead limiter.
- Deterministic: the same source and settings produce the same bytes, verified by test.
- Advice: a deterministic rule engine reads the measurements and explains what it found and
  what it suggests. Four starting profiles (balanced, vocal, rap, acoustic) are implemented
  and tested, and each suggestion reports the measurement that produced it.
- Insert effects (all real DSP, all with declared parameter ranges): high-pass, low-pass,
  parametric EQ, low/high shelf, compressor, noise gate, split-band de-esser, saturation,
  delay, Schroeder reverb, stereo width and gain. The chain is deterministic and bypass is real
  (a bypassed effect is skipped, not run and muted).
- A/B audition of original versus candidate, explicit approve/reject, version history with
  lineage, and WAV export of an approved version with a re-read verification pass.
- **Public export** to `Music/MIE Studio`, `Download/MIE Studio`, or a folder you pick with the
  system picker. Each export is staged and verified, written with `IS_PENDING = 1`, **read back
  and hashed**, and only then made visible; a failure deletes the pending row and is recorded as
  a failed attempt rather than leaving a file that looks finished. No storage permission is
  requested (scoped storage, `minSdk 29`). Open and Share actions are offered for a published
  master.

**Operation transparency** (0.3.0)

- Import, analysis and render each run through a named stage machine, and the screen shows the
  current stage, the elapsed time and — only when the work is measurable — a percentage.
  Import reports `PICKING -> READING -> DECODING -> COPYING -> SAVING -> WAVEFORM_PREPARATION ->
  COMPLETE`; the render reports `QUEUED -> PREPARING -> PROCESSING (per chain stage) ->
  VERIFYING -> SAVING -> COMPLETE`; analysis reports `QUEUED -> ANALYZING -> COMPLETE`.
- Cancellation is cooperative and offered only where it is checked: import (between stages and
  inside the byte copy), analysis (between channels) and render (between chain stages). The
  export has no cancellation check, so it does not offer a Cancel button.
- A failed operation is reported in place with an actionable message. Nothing closes the
  screen: the artist keeps their project, their original and their earlier versions.
- Audio is streamed, not hoarded: playback reads the WAV file in 4 kB chunks, platform decoding
  writes straight to the work file, and the finishing desk holds no decoded buffer at all.
- Before a render or an analysis allocates, it checks the device's heap. A take too long for the
  device is refused with the length that would fit, instead of being attempted and crashing.
- Analysis is cached per asset, keyed by the asset's recorded SHA-256 plus an analyser version,
  and revalidated against the file's header, so reopening a project does not re-measure audio
  that has not changed — and never reuses a measurement for audio that has.
- A render is journaled before it starts. If the process dies mid-render, the next open says so,
  cleans up unrecorded candidate files, and reports that no version was saved.

## Human authority and source integrity

- Imported and recorded originals are immutable. Processing reads a working copy and writes a
  new candidate file; no code path rewrites an asset.
- A candidate must be approved before it can be exported. Rejection keeps the original, the
  candidate and every earlier version.
- Every version records its source asset, the settings used, the stage order, both analyses,
  the approval state and (after export) the destination, URI, size, SHA-256, duration and
  verification result. Exports are appended to a project-level history (capped at 50) that
  keeps failed attempts with their reason.
- Export file names are sanitised and made unique against the destination (case-insensitively),
  so an export cannot overwrite another master.
- There is no network permission, account, upload, cloud processing or analytics dependency.

## Build, test, install

JDK 17 and Android SDK platform 34 are required; the Gradle wrapper is committed.

```bash
cd mie-android
./gradlew testDebugUnitTest   # 163 JVM unit tests over the engine, store, effects, editing, export, workflow and memory guards
./gradlew lintDebug           # Android lint (0 errors)
./gradlew assembleDebug       # app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

CI: `.github/workflows/mie-studio-android.yml` is the single Android gate (unit tests, lint,
APK, artifact upload). It replaced two overlapping workflows that built the same APK, and it
could not produce a single job until the job-level `${{ runner.temp }}` was moved into a step
(the `runner` context does not exist at job level, so the whole file failed to parse).

On-device acceptance is a separate, scripted run: `scripts/device_acceptance.sh` installs,
launches and captures evidence, and fails if the launch crashes. The manual walkthrough, the
memory limits the app enforces and the exact evidence each step must produce are in
`docs/control-plane/evidence/mie-studio-workstation-engine-01/DEVICE-ACCEPTANCE.md`.

## Primary workflow

1. New project.
2. Import audio or record a take (optionally with a count-in and the click).
3. Tap a lane to select the track and clip; move, trim, fade, split, duplicate or join it.
4. Play the mix, loop a section, zoom in on a phrase.
5. Open the **Mixer** for faders, pan, mute/solo and inserts.
6. "Finishing desk": read the analysis, apply suggestions or a profile, adjust the chain.
7. Render candidate, audition **Original** and **Candidate**, then approve or reject.
8. Export the approved WAV to Music, Downloads or a folder you choose; open or share it.
9. Reopen the project: the version, its settings, its export record and the export history are
   still there.

Where a master ends up:

- `Music/MIE Studio/` and `Download/MIE Studio/` through MediaStore — visible to any player and
  to `adb pull /sdcard/Music/MIE\ Studio/`.
- Any folder you pick with the system picker (Storage Access Framework).
- Before publishing, the staged file lives in
  `files/mie-studio/projects/<projectId>/pending-export/`; the pre-0.4 app-private export path
  `files/mie-studio/projects/<projectId>/exports/` still exists for the legacy code path and
  can be pulled with `adb exec-out run-as com.arkadia.mie.debug cat …`.

Version lineage is on the finishing desk: each version shows its source asset, the settings it
used, both analyses and its export record, and the export history lists every attempt with its
destination and verification result.

## Project layout

```
mie-android/app/src/main/java/com/arkadia/mie/
  MainActivity.kt        project browser
  StudioActivity.kt      timeline, transport, loop, click, count-in, clip editing, undo/redo
  MixerActivity.kt       channel strips, inserts, master, measured meters
  FinishingActivity.kt   analysis, chain controls, A/B, approve/reject, public export
  PublicExport.kt        MediaStore / Storage Access Framework publication with read-back
  MetronomePlayer.kt     synthesised click playback
  AudioDecoder.kt        file -> PCM16 WAV working copy (streamed, never buffered whole)
  PlaybackEngine.kt      AudioTrack streaming from a buffer or straight from a WAV file
  Recorder.kt            microphone -> WAV take
  WavFile.kt             streaming WAV writer used by the recorder
  ui/WaveformView.kt     zoomable timeline: lanes, clips, fades, loop, markers, playhead
  ui/UiKit.kt            shared styling and control builders
  ui/OperationPanel.kt   stage, elapsed time, progress bar and cancel for a running operation
  core/                  the engine: no Android framework imports, unit-tested on the JVM
    Operations.kt        operation stages, cancellation, journal and the memory budget
    Effects.kt           insert effects and the effect chain
    Editing.kt           clip editing, timing, markers and undo history
    Export.kt            destinations, naming, verification, publish state, history
    AnalysisDeep.kt      loudness timeline, tempo, key, phase, silence, narrative
    Metronome.kt         synthesised click and count-in
```

`core/` is deliberately pure Kotlin so the engine can be verified without a device; the app
layer holds the Android integration only.

## Limits of this MVP

- No stem separation, source separation, vocal restoration or generative replacement. Those
  need a licensed model that runs locally; nothing here pretends to do them.
- Loudness and true peak are estimates (BS.1770 K-weighting with a 4x oversampled true-peak
  estimate), not a certified EBU/ITU meter, and no LUFS target is enforced.
- No time-stretching, pitch shifting, automation lanes, MIDI, or a plugin host.
- Clip drag is not a free-hand gesture on the timeline: position and trim are set with sliders
  and the split/duplicate/join actions, which is deliberate for a phone screen.
- The reverb is a Schroeder comb/allpass network and the delay is a single tap with feedback:
  musical, deterministic and small, not a convolution engine.
- Tempo and key are estimates from signal periodicity and chroma; they report a confidence and
  are wrong on material with no clear pulse or with heavy inharmonic content.
- No VST3/desktop adapter: the engine is plain Kotlin and portable, but no desktop build ships.
- No cloud sync, accounts, sharing or publishing.
- Verified by unit tests and an APK build; **not** verified on a physical device or emulator in
  this environment (no `/dev/kvm`), so microphone capture, real codec decoding, output latency
  and the new operation panels remain unmeasured on hardware.
- The render still holds the source and the chain output at once (two copies of the take).
  That is inherent to processing the whole file in memory; what changed is that it is bounded,
  checked before allocation and refused with an explanation when it does not fit.
- The studio mix decodes every track on each edit. Correct, but slower than an incremental
  mix on large projects.
- 24-bit and float WAV are read; all writes are PCM16, and any sample the limiter has to hold at
  the ceiling is counted and reported rather than hidden.
