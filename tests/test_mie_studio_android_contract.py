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
