package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FilterAndDynamicsTest {

    @Test
    fun highPassAttenuatesBelowCutoffAndPassesAbove() {
        val sampleRate = 44_100
        val filter = Biquad.highPass(sampleRate, 100.0, 0.7071)
        val atDc = filter.magnitudeDb(20.0, sampleRate)
        val atCutoff = filter.magnitudeDb(100.0, sampleRate)
        val atHigh = filter.magnitudeDb(5_000.0, sampleRate)
        assertTrue("20 Hz must be attenuated, was $atDc dB", atDc < -12.0)
        assertEquals(-3.0, atCutoff, 0.6)
        assertEquals(0.0, atHigh, 0.3)
    }

    @Test
    fun highPassRemovesDcFromASignal() {
        val buffer = TestSignals.withDcOffset(0.2, 0.3)
        val stage = FilterStage("hp", Biquad.highPass(buffer.sampleRate, 80.0, 0.7071))
        stage.applyTo(buffer)
        val mean = buffer.channelData[0].drop(2_000).average()
        assertEquals(0.0, mean, 0.01)
    }

    @Test
    fun peakingEqBoostsExactlyAtItsCentreFrequency() {
        val sampleRate = 44_100
        val filter = Biquad.peaking(sampleRate, 1_000.0, 1.0, 6.0)
        assertEquals(6.0, filter.magnitudeDb(1_000.0, sampleRate), 0.2)
        assertEquals(0.0, filter.magnitudeDb(20.0, sampleRate), 1.5)
        assertEquals(0.0, filter.magnitudeDb(15_000.0, sampleRate), 1.5)
    }

    @Test
    fun shelvesApplyTheirGainInTheIntendedBand() {
        val sampleRate = 44_100
        val low = Biquad.lowShelf(sampleRate, 200.0, 0.7071, -6.0)
        assertTrue(low.magnitudeDb(40.0, sampleRate) < -4.5)
        assertEquals(0.0, low.magnitudeDb(8_000.0, sampleRate), 0.5)
        val high = Biquad.highShelf(sampleRate, 8_000.0, 0.7071, 4.0)
        assertTrue(high.magnitudeDb(16_000.0, sampleRate) > 3.0)
        assertEquals(0.0, high.magnitudeDb(100.0, sampleRate), 0.5)
    }

    @Test
    fun filtersStayStableOnSustainedInput() {
        val buffer = TestSignals.sine(60.0, 0.9, frames = 44_100)
        val stage = FilterStage("hp", Biquad.highPass(44_100, 40.0, 0.9))
        stage.applyTo(buffer)
        assertTrue("Filter output must stay bounded", buffer.peak() < 4.0f)
        assertTrue(!buffer.hasNonFiniteSamples())
    }

    @Test
    fun compressorReducesLevelAboveThresholdByTheConfiguredRatio() {
        val settings = CompressorSettings(thresholdDb = -20.0, ratio = 4.0, attackMs = 1.0, releaseMs = 50.0, kneeDb = 0.0)
        val buffer = TestSignals.sine(1_000.0, 0.5, frames = 44_100)
        val inputRms = TestSignals.rms(buffer)
        Compressor.process(buffer, settings)
        val outputRms = TestSignals.rms(buffer, fromFrame = 22_050)

        // 0.5 FS = -6.02 dBFS, 13.98 dB over threshold at 4:1 => 10.49 dB reduction.
        val expectedReductionDb = (Db.toDb(0.5) - settings.thresholdDb) * (1.0 - 1.0 / settings.ratio)
        val measuredReductionDb = Db.toDb(inputRms) - Db.toDb(outputRms)
        assertEquals(expectedReductionDb, measuredReductionDb, 1.0)
    }

    @Test
    fun compressorLeavesQuietSignalAlone() {
        val settings = CompressorSettings(thresholdDb = -12.0, ratio = 4.0, attackMs = 1.0, releaseMs = 50.0)
        val buffer = TestSignals.sine(1_000.0, 0.05, frames = 8_000)
        val before = TestSignals.rms(buffer)
        Compressor.process(buffer, settings)
        assertEquals(before, TestSignals.rms(buffer, fromFrame = 4_000), 0.001)
    }

    @Test
    fun limiterKeepsEverySampleUnderTheCeiling() {
        val ceilingDb = -1.0
        val ceiling = Db.toLinear(ceilingDb)
        val buffer = TestSignals.sine(220.0, 1.6, frames = 44_100)
        val result = Limiter.process(buffer, LimiterSettings(ceilingDb = ceilingDb))
        assertTrue("Limiter must reduce gain", result.maxReductionDb > 0.0)
        assertTrue("Peak ${buffer.peak()} must not exceed $ceiling", buffer.peak() <= ceiling + 1e-4)
        assertEquals(0, result.clampedSamples)
    }

    @Test
    fun limiterProtectsTransientPeaksWithLookahead() {
        val ceilingDb = -1.0
        val ceiling = Db.toLinear(ceilingDb)
        val frames = 8_000
        val data = FloatArray(frames) { 0.02f }
        // Single-sample full-scale transient: without lookahead the gain would arrive late.
        data[4_000] = 1f
        val buffer = AudioBuffer(44_100, arrayOf(data))
        Limiter.process(buffer, LimiterSettings(ceilingDb = ceilingDb, lookaheadMs = 5.0))
        assertTrue("Transient must be caught: ${buffer.peak()}", buffer.peak() <= ceiling + 1e-4)
    }

    @Test
    fun limiterLeavesQuietMaterialUnchanged() {
        val buffer = TestSignals.sine(440.0, 0.2, frames = 4_000)
        val before = buffer.copy()
        val result = Limiter.process(buffer, LimiterSettings(ceilingDb = -1.0))
        assertEquals(0.0, result.maxReductionDb, 1e-9)
        for (i in 0 until buffer.frames) {
            assertEquals(before.channelData[0][i].toDouble(), buffer.channelData[0][i].toDouble(), 1e-6)
        }
    }

    @Test
    fun fadesReachZeroAtTheEdges() {
        val buffer = TestSignals.sine(440.0, 0.8, frames = 44_100)
        Dsp.applyFadeIn(buffer, 100.0)
        Dsp.applyFadeOut(buffer, 100.0)
        assertEquals(0.0, buffer.channelData[0][0].toDouble(), 1e-6)
        assertEquals(0.0, buffer.channelData[0][buffer.frames - 1].toDouble(), 1e-6)
        val middlePeak = (buffer.frames / 2 - 2_000 until buffer.frames / 2 + 2_000)
            .maxOf { kotlin.math.abs(buffer.channelData[0][it]) }
        assertTrue("Middle of the take must be untouched, peak was $middlePeak", middlePeak > 0.7f)
    }

    @Test
    fun dcOffsetRemovalReportsWhatItRemoved() {
        val buffer = TestSignals.withDcOffset(0.3, 0.25)
        val offsets = Dsp.removeDcOffset(buffer)
        assertEquals(0.25, offsets[0], 0.01)
        assertEquals(0.0, buffer.channelData[0].average(), 0.001)
    }

    @Test
    fun gainAppliesInDecibels() {
        val buffer = TestSignals.sine(440.0, 0.5, frames = 1_000)
        Dsp.applyGain(buffer, -6.0)
        assertEquals(0.5 * Db.toLinear(-6.0), buffer.peak().toDouble(), 0.005)
    }
}
