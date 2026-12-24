# MIE Studio — on-device acceptance runbook

Status: **NOT EXECUTED — BLOCKED in the implementation sandbox.**
This document defines the acceptance run and the evidence it must produce. It does not
claim a passing device run, and no device result may be recorded until a tester with a
physical device executes it.

Branch: `mie-studio/workstation-engine-2026-12-22` · app version 0.4.0 (versionCode 4)
Last measured JVM suite: **163 passed / 0 failed** (`./gradlew testDebugUnitTest` on the
reconciled tree).

## 1. Why it is blocked here

Two independent facts, each measured in the sandbox that produced this branch:

| check | command | result |
| --- | --- | --- |
| hardware acceleration | `ls -l /dev/kvm` | `No such file or directory` |
| CPU virtualisation flags | `grep -cE "vmx\|svm" /proc/cpuinfo` | `0` |
| emulator package | `ls $ANDROID_HOME/emulator/emulator` | absent (only `build-tools`, `cmdline-tools`, `platform-tools`, `platforms` are installed) |
| system image | `ls $ANDROID_HOME/system-images` | absent |

Without `/dev/kvm` and without `vmx`/`svm`, an x86_64 Android system image cannot boot in
usable time (the emulator refuses accelerated images and falls back to interpreter mode).
Recording a device result from an emulator that never booted would be fabricated evidence, so
this run is BLOCKED rather than PASS, FAILED or UNKNOWN.

## 2. What is already proven without a device

| property | evidence |
| --- | --- |
| the app compiles | `./gradlew assembleDebug` → BUILD SUCCESSFUL, `app-debug.apk` |
| analysis, effects, mixdown, finishing, export, persistence, version lineage | 163 JVM unit tests, 0 failures — the engine has no Android types, so its whole lifecycle is exercised on the JVM |
| the CI gate builds the APK on `main` | run `51660956313` (head `0ef4c4ef`): unit tests, APK build and artifact upload all success |
| the memory guard refuses rather than crashing | `AudioBudget` + `StreamingAndBudgetTest` + `DeviceBudgetTableTest` |

What those cannot prove: that the screens render correctly, that playback is audible, that the
microphone path works, and that the export lands where the UI says it does. That is what this
run is for.

## 3. Prepare

```bash
cd mie-android
./gradlew assembleDebug
export ANDROID_HOME=~/Android/Sdk            # or your SDK location
export PATH="$ANDROID_HOME/platform-tools:$PATH"
adb devices                                   # expect exactly one "device" line
```

On the phone: Settings → About → tap Build number seven times → Developer options → USB
debugging on. Accept the RSA prompt.

## 4. Automated half

```bash
scripts/device_acceptance.sh
```

It installs `app/build/outputs/apk/debug/app-debug.apk` (application id `com.arkadia.mie.debug`),
clears logcat, launches `MainActivity` with `am start -W`, writes a screenshot, dumps logcat and
**fails** if the launch log contains `FATAL EXCEPTION` or `ANR in`. It refuses to run when no
device is attached — verified in the sandbox, which produced:

```
device-acceptance: no device is attached: connect a phone with USB debugging enabled, accept the
RSA prompt, then confirm 'adb devices' lists it
```

## 5. Manual half — the acceptance walkthrough

Capture a screenshot at each numbered step into the same output directory. A step is only
"passed" if the capture exists and shows the described state.

