package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ProcessingChainTest {

    private val settings = ProcessingSettings(
        inputGainDb = 2.0,
        highPassHz = 80.0,
        lowShelf = EqBand(150.0, -2.0, 0.8),
        presence = EqBand(3_000.0, 2.0, 1.0),
        highShelf = EqBand(9_000.0, 1.0),
        compressor = CompressorSettings(thresholdDb = -18.0, ratio = 3.0, attackMs = 10.0, releaseMs = 150.0),
        outputGainDb = 1.0,
        fadeInMs = 50.0,
        fadeOutMs = 50.0,
        limiterEnabled = true,
        limiterCeilingDb = -1.0,
        dcOffsetRemoval = true
    )

    @Test
    fun chainPreservesShapeAndSampleRate() {
        val input = TestSignals.sine(440.0, 0.5, sampleRate = 48_000, frames = 24_000, channels = 2)
        val result = ProcessingChain.apply(input, settings)
        assertEquals(48_000, result.output.sampleRate)
        assertEquals(2, result.output.channels)
        assertEquals(24_000, result.output.frames)
        assertTrue(!result.output.hasNonFiniteSamples())
    }

    @Test
    fun chainNeverClipsTheOutput() {
        val hot = TestSignals.sine(220.0, 1.4, frames = 44_100, channels = 2)
        val result = ProcessingChain.apply(hot, settings)
        val ceiling = Db.toLinear(settings.limiterCeilingDb)
        assertTrue(
            "Peak ${result.output.peak()} exceeded the ceiling $ceiling",
            result.output.peak() <= ceiling + 1e-4
        )
        assertEquals(0, result.limiterClampedSamples)
    }

    @Test
    fun chainIsDeterministicForTheSameInputAndSettings() {
        val input = TestSignals.noise(0.4, frames = 8_000)
        val first = ProcessingChain.apply(input, settings)
        val second = ProcessingChain.apply(input, settings)
        for (i in 0 until first.output.frames) {
            assertEquals(
                first.output.channelData[0][i].toDouble(),
                second.output.channelData[0][i].toDouble(),
                0.0
            )
        }
        assertEquals(first.stages.map { it.name }, second.stages.map { it.name })
    }

    @Test
    fun chainDoesNotMutateItsInput() {
        val input = TestSignals.sine(440.0, 0.6, frames = 4_000)
        val before = input.copy()
        ProcessingChain.apply(input, settings)
        for (i in 0 until input.frames) {
            assertEquals(before.channelData[0][i].toDouble(), input.channelData[0][i].toDouble(), 0.0)
        }
    }

    @Test
    fun stagesAreReportedInExecutedOrder() {
        val input = TestSignals.sine(440.0, 0.5, frames = 8_000)
        val result = ProcessingChain.apply(input, settings)
        val names = result.stages.map { it.name }
        assertEquals(
            listOf(
                "DC offset removal",
                "Input gain",
                "High-pass filter",
                "Low shelf EQ",
                "Presence EQ",
                "High shelf EQ",
                "Compressor",
                "Output gain",
                "Fade in",
                "Fade out",
                "Limiter"
            ),
            names
        )
        // The declared order must be the order actually executed.
        assertEquals(ProcessingChain.STAGE_ORDER, names)
    }

    @Test
    fun neutralSettingsOnlyApplyTheLimiter() {
        val input = TestSignals.sine(440.0, 0.3, frames = 4_000)
        val result = ProcessingChain.apply(input, ProcessingSettings())
        assertEquals(listOf("Limiter"), result.stages.map { it.name })
        assertEquals(0.0, result.maxLimiterReductionDb, 1e-9)
    }

    @Test
    fun settingsAreClampedToTheDesignedRange() {
        val wild = ProcessingSettings(inputGainDb = 200.0, highPassHz = 9_000.0, limiterCeilingDb = 12.0)
        val clamped = wild.sanitised()
        assertEquals(24.0, clamped.inputGainDb, 0.0)
        assertEquals(500.0, clamped.highPassHz, 0.0)
        assertEquals(0.0, clamped.limiterCeilingDb, 0.0)
        // A clamped request must still render without clipping above full scale.
        val result = ProcessingChain.apply(TestSignals.sine(440.0, 0.5, frames = 2_000), wild)
        assertTrue(result.output.peak() <= 1.0f)
    }

    @Test
    fun settingsSurviveJsonRoundTrip() {
        val json = Json.encode(settings.toJson())
        val restored = ProcessingSettings.fromJson(Json.asObject(Json.parse(json)))
        assertEquals(settings, restored)
        assertNotEquals(settings, ProcessingSettings())
    }

    @Test
    fun emptyAndSilentInputsAreHandled() {
        val empty = AudioBuffer.silence(44_100, 1, 0)
        val emptyResult = ProcessingChain.apply(empty, settings)
        assertEquals(0, emptyResult.output.frames)

        val silent = TestSignals.silence(frames = 2_000)
        val silentResult = ProcessingChain.apply(silent, settings)
        assertEquals(2_000, silentResult.output.frames)
        assertEquals(0.0, silentResult.output.peak().toDouble(), 0.0)
        assertTrue(!silentResult.output.hasNonFiniteSamples())
    }

    @Test
    fun oddSampleRatesAreHandled() {
        val input = TestSignals.sine(300.0, 0.5, sampleRate = 22_050, frames = 11_025)
        val result = ProcessingChain.apply(input, settings)
        assertEquals(22_050, result.output.sampleRate)
        assertTrue(!result.output.hasNonFiniteSamples())
    }
}
