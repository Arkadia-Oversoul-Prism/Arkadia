package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs
import kotlin.math.sin

/**
 * Effects, editing and timing.
 *
 * Each DSP assertion is made against a measurement of the output (energy, peak, correlation), not
 * against "it ran", so a processor that silently does nothing fails here.
 */
class EffectsAndEditingTest {

    private fun rms(buffer: AudioBuffer): Double {
        var sum = 0.0
        var count = 0
        for (c in 0 until buffer.channels) {
            for (v in buffer.channelData[c]) {
                sum += v.toDouble() * v
                count++
            }
        }
        return if (count == 0) 0.0 else kotlin.math.sqrt(sum / count)
    }

    private fun energyAt(buffer: AudioBuffer, frequency: Double): Double {
        val mono = AudioBuffer.mono(buffer)
        val window = 8192
        if (mono.size < window) return 0.0
        val magnitudes = Fft.magnitudeSpectrum(FloatArray(window) { mono[it] }, window)
        val bin = (frequency * window / buffer.sampleRate).toInt().coerceIn(0, magnitudes.size - 1)
        return magnitudes[bin]
    }

    // ------------------------------------------------------------------ effects

    @Test
    fun highPassRemovesLowFrequencyAndKeepsHighFrequency() {
        val low = TestSignals.sine(60.0, 0.2, frames = 8_192)
        val high = TestSignals.sine(6_000.0, 0.2, frames = 8_192)
        val effect = EffectSetting.create(EffectType.HIGH_PASS).withParam("freq", 400.0)
        val lowOut = low.copy().also { Effects.apply(it, effect) }
        val highOut = high.copy().also { Effects.apply(it, effect) }
        assertTrue("low tone should be attenuated", rms(lowOut) < rms(low) * 0.35)
        assertTrue("high tone should survive", rms(highOut) > rms(high) * 0.7)
    }

    @Test
    fun peakEqBoostsOnlyItsOwnBand() {
        val atBand = TestSignals.sine(1_000.0, 0.2, frames = 8_192)
        val away = TestSignals.sine(200.0, 0.2, frames = 8_192)
        val effect = EffectSetting.create(EffectType.PEAK_EQ)
            .withParam("freq", 1_000.0)
            .withParam("gainDb", 9.0)
            .withParam("q", 2.0)
        val boosted = atBand.copy().also { Effects.apply(it, effect) }
        val untouched = away.copy().also { Effects.apply(it, effect) }
        assertTrue("the band should be louder", rms(boosted) > rms(atBand) * 1.5)
        assertTrue("a distant band should barely move", abs(rms(untouched) - rms(away)) < rms(away) * 0.15)
    }

    @Test
    fun compressorReducesPeakAndReportsReduction() {
        val loud = TestSignals.sine(220.0, 0.8, frames = 22_050)
        val effect = EffectSetting.create(EffectType.COMPRESSOR)
            .withParam("thresholdDb", -24.0)
            .withParam("ratio", 6.0)
            .withParam("attackMs", 1.0)
            .withParam("releaseMs", 60.0)
            .withParam("makeupDb", 0.0)
        val reduction = Effects.apply(loud, effect)
        val peak = loud.channelData[0].maxOf { abs(it.toDouble()) }
        assertTrue("compression should reduce gain", reduction > 1.0)
        assertTrue("peak should come down", peak < 0.8)
    }

    @Test
    fun gateSilencesQuietMaterialAndKeepsLoudMaterial() {
        val frames = 44_100
        val quiet = AudioBuffer(44_100, arrayOf(FloatArray(frames) { (0.0005 * sin(2.0 * Math.PI * 300.0 * it / 44_100.0)).toFloat() }))
        val loud = AudioBuffer(44_100, arrayOf(FloatArray(frames) { (0.5 * sin(2.0 * Math.PI * 300.0 * it / 44_100.0)).toFloat() }))
        val gate = EffectSetting.create(EffectType.GATE).withParam("thresholdDb", -40.0).withParam("rangeDb", 60.0)
        val quietOut = quiet.copy().also { Effects.apply(it, gate) }
        val loudOut = loud.copy().also { Effects.apply(it, gate) }
        assertTrue("quiet material should be gated down", rms(quietOut) < rms(quiet) * 0.5)
        assertTrue("loud material should pass", rms(loudOut) > rms(loud) * 0.8)
    }

