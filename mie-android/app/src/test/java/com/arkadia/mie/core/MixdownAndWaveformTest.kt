package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MixdownAndWaveformTest {

    @Test
    fun mixdownPlacesTracksAtTheirOffsets() {
        val a = TestSignals.sine(440.0, 0.25, frames = 1_000)
        val b = TestSignals.sine(660.0, 0.25, frames = 1_000)
        val mixed = Mixdown.render(
            listOf(
                TrackRenderSpec("a", "A", a),
                TrackRenderSpec.single("b", "B", b, offsetMs = 500.0 * 1000.0 / 44_100.0)
            ),
            44_100
        )
        assertEquals(1_500, mixed.frames)
        // The overlap region carries both tracks, so it is louder than either alone.
        val beforeOverlap = TestSignals.rms(mixed, fromFrame = 0, toFrame = 500)
        val overlap = TestSignals.rms(mixed, fromFrame = 500, toFrame = 1_000)
        assertTrue("overlap $overlap must exceed single-track $beforeOverlap", overlap > beforeOverlap * 1.3)
    }

    @Test
    fun muteAndSoloBehaveLikeAMixer() {
        val a = TestSignals.sine(440.0, 0.25, frames = 500)
        val b = TestSignals.sine(880.0, 0.25, frames = 500)

        val muted = Mixdown.render(
            listOf(TrackRenderSpec("a", "A", a, muted = true), TrackRenderSpec("b", "B", b)),
            44_100
        )
        val bOnly = Mixdown.render(listOf(TrackRenderSpec("b", "B", b)), 44_100)
        assertEquals(bOnly.peak().toDouble(), muted.peak().toDouble(), 1e-5)

        val soloed = Mixdown.render(
            listOf(TrackRenderSpec("a", "A", a, soloed = true), TrackRenderSpec("b", "B", b)),
            44_100
        )
        val aOnly = Mixdown.render(listOf(TrackRenderSpec("a", "A", a)), 44_100)
        assertEquals(aOnly.peak().toDouble(), soloed.peak().toDouble(), 1e-5)

        val nothingAudible = Mixdown.render(listOf(TrackRenderSpec("a", "A", a, muted = true)), 44_100)
        assertEquals(0, nothingAudible.frames)
    }

    @Test
    fun trimSelectsAWindowAndGainScalesIt() {
        val source = TestSignals.sine(440.0, 0.5, frames = 4_000)
        val trimmed = Mixdown.render(
            listOf(TrackRenderSpec.single("a", "A", source, trimStartMs = 0.0, trimEndMs = 1_000.0 * 1000.0 / 44_100.0)),
            44_100
        )
        assertEquals(1_000, trimmed.frames)
        val quieter = Mixdown.render(
            listOf(TrackRenderSpec("a", "A", source, gainDb = -6.0)),
            44_100
        )
        assertEquals(0.5 * Db.toLinear(-6.0), quieter.peak().toDouble(), 0.01)
    }

    @Test
    fun sourcesAtAnotherRateAreResampledToTheProjectRate() {
        val source = TestSignals.sine(440.0, 0.5, sampleRate = 48_000, frames = 48_000)
        val mixed = Mixdown.render(listOf(TrackRenderSpec("a", "A", source)), 44_100)
        assertEquals(44_100, mixed.sampleRate)
        assertEquals(44_100, mixed.frames)
        assertEquals(1_000.0, mixed.durationMs(), 1.0)
    }

    @Test
    fun resamplingPreservesDurationAndTone() {
        val source = TestSignals.sine(1_000.0, 0.5, sampleRate = 48_000, frames = 9_600)
        val resampled = Resampler.linear(source, 44_100)
        assertEquals(8_820, resampled.frames)
        assertEquals(200.0, resampled.durationMs(), 0.5)
        // Zero crossings of a 1 kHz tone: 200 ms at 1 kHz is 400 crossings (+/-1).
        var crossings = 0
        for (i in 1 until resampled.frames) {
            if (resampled.channelData[0][i - 1] < 0f && resampled.channelData[0][i] >= 0f) crossings++
        }
        assertEquals(200.0, crossings.toDouble(), 2.0)
    }

    @Test
    fun waveformEnvelopeCapturesMinAndMaxPerBucket() {
        val frames = 1_000
        val data = FloatArray(frames) { if (it < 500) 0.5f else -0.5f }
        val envelope = Waveform.envelope(data, 10)
        assertEquals(10, envelope.buckets)
        assertEquals(0.5f, envelope.max[0])
        assertEquals(-0.5f, envelope.min[9])
        assertEquals(0.5f, envelope.min[0])
    }

    @Test
    fun waveformHandlesEmptyAndTinyInput() {
        assertEquals(0, Waveform.envelope(FloatArray(0), 10).buckets)
        assertEquals(0, Waveform.envelope(TestSignals.silence(frames = 10), 0).buckets)
        val envelope = Waveform.envelope(TestSignals.sine(440.0, 0.5, frames = 10), 64)
        assertEquals(64, envelope.buckets)
    }
}
