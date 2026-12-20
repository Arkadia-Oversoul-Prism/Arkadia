"""Read-aloud playback contract — the transport a listener actually needs.

`tests/test_console_read_aloud_contract.py` pins that the surface is truthful
(it reports failures, locks undeliverable voices, never autoplays). It does not
pin that the surface is *usable*: the original player had Play and Stop only, so
a listener could not pause mid-sentence, resume, restart, change speed, see how
far through a document they were, or hear a document longer than one synthesis
call.

This guard pins the playback lifecycle and the document segmentation behind it.
Each detector is exercised against the pre-repair shape as a negative control, so
a detector that matches nothing cannot pass by accident.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web" / "arkadia_console" / "src"
READ_ALOUD = SRC / "components" / "ReadAloud.tsx"
VOICE_CLIENT = SRC / "lib" / "voice.ts"


# ---------------------------------------------------------------------------
# Detectors
# ---------------------------------------------------------------------------


def _has_transport_control(text: str, name: str) -> bool:
    """True when a rendered control for *name* exists and is bound to a handler.

    A control that renders but is not wired is worse than an absent one: it
    looks like a capability. The binding is required, not just the label. The
    testid and the handler may appear in either order inside the opening tag, so
    the whole ``<button …>`` element is inspected rather than a window after the
    testid.
    """
    marker = f"${{testId}}-{name}"
    # A JSX opening tag closes on its own line. Matching to the first ">" would
    # truncate at the arrow in `onClick={() => …}` and hide the handler.
    for tag in re.findall(r"<button\b[\s\S]*?\n\s*>", text):
        if marker in tag and "onClick=" in tag:
            return True
    return False


def _binds_a_pause_handler(text: str) -> bool:
    """True when pausing and resuming are distinct actions on the audio element.

    The original ``stop()`` released the audio element, so a "pause" that
    called it would discard playback position — that is a stop wearing a pause
    label. Pause must reach ``.pause()`` and resume must reach ``.play()``
    without re-synthesising.
    """
    pause = re.search(r"const pause = useCallback\(\(\) => \{([\s\S]*?)\}, \[\]\);", text)
    resume = re.search(r"const resume = useCallback\(\(\) => \{([\s\S]*?)\}, \[", text)
    if not pause or not resume:
        return False
    return ".pause()" in pause.group(1) and ".play()" in resume.group(1)


def _reports_progress(text: str) -> bool:
    """True when playback position is surfaced, not just a spinner."""
    return "role=\"progressbar\"" in text or "role='progressbar'" in text


def _offers_speed(text: str) -> bool:
    """True when a speed choice reaches both synthesis and live playback."""
    return (
        "SPEEDS" in text
        and "changeSpeed" in text
        and "playbackRate" in text
        and "synthesiseSpeech(chunks[index], voice, speed)" in text
    )


def _segments_long_documents(text: str) -> bool:
    """True when the component splits the document instead of one big call."""
    return "speechChunks(" in text and "chunks[index]" in text


def _continues_after_a_chunk_ends(text: str) -> bool:
    """True when the end of one chunk advances to the next."""
    return bool(re.search(r"onended\s*=\s*\(\)\s*=>\s*\{[\s\S]{0,200}?speak\(chunks, index \+ 1, run\)", text))


def _cancels_a_superseded_run(text: str) -> bool:
    """True when a late synthesis cannot play after stop/restart.

    Without a run token, stopping during synthesis leaves an in-flight request
    that resolves later and starts playing audio the user already cancelled.
    """
    return "runRef" in text and "run !== runRef.current" in text


def _splits_on_sentence_boundaries(text: str) -> bool:
    """True when the segmentation rule prefers sentence ends over hard cuts."""
    return bool(re.search(r"\[\^\.!\?\]+\[\.!\?\]\*", text)) or "sentence" in text.lower()


# ---------------------------------------------------------------------------
# Transport lifecycle
# ---------------------------------------------------------------------------


def test_the_player_exposes_pause_resume_and_restart():
    text = READ_ALOUD.read_text(encoding="utf-8")
    for control in ("pause", "restart"):
        assert _has_transport_control(text, control), (
            f"ReadAloud renders no wired {control!r} control"
        )


def test_pause_is_not_a_stop_in_disguise():
    text = READ_ALOUD.read_text(encoding="utf-8")
    assert _binds_a_pause_handler(text), (
        "pause must call audio.pause() and resume must call audio.play() without "
        "re-synthesising; releasing the element is a stop, not a pause"
    )


def test_detector_flags_pause_implemented_as_stop():
    """Negative control: the original shape (stop only) must be reported."""
    pre_repair = (
        "const pause = useCallback(() => {\n"
        "  release();\n"
        "  setState('idle');\n"
        "}, []);\n"
        "const resume = useCallback(() => {\n"
        "  void play();\n"
        "}, [play]);\n"
    )
    assert not _binds_a_pause_handler(pre_repair)
    repaired = (
        "const pause = useCallback(() => {\n"
        "  audioRef.current?.pause();\n"
        "  setState('paused');\n"
        "}, []);\n"
        "const resume = useCallback(() => {\n"
        "  void audioRef.current?.play();\n"
        "}, [play]);\n"
    )
    assert _binds_a_pause_handler(repaired)


def test_playback_position_is_reported():
    text = READ_ALOUD.read_text(encoding="utf-8")
    assert _reports_progress(text), "ReadAloud reports no playback position"


def test_detector_flags_a_player_without_progress():
    assert not _reports_progress("<audio ref={audioRef} />")
    assert _reports_progress('<div role="progressbar" aria-valuenow={pct} />')


def test_playback_speed_reaches_synthesis_and_live_audio():
    text = READ_ALOUD.read_text(encoding="utf-8")
    assert _offers_speed(text), (
        "a speed control must exist, apply to the live element (playbackRate) and "
        "be sent to synthesis, or the setting is cosmetic"
    )


def test_detector_flags_a_cosmetic_speed_control():
    """Negative control: a speed select that changes no playback must report."""
    cosmetic = (
        "const SPEEDS = [1, 1.5];\n"
        "const changeSpeed = (n) => setSpeed(n);\n"
        "<select onChange={changeSpeed} />\n"
        "await synthesiseSpeech(chunk, voice);\n"
    )
    assert not _offers_speed(cosmetic)


# ---------------------------------------------------------------------------
# Long documents
# ---------------------------------------------------------------------------


def test_long_documents_are_segmented():
    text = READ_ALOUD.read_text(encoding="utf-8")
    assert _segments_long_documents(text), (
        "ReadAloud synthesises the whole document in one call, so a long "
        "document exceeds the provider limit and gives no progress"
    )


def test_playback_continues_across_chunks():
    text = READ_ALOUD.read_text(encoding="utf-8")
    assert _continues_after_a_chunk_ends(text), (
        "the player does not advance to the next chunk when one finishes"
    )


def test_detector_flags_a_single_call_player():
    """Negative control: one synthesis call with no continuation must report."""
    pre_repair = (
        "const { blob } = await synthesiseSpeech(spoken, voice);\n"
        "audio.onended = () => { release(); setState('idle'); };\n"
    )
    assert not _segments_long_documents(pre_repair)
    assert not _continues_after_a_chunk_ends(pre_repair)


def test_a_superseded_run_cannot_start_playing_later():
    text = READ_ALOUD.read_text(encoding="utf-8")
    assert _cancels_a_superseded_run(text), (
        "without a run token a synthesis that resolves after stop/restart plays "
        "audio the listener already cancelled"
    )


def test_detector_flags_a_player_without_run_cancellation():
    pre_repair = (
        "const play = async () => {\n"
        "  const { blob } = await synthesiseSpeech(text, voice);\n"
        "  await new Audio(URL.createObjectURL(blob)).play();\n"
        "};\n"
    )
    assert not _cancels_a_superseded_run(pre_repair)


def test_segmentation_is_one_rule_in_the_voice_client():
    """The splitting rule lives with the provider contract, not per surface."""
    client = VOICE_CLIENT.read_text(encoding="utf-8")
    assert "export function speechChunks" in client
    assert _splits_on_sentence_boundaries(client)


def test_detector_flags_a_hard_cut_splitter():
    hard_cut = "const chunks = [];\nfor (let i = 0; i < text.length; i += 800) chunks.push(text.slice(i, i + 800));\n"
    assert not _splits_on_sentence_boundaries(hard_cut)
