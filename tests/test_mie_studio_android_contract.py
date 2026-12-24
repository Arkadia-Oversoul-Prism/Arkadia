"""Boundary guard for the MIE Studio Android workstation (`mie-android/`).

Three properties are asserted, each of which a future change could silently undo:

1. **The app stays local-first.** The manifest may ask for the microphone; it must not
   ask for `INTERNET` or external-storage permissions. A workstation that can upload a
   recording is a different product, and the permission is easy to add without noticing.

2. **One gate builds one app.** The repository carried two overlapping workflows that
   built the same APK with the same Gradle tasks, one of them on every `feature/**`
   push with no path filter. A branch must be verified by exactly one Android gate,
   that gate must run the unit tests, the static analysis and the APK build, and it
   must be dispatchable so its evidence can bind to an exact revision.

3. **The engine stays separable from the UI.** The processing/analysis modules live in
   `com.arkadia.mie.core` and are covered by JVM unit tests. The engine is the part a
   reviewer can verify without a device, so it must keep existing as a testable unit
   rather than dissolving into activity code.

4. **A long operation reports, can be cancelled, and never silently closes the screen.**
   Measured on a device: rendering a take dropped the artist back to the project list.
   The cause was an OutOfMemoryError, which is an `Error` — invisible to `catch
   (Exception)` — raised because the render held several full-length copies of the audio.
   The guards below pin the properties that replaced it: every long operation has a stage
   machine, failures are caught as `Throwable`, the finishing desk does not navigate away
   on failure, and audio is streamed from disk instead of being held in memory.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "mie-android"
MANIFEST = ANDROID / "app" / "src" / "main" / "AndroidManifest.xml"
CORE = ANDROID / "app" / "src" / "main" / "java" / "com" / "arkadia" / "mie" / "core"
CORE_TESTS = ANDROID / "app" / "src" / "test" / "java" / "com" / "arkadia" / "mie" / "core"
WORKFLOWS = ROOT / ".github" / "workflows"

OPERATIONS = CORE / "Operations.kt"

_ENGINE_MODULES = [
    "AudioBuffer.kt",
    "WavCodec.kt",
    "Biquad.kt",
    "Dynamics.kt",
    "ProcessingChain.kt",
    "Fft.kt",
    "Analysis.kt",
    "Finishing.kt",
    "Mixdown.kt",
    "Project.kt",
    "ProjectStore.kt",
    "Operations.kt",
    "Effects.kt",
    "Editing.kt",
    "Export.kt",
    "AnalysisDeep.kt",
    "Metronome.kt",
]


def _manifest_text() -> str:
    return MANIFEST.read_text(encoding="utf-8")


def _workflows() -> dict[str, dict]:
    loaded: dict[str, dict] = {}
    for path in sorted(WORKFLOWS.glob("*.yml")):
        loaded[path.name] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return loaded


def _scripts(workflow: dict) -> list[str]:
    scripts: list[str] = []
    for job in (workflow.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            run = step.get("run")
            if isinstance(run, str):
                scripts.append(run)
    return scripts


def _builds_mie_android(workflow: dict) -> bool:
    """Whether a workflow compiles the `mie-android` app.

    Matched on the Gradle invocation plus the module directory, so a workflow that
    merely mentions the path in a comment is not counted.
    """
    for script in _scripts(workflow):
        if "mie-android" not in script:
            continue
        if re.search(r"(?:\./)?gradlew?\s+(?:assembleDebug|testDebugUnitTest|lintDebug)", script):
            return True
        if re.search(r"working-directory:\s*mie-android", script):
            return True
    # `working-directory` is a step key, not part of `run`; check it explicitly.
    for job in (workflow.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            if step.get("working-directory") == "mie-android" and isinstance(step.get("run"), str):
                return True
    return False


# ---------------------------------------------------------------------------
# 1. Local-first permissions
# ---------------------------------------------------------------------------


def test_microphone_permission_is_declared():
    # Negative control for the assertion below: a manifest with no permissions at all
    # would pass the "no network" check while being unable to record.
    assert "android.permission.RECORD_AUDIO" in _manifest_text()


def test_app_does_not_ask_for_network_or_shared_storage():
    manifest = _manifest_text()
    for forbidden in (
        "android.permission.INTERNET",
        "android.permission.WRITE_EXTERNAL_STORAGE",
        "android.permission.READ_EXTERNAL_STORAGE",
        "android.permission.ACCESS_NETWORK_STATE",
    ):
        assert forbidden not in manifest, (
            f"{forbidden} is declared in the MIE Studio manifest; the workstation is "
            "local-first and must not gain a network or shared-storage surface"
        )


def test_every_screen_is_declared_with_exactly_one_launcher():
    manifest = _manifest_text()
    for activity in ("MainActivity", "StudioActivity", "FinishingActivity"):
        assert f'android:name=". {activity}"'.replace(". ", ".") in manifest, activity
    assert manifest.count("android.intent.category.LAUNCHER") == 1


def test_build_output_is_not_stageable():
    """A 2.6 MB APK and a Gradle cache must not be committable.

    The ignore rule and the tracked wrapper are asserted together: the wrapper has to
    stay tracked (the gate runs it), which makes "ignore the whole directory" wrong.
    """
    import subprocess

    def ignored(path: str) -> bool:
        result = subprocess.run(
            ["git", "check-ignore", "--no-index", "-q", path],
            cwd=ROOT,
            capture_output=True,
        )
        return result.returncode == 0

    for path in (
        "mie-android/app/build/outputs/apk/debug/app-debug.apk",
        "mie-android/.gradle/8.4/fileHashes.bin",
        "mie-android/local.properties",
    ):
        assert ignored(path), f"{path} must not be stageable"
    assert not ignored("mie-android/gradlew"), "the Gradle wrapper must stay tracked"
    assert not ignored("mie-android/app/src/main/java/com/arkadia/mie/core/WavCodec.kt")


# ---------------------------------------------------------------------------
# 2. One gate builds one app
# ---------------------------------------------------------------------------


def test_exactly_one_workflow_builds_the_mie_android_app():
    builders = [name for name, workflow in _workflows().items() if _builds_mie_android(workflow)]
    assert builders == ["mie-studio-android.yml"], (
        "the mie-android app must be built by exactly one workflow; found "
        f"{builders}. Duplicate build workflows were consolidated because a push "
        "started the same APK build twice and the two could disagree about which "
        "revision was verified."
    )


def test_the_gate_runs_tests_lint_and_the_apk_build():
    workflow = _workflows()["mie-studio-android.yml"]
    joined = "\n".join(_scripts(workflow))
    assert "testDebugUnitTest" in joined, "the gate must run the JVM unit tests"
    assert "lintDebug" in joined, "the gate must run static analysis"
    assert "assembleDebug" in joined, "the gate must produce the debug APK"
    # The wrapper pins the Gradle version; a bare `gradle` would float with the runner.
    assert "./gradlew" in joined, "the gate must use the committed Gradle wrapper"
    assert re.search(r"^\s*gradle\s+", joined, re.MULTILINE) is None, (
        "the gate must not invoke a runner-provided `gradle` binary"
    )


def test_the_gate_selects_the_tree_it_builds_and_itself():
    workflow = _workflows()["mie-studio-android.yml"]
    trigger = workflow.get(True, workflow.get("on")) or {}
    for event in ("push", "pull_request"):
        paths = trigger[event]["paths"]
        assert "mie-android/**" in paths, f"{event} must be selected by the app tree"
        assert ".github/workflows/mie-studio-android.yml" in paths, (
            f"{event} must be selected by the gate's own file"
        )
    assert trigger["push"]["paths"] == trigger["pull_request"]["paths"], (
        "an asymmetric push/pull_request filter is a masking hole"
    )
    assert "workflow_dispatch" in trigger, "the gate must be re-runnable against an exact revision"


def test_the_gate_is_selected_on_the_implementation_branch_namespace():
    # The workstation branch must actually run its own gate; a filter that only names
    # `feature/**` leaves `mie-studio/**` branches unverified.
    trigger = _workflows()["mie-studio-android.yml"]
    trigger = trigger.get(True, trigger.get("on")) or {}
    assert "mie-studio/**" in trigger["push"]["branches"]


# ---------------------------------------------------------------------------
# 3. The engine stays a testable unit
# ---------------------------------------------------------------------------


def test_engine_modules_are_present_and_testable_without_a_device():
    missing = [name for name in _ENGINE_MODULES if not (CORE / name).is_file()]
    assert missing == [], f"engine modules are missing: {missing}"
    test_files = sorted(p.name for p in CORE_TESTS.glob("*Test.kt"))
    assert len(test_files) >= 8, f"expected the engine to be covered by unit tests, found {test_files}"
    # The engine must not reach for Android framework classes, or it could not be
    # verified by the JVM suite the gate runs.
    for module in _ENGINE_MODULES:
        source = (CORE / module).read_text(encoding="utf-8")
        assert "import android." not in source, (
            f"{module} imports an Android framework class; the engine must stay pure "
            "Kotlin so the unit tests can execute it"
        )


def test_the_engine_never_writes_to_an_imported_original():
    """The immutability invariant, asserted at the one place that could break it.

    `ProjectStore` is the only writer. An asset may be written once, during import, and
    only through a partial file that is renamed into place. Every other write path
    targets a candidate, an export or the project metadata.
    """
    source = (CORE / "ProjectStore.kt").read_text(encoding="utf-8")
    assert "fun exportVersion(" in source
    assert "acceptVersion(" in source and "rejectVersion(" in source
    assert "fun verifyAssets(" in source, "exports are only trustworthy if they are verified"

    stream_writes = re.findall(r"FileOutputStream\(([^)]*)\)", source)
    assert len(stream_writes) == 2, (
        "expected exactly two stream writes (the import copy and the metadata commit), "
        f"found {stream_writes}"
    )
    assert "partial" in stream_writes[0], (
        "the import copy must be written to a partial file and renamed, so an interrupted "
        "import cannot leave a truncated file in place of an asset"
    )
    assert "temp" in stream_writes[1], "project metadata must be committed atomically"

    # A recorded take must never overwrite an existing asset.
    assert "copyTo(target, overwrite = false)" in source, (
        "registering a recording must not overwrite an existing asset"
    )


# ---------------------------------------------------------------------------
# 4. Long operations are reported, cancellable and never navigate away
# ---------------------------------------------------------------------------

APP_SOURCES = ANDROID / "app" / "src" / "main" / "java" / "com" / "arkadia" / "mie"


def _app_source(name: str) -> str:
    return (APP_SOURCES / name).read_text(encoding="utf-8")


def test_every_long_operation_has_a_stage_machine():
    source = OPERATIONS.read_text(encoding="utf-8")
    for stage in ("ImportStage", "AnalysisStage", "RenderStage", "OperationProgress"):
        assert stage in source, f"{stage} is missing from the operation model"
    # Import must expose the stages the UI reports, in order, ending in COMPLETE.
    for stage in (
        "PICKING",
        "READING",
        "DECODING",
        "COPYING",
        "SAVING",
        "WAVEFORM_PREPARATION",
        "COMPLETE",
    ):
        assert stage in source, f"import stage {stage} is not modelled"
    # A fraction must be optional: a percentage may only be shown when it is measurable.
    assert "val fraction: Double?" in source, (
        "progress must allow an indeterminate state instead of inventing a percentage"
    )


def test_operations_are_cancellable_and_the_cancel_is_cooperative():
    source = OPERATIONS.read_text(encoding="utf-8")
    assert "class Cancellation" in source and "fun check()" in source
    assert "class OperationCancelled" in source
    assert "class OperationGate" in source, "duplicate imports must be prevented by a guard"


def test_audio_is_streamed_rather_than_held_in_memory():
    """A second full-length copy of a take is what killed the render on a device."""
    codec = (CORE / "WavCodec.kt").read_text(encoding="utf-8")
    assert "class WavStream" in codec, "playback needs a streaming reader"
    assert "class Pcm16Writer" in codec, "decoding must stream to disk, not accumulate chunks"

    decoder = _app_source("AudioDecoder.kt")
    assert "Pcm16Writer(" in decoder, "the platform decoder must write straight to the work file"
    assert "ArrayList<FloatArray>" not in decoder, (
        "accumulating decoded chunks in memory is the allocation pattern that ran the "
        "device out of memory"
    )

    playback = _app_source("PlaybackEngine.kt")
    assert "fun loadFile(" in playback, "A/B auditioning must stream from disk"
    assert "openStream(" in playback

    finishing = _app_source("FinishingActivity.kt")
    assert "candidateBuffer" not in finishing and "sourceBuffer" not in finishing, (
        "the finishing desk must not hold decoded audio while the screen is open"
    )


def test_a_failed_render_is_reported_and_never_closes_the_screen():
    finishing = _app_source("FinishingActivity.kt")
    # `catch (Exception)` cannot see an OutOfMemoryError; the render path must catch Throwable.
    assert finishing.count("catch (e: Throwable)") >= 3, (
        "the finishing desk must catch Throwable so an Error becomes a message, not a crash"
    )
    assert "is OutOfMemoryError" in finishing, (
        "an out-of-memory failure needs its own actionable message"
    )
    # The only finish() calls allowed are the two explicit "missing extra" exits and the
    # back button. Anything in the render path that closes the screen is the defect.
    render_section = finishing[finishing.index("private fun renderCandidateNow"):]
    assert "finish()" not in render_section, (
        "a render must never navigate away: the failure is reported in place"
    )
    assert "renderPanel.finish(" in finishing, "render state must be surfaced to the artist"


def test_render_refuses_work_the_device_cannot_hold():
    store = (CORE / "ProjectStore.kt").read_text(encoding="utf-8")
    assert "AudioBudget.fits(" in store, (
        "the render must check the memory budget before allocating"
    )
    assert "budgetBytes" in store
    operations = OPERATIONS.read_text(encoding="utf-8")
    assert "fun refusal(" in operations, "the refusal must explain what does fit"
    assert "Trim the take" in operations


def test_interrupted_work_is_recovered_and_reported_honestly():
    store = (CORE / "ProjectStore.kt").read_text(encoding="utf-8")
    assert "fun recoverInterruptedWork(" in store
    assert "fun cachedAnalysis(" in store and "ANALYZER_VERSION" in store, (
        "analysis may be reused only while the source and the analyser version are unchanged"
    )
    finishing = _app_source("FinishingActivity.kt")
    assert "takeInterrupted()" in finishing, (
        "an interrupted render must be reported once, and never as a success"
    )


def test_the_workstation_asks_for_the_heap_an_audio_app_needs():
    assert 'android:largeHeap="true"' in _manifest_text(), (
        "audio editing holds real buffers; the manifest must request the larger heap"
    )


# ---------------------------------------------------------------------------
# 5. A master is only "exported" when it is readable at a destination
# ---------------------------------------------------------------------------


def test_export_publishes_through_a_pending_row_and_reads_it_back():
    """The export must verify what landed, not what it handed to a stream.

    Measured on the 0.3.0 build: an export wrote into app-private storage, so a finished
    master was unreachable from any player. The 0.4.0 path publishes to MediaStore or a
    user-chosen document, and a publish is only recorded when the bytes read back hash to
    the staged master.
    """
    publish = _app_source("PublicExport.kt")
    assert "MediaStore.Audio.Media.IS_PENDING" in publish, (
        "a MediaStore write must be pending until the bytes are verified, so an "
        "incomplete export is never visible to a media player"
    )
    assert "ExportVerifier.verify(" in publish, "the published file must be verified"
    assert "sha256(copy) != sha256(staged)" in publish, (
        "the bytes read back from the destination must match the staged master"
    )
    assert "resolver.delete(uri" in publish and "DocumentsContract.deleteDocument" in publish, (
        "a failed publish must remove the partial row/document instead of leaving it behind"
    )
    assert "WRITE_EXTERNAL_STORAGE" not in _manifest_text(), (
        "public export must use scoped storage, not a broad storage permission"
    )


def test_a_published_export_record_requires_a_uri_and_a_verified_file():
    """Negative control: the store must refuse to *record* an unverified publish.

    Without this, a caller could mark an export published with no destination and the
    version history would claim a master that does not exist.
    """
    source = (CORE / "ProjectStore.kt").read_text(encoding="utf-8")
    assert "fun prepareExport(" in source and "fun recordExport(" in source, (
        "export must be split into staging and recording, so the platform owns publication"
    )
    assert "A published export needs the URI it was published to" in source
    assert "A published export needs a file that verified" in source
    assert "ExportVerifier.verify(" in source, "the staged master must be verified before recording"
    # The record must carry where it went, so history can be audited after the fact.
    for field in ("destination", "uri", "displayPath", "verified", "state"):
        assert f"val {field}:" in (CORE / "Export.kt").read_text(encoding="utf-8") or field in source


def test_the_project_schema_is_versioned_and_migrates():
    project = (CORE / "Project.kt").read_text(encoding="utf-8")
    assert "arkadia.mie.project/2" in project, "the current schema must be named explicitly"
    assert "SCHEMA_V1" in project and "Clip.legacy(" in project, (
        "a version-1 project must be migrated into clips rather than refused"
    )
    assert "internal data class Clip(" in project, "edits are expressed on clips"
    assert "internal data class Marker(" in project, "song markers are part of the project"


def test_the_workstation_has_a_mixer_and_a_click_and_both_are_registered():
    assert 'android:name=".MixerActivity"' in _manifest_text(), "the mixer screen must be declared"
    mixer = _app_source("MixerActivity.kt")
    assert "EffectChain" in mixer or "EffectSetting" in mixer, "the mixer must edit real inserts"
    assert "Mixdown.renderWithReport(" in mixer, (
        "mixer meters must come from a render, not from an animation"
    )
    click = _app_source("MetronomePlayer.kt")
    assert "AudioTrack" in click, "the click must actually play"
    assert "Metronome" in click
    studio = _app_source("StudioActivity.kt")
    for action in ("Editing.splitAt(", "Editing.duplicateClip(", "Editing.joinAdjacent(", "history.undo("):
        assert action in studio, f"the studio must wire {action}"


def test_the_gate_is_parseable_and_does_not_use_out_of_scope_contexts():
    """A workflow GitHub cannot parse produces no job at all.

    Measured on 2026-12-22: this gate declared `ANDROID_HOME: ${{ runner.temp }}/android-sdk`
    in a **job-level** `env:`, where the `runner` context does not exist. Every run of the
    workflow since it was merged failed at startup with no jobs and no step logs, so the
    "single canonical Android gate" executed nothing on any revision — including `main` —
    while every source-level assertion above still passed. `gh workflow run` reported it
    as `failed to parse workflow: Unrecognized named-value: 'runner'`.

    The contexts unavailable at job level (`runner`, `steps`, `job`, `strategy`, `matrix`,
    `needs` before dependency resolution is safe) must not appear there.
    """
    workflow = _workflows()["mie-studio-android.yml"]
    forbidden = re.compile(r"\$\{\{\s*(runner|steps|job|strategy|matrix)\.")
    offenders = []
    for job_id, job in (workflow.get("jobs") or {}).items():
        for key, value in ((job.get("env") or {}) if isinstance(job.get("env"), dict) else {}).items():
            if isinstance(value, str) and forbidden.search(value):
                offenders.append(f"jobs.{job_id}.env.{key}={value!r}")
    assert offenders == [], (
        "job-level env cannot use these contexts; move the value into a step and export it "
        f"through $GITHUB_ENV: {offenders}"
    )
    # The SDK root must still reach the Gradle steps, or the build silently uses a
    # runner-provided SDK that the gate never provisioned.
    joined = "\n".join(_scripts(workflow))
    assert "ANDROID_HOME=" in joined and "$GITHUB_ENV" in joined, (
        "the gate must export ANDROID_HOME from the provisioning step"
    )