    @Test
    fun saturationAddsHarmonicsWithoutBlowingUpLevel() {
        val clean = TestSignals.sine(200.0, 0.5, frames = 8_192)
        val driven = clean.copy().also { Effects.apply(it, EffectSetting.create(EffectType.SATURATION).withParam("driveDb", 12.0)) }
        val fundamental = energyAt(clean, 200.0)
        val thirdHarmonic = energyAt(driven, 600.0)
        assertTrue("a third harmonic should appear", thirdHarmonic > fundamental * 0.02)
        assertTrue("level should stay in range", rms(driven) < 1.0 && rms(driven) > 0.05)
    }

    @Test
    fun delayProducesAnEchoAfterTheOriginalEnds() {
        val frames = 8_000
        val impulse = AudioBuffer(44_100, arrayOf(FloatArray(frames) { if (it < 200) 0.5f else 0f }))
        val effect = EffectSetting.create(EffectType.DELAY)
            .withParam("timeMs", 50.0)
            .withParam("feedback", 0.5)
            .withParam("mix", 0.5)
        val out = impulse.copy().also { Effects.apply(it, effect) }
        val echoStart = (50.0 * 44_100 / 1000.0).toInt()
        val echoEnergy = (echoStart until echoStart + 300).sumOf { abs(out.channelData[0][it].toDouble()) }
        assertTrue("an echo should arrive one delay later", echoEnergy > 0.5)
    }

    @Test
    fun reverbAddsATailAndIsDeterministic() {
        val frames = 20_000
        val source = AudioBuffer(44_100, arrayOf(FloatArray(frames) { if (it < 500) 0.4f else 0f }))
        val effect = EffectSetting.create(EffectType.REVERB).withParam("mix", 0.5).withParam("decayMs", 900.0)
        val first = source.copy().also { Effects.apply(it, effect) }
        val second = source.copy().also { Effects.apply(it, effect) }
        val tail = (2_000 until 6_000).sumOf { abs(first.channelData[0][it].toDouble()) }
        assertTrue("a reverb tail should follow the hit", tail > 1.0)
        for (i in 0 until frames) assertEquals(first.channelData[0][i], second.channelData[0][i], 0f)
    }

    @Test
    fun stereoWidthChangesTheSideSignal() {
        val frames = 4_000
        val left = FloatArray(frames) { (0.3 * sin(2.0 * Math.PI * 300.0 * it / 44_100.0)).toFloat() }
        val right = FloatArray(frames) { (0.3 * sin(2.0 * Math.PI * 500.0 * it / 44_100.0)).toFloat() }
        val source = AudioBuffer(44_100, arrayOf(left, right))
        val wide = source.copy().also { Effects.apply(it, EffectSetting.create(EffectType.WIDTH).withParam("width", 2.0)) }
        val narrow = source.copy().also { Effects.apply(it, EffectSetting.create(EffectType.WIDTH).withParam("width", 0.0)) }
        val sideOf: (AudioBuffer) -> Double = { buffer ->
            (0 until frames).sumOf { abs(buffer.channelData[0][it] - buffer.channelData[1][it]).toDouble() }
        }
        assertTrue("width 2 should widen", sideOf(wide) > sideOf(source) * 1.5)
        assertTrue("width 0 should collapse to mono", sideOf(narrow) < sideOf(source) * 0.05)
    }

    @Test
    fun bypassedEffectsAreNotApplied() {
        val source = TestSignals.sine(120.0, 0.5, frames = 8_192)
        val before = source.copy()
        val effect = EffectSetting.create(EffectType.HIGH_PASS).withParam("freq", 2_000.0).copy(enabled = false)
        val result = EffectChain.apply(source, listOf(effect))
        assertEquals(0, result.stagesApplied)
        for (i in 0 until before.frames) assertEquals(before.channelData[0][i], source.channelData[0][i], 0f)
    }

