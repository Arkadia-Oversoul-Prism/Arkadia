# MIE Studio for Android

Standalone Android-first music studio, separate from Sonata and the existing Musical Intention Engine instrument prototype.

## MVP 0.1.0
- Native Kotlin app for Android 10+ (API 29+).
- Local project workspace and append-only source library.
- Import audio through Android's document picker; imported bytes are copied into app-private project storage.
- Record microphone input as PCM16 mono WAV at 44.1 kHz.
- Select and play imported or recorded tracks.
- No network permission, account, cloud upload, or analytics dependency.

## Human authority and source integrity
Imported and recorded source files are never overwritten by this MVP. There is no destructive processing or automatic release. Future processing must create separately versioned candidates with lineage; final export must require explicit human audition and approval. Generative vocal replacement and external services remain disabled.

## Build
Use Gradle 8.4 with JDK 17 and Android SDK platform 34:
`gradle testDebugUnitTest assembleDebug --no-daemon`

## Next increments
1. Multiple named projects and session restore.
2. Waveform display, clip arrangement, trim and non-destructive edits.
3. Loudness, true-peak and clipping analysis with method/limitations.
4. Versioned gain, EQ, compression, reverb and limiter graph.
5. Human-approved verified WAV export and artifact lineage.
6. Shared audio-engine boundary and separate desktop VST3 adapter for FL Studio.

This is a capture/import/playback foundation, not yet a full multitrack DAW or mastering suite. Physical-device recording, latency and codec tests remain required.