| # | action | must observe | capture |
| --- | --- | --- | --- |
| 1 | Launch **MIE Studio** | project list renders; no dialog about storage | `01-projects.png` |
| 2 | **New project**, name it | project opens with an empty track list | `02-new-project.png` |
| 3 | **Import** a WAV (document picker) | track appears with name, duration, sample rate, channels | `03-import.png` |
| 4 | Inspect the waveform | real waveform drawn, not a flat placeholder | `04-waveform.png` |
| 5 | **Play** / pause / stop / seek | audio is audible, playhead tracks, seek lands where tapped | `05-playback.png` |
| 6 | **Record** a short take (allow the microphone permission) | new track appended; existing recording untouched | `06-record.png` |
| 7 | Trim / move the clip | waveform reflects the edit; source asset unchanged | `07-edit.png` |
| 8 | Open **Finishing** → **Analyse** | duration, sample rate, channels, peak, RMS, clipping; loudness labelled measured vs estimate | `08-analysis.png` |
| 9 | Apply the suggested chain; adjust gain / HPF / EQ / compressor / limiter / fades | parameters move, nothing is applied silently | `09-processing.png` |
| 10 | **Render candidate** → compare original vs candidate | both play; levels differ as the parameters imply | `10-compare.png` |
| 11 | **Approve** the candidate | version list shows source asset id, parameters, timestamp, approval | `11-approve.png` |
| 12 | **Export** the approved version | progress completes without an error dialog | `12-export.png` |
| 13 | Kill the app (swipe away), reopen | project and version history are intact | `13-reopen.png` |
| 14 | `scripts/device_acceptance.sh collect` | `project.json`, `assets/`, `candidates/`, `exports/` pulled off the device | `files.tar` |

Reject path: render a second candidate, **reject** it, and confirm in the collected
`project.json` that the rejection is recorded and the original asset hash is unchanged
(`verifyAssets` re-hashes it). Do this once; it is the invariant that matters most.

## 6. Memory limits the tester should expect

The engine refuses a take that cannot be rendered inside the app's heap instead of dying with
`OutOfMemoryError`. The refusal names the device's real capability, for example
*"this device can safely render about 2 min 51 s of 2-channel audio at 44100 Hz"*.

Heap limit → longest **stereo** 44.1 kHz take that can be rendered
(`budget = 0.6 × maxMemory`, render peak `= 2 × frames × channels × 4 bytes`; the numbers below
are asserted by `DeviceBudgetTableTest`, so this table cannot drift from the code):

| app heap | budget | longest stereo take |
| --- | --- | --- |
| 192 MiB | 115.2 MB | 171 s (2 min 51 s) |
| 256 MiB | 153.6 MB | 228 s (3 min 48 s) |
| 512 MiB | 307.2 MB | 456 s (7 min 36 s) |

A mono take may be about twice as long — *about*, not exactly: frames are truncated per channel
count before the division into seconds, so mono can land one second above twice the stereo figure
(measured at 512 MiB: 913 s against 2 × 456 s). Read the device's own heap with:

```bash
adb shell getprop dalvik.vm.heapsize           # per-app heap, e.g. 512m
adb shell dumpsys meminfo com.arkadia.mie.debug | head -20
```

If a tester's take is refused, that is the guard working, not a defect: the refusal text says how
long a take fits, and trimming or splitting is the intended response.

## 7. Where exports live, and how to inspect lineage

Inside app-private storage, per project:

```
files/<projectId>/project.json          metadata, written atomically
files/<projectId>/assets/<assetId>.<ext>      immutable originals
files/<projectId>/candidates/<versionId>.wav  rendered candidates
files/<projectId>/exports/<versionId>.wav     verified exports
```

`scripts/device_acceptance.sh collect` copies that tree out with
`adb exec-out run-as com.arkadia.mie.debug sh -c 'cd files && tar -cf - .'` (`run-as` works because
the debug build is debuggable). Lineage for each version is in `project.json`: source asset id,
processing parameters, processing order, creation timestamp, analysis measurements, approval or
rejection state and export metadata.

## 8. Exit criteria

The run passes only when every row in §5 has its capture, §5's reject path shows an unchanged
original hash, and `logcat-after-launch.txt` contains no `FATAL EXCEPTION`. Attach the capture
directory to the PR that records the result. Until then the on-device status of MIE Studio 0.4.0
is **NOT ACCEPTED**, and this document is the definition of done rather than evidence of it.

## 9. Known limitations of this run

- No instrumentation (`androidTest`) sources exist yet; this run is a scripted manual pass, so it
  produces screenshots and logcat, not assertions.
- The run needs one debuggable build; `run-as` collection does not work on a release build.
- Bluetooth and USB-audio routing are not covered.