    @Test
    fun panMovesEnergyBetweenChannels() {
        val mono = TestSignals.sine(440.0, 0.4, frames = 4_000)
        val hardLeft = Pan.apply(mono.copy(), -1.0)
        val leftEnergy = hardLeft.channelData[0].sumOf { abs(it.toDouble()) }
        val rightEnergy = hardLeft.channelData[1].sumOf { abs(it.toDouble()) }
        assertTrue("hard left should favour channel 0", leftEnergy > rightEnergy * 10)
        val centre = Pan.apply(mono.copy(), 0.0)
        val centreLeft = centre.channelData[0].sumOf { abs(it.toDouble()) }
        val centreRight = centre.channelData[1].sumOf { abs(it.toDouble()) }
        assertEquals(centreLeft, centreRight, centreLeft * 0.01)
    }

    @Test
    fun parameterRangesAreEnforced() {
        val effect = EffectSetting.create(EffectType.PEAK_EQ).withParam("gainDb", 99.0)
        assertEquals(15.0, effect.value("gainDb"), 0.0)
        val compressed = effect.withParam("freq", 1.0)
        assertEquals(30.0, compressed.value("freq"), 0.0)
    }

    // ------------------------------------------------------------------ editing

    private fun projectWithTrack(durationMs: Double = 4_000.0): Pair<Project, Track> {
        val asset = Asset(
            id = "ast_1", fileName = "a.wav", displayName = "Take", sha256 = "0".repeat(64),
            bytes = 1_000, sampleRate = 44_100, channels = 1, durationMs = durationMs, createdAt = 0
        )
        val track = Track(
            id = "trk_1",
            name = "Take",
            assetId = asset.id,
            kind = TrackKind.RECORDED,
            clips = listOf(Clip("clip_1", "Take", 0.0, 0.0, durationMs))
        )
        return Project("prj", "Song", 0, 0, assets = listOf(asset), tracks = listOf(track)) to track
    }

    @Test
    fun splitProducesTwoClipsThatCoverTheSameAudio() {
        val (project, track) = projectWithTrack()
        val split = Editing.splitAt(project, track.id, 1_500.0)
        val clips = split.track(track.id)!!.clips.sortedBy { it.startMs }
        assertEquals(2, clips.size)
        assertEquals(0.0, clips[0].startMs, 0.0)
        assertEquals(1_500.0, clips[0].sourceEndMs, 0.0)
        assertEquals(1_500.0, clips[1].startMs, 0.0)
        assertEquals(1_500.0, clips[1].sourceStartMs, 0.0)
        assertEquals(4_000.0, clips[1].sourceEndMs, 0.0)
        assertNotEquals(clips[0].id, clips[1].id)
    }

    @Test
    fun splitAtTheEdgeIsRefusedRatherThanCreatingAZeroLengthClip() {
        val (project, track) = projectWithTrack()
        assertEquals(project, Editing.splitAt(project, track.id, 0.0))
        assertEquals(project, Editing.splitAt(project, track.id, 4_000.0))
    }

    @Test
    fun duplicateAndDeleteKeepTheOriginalClip() {
        val (project, track) = projectWithTrack()
        val duplicated = Editing.duplicateClip(project, track.id, "clip_1", gapMs = 4_000.0)
        assertEquals(2, duplicated.track(track.id)!!.clips.size)
        assertTrue(duplicated.track(track.id)!!.clips.any { it.id == "clip_1" })
        val deleted = Editing.deleteClip(duplicated, track.id, "clip_1")
        assertEquals(1, deleted.track(track.id)!!.clips.size)
        assertNull(deleted.track(track.id)!!.clip("clip_1"))
    }

    @Test
    fun trimStartMovesPositionAndWindowTogether() {
        val (project, track) = projectWithTrack()
        val trimmed = Editing.trimStart(project, track.id, "clip_1", 500.0)
        val clip = trimmed.track(track.id)!!.clip("clip_1")!!
        assertEquals(500.0, clip.startMs, 0.0)
        assertEquals(500.0, clip.sourceStartMs, 0.0)
        assertEquals(3_500.0, clip.durationMs, 0.0)
    }

