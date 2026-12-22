# MIE Studio for Android

MIE Studio is a local-first Android music workstation with an integrated intelligent
finishing engine. An artist imports or records a take, works with it on a timeline,
analyses it, improves it with real DSP, auditions the result against the original,
approves a version and exports a verified WAV.

Standalone app, separate from Sonata and from the historical Musical Intention Engine
instrument prototype.

## What works today (0.2.0)

**Workstation**

- Project browser: create, rename, reopen, delete. Projects and their tracks survive an
  application restart.
- Import audio through Android's document picker. WAV (PCM 8/16/24/32-bit and float) is read
  by the app's own codec; other containers are decoded by the platform codec (AAC/M4A, MP3,
  OGG/Opus, FLAC on devices that ship those decoders). Unsupported or truncated files are
  rejected with a message, never replaced by silence.
- Record the microphone to a PCM16 WAV take. A take is only registered as an asset after its
  header has been finalised, so an interrupted recording cannot overwrite anything.
- Timeline: real min/max waveform envelopes per track, tap a lane to select it, tap to seek.
- Transport: play, pause, stop, seek. The audible mix is rendered from the project state, so
  mute, solo, gain, offset and trim are heard.
- Non-destructive editing per track: gain, position on the timeline, trim start and trim end.

**Finishing engine** (`com.arkadia.mie.core`)

- Analysis: duration, sample rate, channel count, peak, RMS, crest factor, clipping count and
  percentage, DC offset, spectral centroid, low/mid/high band energy split, noise floor,
  stereo correlation. Integrated loudness (BS.1770 K-weighting) and true peak are reported
  separately and labelled **estimated**, because they are not a certified meter.
- Processing chain, in fixed and reported order: DC offset removal -> input gain -> high-pass ->
  low shelf -> presence peak -> high shelf -> compressor -> output gain -> fade in -> fade out ->
  look-ahead limiter.
- Deterministic: the same source and settings produce the same bytes, verified by test.
- Advice: a deterministic rule engine reads the measurements and explains what it found and
  what it suggests. Four starting profiles (balanced, vocal, rap, acoustic) are implemented
  and tested, and each suggestion reports the measurement that produced it.
- A/B audition of original versus candidate, explicit approve/reject, version history with
  lineage, and WAV export of an approved version with a re-read verification pass.

## Human authority and source integrity

- Imported and recorded originals are immutable. Processing reads a working copy and writes a
  new candidate file; no code path rewrites an asset.
- A candidate must be approved before it can be exported. Rejection keeps the original, the
  candidate and every earlier version.
- Every version records its source asset, the settings used, the stage order, both analyses,
  the approval state and (after export) the exported file's size and SHA-256.
- There is no network permission, account, upload, cloud processing or analytics dependency.

## Build, test, install

JDK 17 and Android SDK platform 34 are required; the Gradle wrapper is committed.

```bash
cd mie-android
./gradlew testDebugUnitTest   # 85 JVM unit tests over the engine, store and workflow
./gradlew lintDebug           # Android lint (0 errors)
./gradlew assembleDebug       # app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

CI: `.github/workflows/mie-studio-android.yml` is the single Android gate (unit tests, lint,
APK, artifact upload). It replaced two overlapping workflows that built the same APK.

## Primary workflow

1. New project.
2. Import audio or record a take.
3. Tap the lane to select it, then edit gain / position / trim.
4. Play the mix, tap the timeline to seek.
5. "Finishing desk": read the analysis, apply suggestions or a profile, adjust the chain.
6. Render candidate, audition **Original** and **Candidate**, then approve or reject.
7. Export the approved WAV, then reopen the project: the version, its settings and its export
   record are still there.

Exports live in the app-private directory
`/data/data/com.arkadia.mie.debug/files/mie-studio/projects/<projectId>/exports/`. There is no
public-storage write, so no storage permission is requested. To pull an export off a device:

```bash
adb shell run-as com.arkadia.mie.debug ls files/mie-studio/projects
adb exec-out run-as com.arkadia.mie.debug cat files/mie-studio/projects/<projectId>/exports/<file>.wav > take.wav
```

## Project layout

```
mie-android/app/src/main/java/com/arkadia/mie/
  MainActivity.kt        project browser
  StudioActivity.kt      timeline, transport, import, recording, track editing
  FinishingActivity.kt   analysis, chain controls, A/B, approve/reject, export
  AudioDecoder.kt        file -> float buffer (WAV codec, else platform codec)
  PlaybackEngine.kt      AudioTrack streaming with position tracking
  Recorder.kt            microphone -> WAV take
  WavFile.kt             streaming WAV writer used by the recorder
  ui/WaveformView.kt     timeline lanes, envelopes, playhead, seek/select
  ui/UiKit.kt            shared styling and control builders
  core/                  the engine: no Android framework imports, unit-tested on the JVM
```

`core/` is deliberately pure Kotlin so the engine can be verified without a device; the app
layer holds the Android integration only.

## Limits of this MVP

- No stem separation, source separation, vocal restoration or generative replacement. Those
  need a licensed model that runs locally; nothing here pretends to do them.
- Loudness and true peak are estimates (BS.1770 K-weighting with a 4x oversampled true-peak
  estimate), not a certified EBU/ITU meter, and no LUFS target is enforced.
- No time-stretching, pitch shifting, automation lanes, MIDI, or a plugin host.
- No VST3/desktop adapter: the engine is plain Kotlin and portable, but no desktop build ships.
- No cloud sync, accounts, sharing or publishing.
- Verified by unit tests and an APK build; **not** verified on a physical device or emulator in
  this environment (no `/dev/kvm`), so microphone capture, real codec decoding and output
  latency remain unmeasured on hardware.
- 24-bit and float WAV are read; all writes are PCM16, and any sample the limiter has to hold at
  the ceiling is counted and reported rather than hidden.