    @Test
    fun trimEndCannotInvertTheClip() {
        val (project, track) = projectWithTrack()
        val trimmed = Editing.trimEnd(project, track.id, "clip_1", -1_000.0)
        val clip = trimmed.track(track.id)!!.clip("clip_1")!!
        assertTrue(clip.durationMs >= Editing.MIN_CLIP_MS)
    }

    @Test
    fun joinMergesContiguousClipsAndRefusesGaps() {
        val (project, track) = projectWithTrack()
        val split = Editing.splitAt(project, track.id, 1_500.0)
        val joined = Editing.joinAdjacent(split, track.id)
        assertEquals(1, joined.track(track.id)!!.clips.size)
        assertEquals(4_000.0, joined.track(track.id)!!.clips[0].sourceEndMs, 0.0)

        val moved = Editing.moveClip(split, track.id, split.track(track.id)!!.clips.maxByOrNull { it.startMs }!!.id, 3_000.0)
        assertEquals(2, Editing.joinAdjacent(moved, track.id).track(track.id)!!.clips.size)
    }

    @Test
    fun undoAndRedoRestoreExactProjects() {
        val (project, track) = projectWithTrack()
        val history = EditHistory()
        val split = Editing.splitAt(project, track.id, 1_000.0)
        history.record(project)
        assertTrue(history.canUndo)
        val undone = history.undo(split)!!
        assertEquals(project, undone)
        assertTrue(history.canRedo)
        val redone = history.redo(undone)!!
        assertEquals(split, redone)
        assertFalse(history.canRedo)
    }

    @Test
    fun newEditInvalidatesTheRedoBranch() {
        val (project, track) = projectWithTrack()
        val history = EditHistory()
        val split = Editing.splitAt(project, track.id, 1_000.0)
        history.record(project)
        history.undo(split)
        history.record(project)
        assertFalse(history.canRedo)
    }

    @Test
    fun markersAndTempoAreEditableAndOrdered() {
        val (project, _) = projectWithTrack()
        val marked = Editing.addMarker(Editing.addMarker(project, "Chorus", 3_000.0), "Intro", 500.0)
        assertEquals(listOf("Intro", "Chorus"), marked.markers.map { it.name })
        val timed = Editing.setTempo(marked, 400.0)
        assertEquals(240.0, timed.tempoBpm, 0.0)
        val removed = Editing.removeMarker(timed, timed.markers.first().id)
        assertEquals(1, removed.markers.size)
    }

    // ------------------------------------------------------------------ timing and click

    @Test
    fun timingConvertsBarsBeatsAndSnaps() {
        assertEquals(500.0, Timing.msPerBeat(120.0), 0.0)
        assertEquals(2_000.0, Timing.msPerBar(120.0, 4), 0.0)
        assertEquals("3.1", Timing.positionLabel(4_000.0, 120.0, 4))
        assertEquals(1_000.0, Timing.snap(980.0, 120.0, 4, enabled = true), 0.0)
        assertEquals(980.0, Timing.snap(980.0, 120.0, 4, enabled = false), 0.0)
    }

    @Test
    fun metronomeAccentsTheFirstBeatOfEachBar() {
        val buffer = Metronome.render(44_100, 120.0, beats = 8, beatsPerBar = 4, levelDb = -6.0)
        val beatFrames = (0.5 * 44_100).toInt()
        fun peakAround(frame: Int): Double {
            var peak = 0.0
            for (i in frame until (frame + 1_500).coerceAtMost(buffer.frames)) {
                peak = maxOf(peak, abs(buffer.channelData[0][i].toDouble()))
            }
            return peak
        }
        assertTrue("first beat should be accented", peakAround(0) > peakAround(beatFrames) * 1.2)
        assertTrue("there should be a click on every beat", peakAround(beatFrames * 2) > 0.05)
        assertEquals(2_000.0, Metronome.countInDurationMs(120.0, bars = 1, beatsPerBar = 4), 0.0)
    }
}
