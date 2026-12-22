package com.arkadia.mie.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AnalysisTest {

    @Test
    fun reportsDurationRateChannelsAndLevelsForAKnownSine() {
        val buffer = TestSignals.sine(440.0, 0.5, sampleRate = 44_100, frames = 44_100)
        val analysis = Analyzer.analyze(buffer)
        assertEquals(44_100, analysis.sampleRate)
        assertEquals(1, analysis.channels)
        assertEquals(1_000.0, analysis.durationMs, 0.5)
        assertEquals(-6.02, analysis.peakDb, 0.15)
        // RMS of a sine at 0.5 amplitude is 0.5/sqrt(2) = -9.03 dBFS.
        assertEquals(-9.03, analysis.rmsDb, 0.15)
        assertEquals(3.01, analysis.crestFactorDb, 0.3)
        assertFalse(analysis.clippingDetected)
        assertFalse(analysis.silent)
    }

    @Test
    fun detectsClippingSamples() {
        val analysis = Analyzer.analyze(TestSignals.clippedSquare())
        assertTrue("clipping must be detected", analysis.clippingDetected)
        assertEquals(4_410L, analysis.clippingSamples)
        assertEquals(100.0, analysis.clippingPercent, 0.01)
    }

    @Test
    fun silenceIsReportedAsSilentRatherThanLoud() {
        val analysis = Analyzer.analyze(TestSignals.silence(frames = 4_410))
        assertTrue(analysis.silent)
        assertEquals(Db.FLOOR, analysis.peakDb, 0.0)
        assertEquals(0L, analysis.clippingSamples)
    }

    @Test
    fun emptyBufferProducesAUsableZeroAnalysis() {
        val analysis = Analyzer.analyze(AudioBuffer.silence(44_100, 2, 0))
        assertEquals(0, analysis.frames)
        assertEquals(0.0, analysis.durationMs, 0.0)
        assertTrue(analysis.silent)
        assertNotNull(Analysis.fromJson(analysis.toJson()))
    }

    @Test
    fun measuresDcOffset() {
        val analysis = Analyzer.analyze(TestSignals.withDcOffset(0.2, 0.3))
        assertEquals(0.3, analysis.dcOffset, 0.01)
    }

    @Test
    fun louderMaterialMeasuresLouder() {
        val quiet = Analyzer.analyze(TestSignals.sine(440.0, 0.05, frames = 44_100))
        val loud = Analyzer.analyze(TestSignals.sine(440.0, 0.5, frames = 44_100))
        assertTrue(
            "Integrated loudness must follow level: ${quiet.integratedLoudnessLufs} vs ${loud.integratedLoudnessLufs}",
            loud.integratedLoudnessLufs > quiet.integratedLoudnessLufs + 10.0
        )
        // 20 dB of level difference must read as ~20 LU.
        assertEquals(20.0, loud.integratedLoudnessLufs - quiet.integratedLoudnessLufs, 1.5)
    }

    @Test
    fun estimatesAreLabelledAsEstimates() {
        val analysis = Analyzer.analyze(TestSignals.sine(440.0, 0.5, frames = 8_000))
        val estimated = analysis.estimatedValues().map { it.unit }
        assertTrue(estimated.contains("LUFS"))
        assertTrue(estimated.contains("dBTP"))
        assertTrue(analysis.estimatedValues().all { it.estimated })
        assertTrue(analysis.measuredValues().none { it.estimated })
    }

    @Test
    fun truePeakIsAtLeastTheSamplePeak() {
        val buffer = TestSignals.sine(11_000.0, 0.9, frames = 8_000)
        val analysis = Analyzer.analyze(buffer)
        assertTrue(
            "true peak ${analysis.truePeakDb} must be >= sample peak ${analysis.peakDb}",
            analysis.truePeakDb >= analysis.peakDb - 0.01
        )
    }

    @Test
    fun spectralCentroidFollowsBrightness() {
        val dark = Analyzer.analyze(TestSignals.sine(150.0, 0.5, frames = 16_384))
        val bright = Analyzer.analyze(TestSignals.sine(6_000.0, 0.5, frames = 16_384))
        assertTrue(
            "centroid must rise with frequency: ${dark.spectralCentroidHz} vs ${bright.spectralCentroidHz}",
            bright.spectralCentroidHz > dark.spectralCentroidHz * 4
        )
        assertEquals(150.0, dark.spectralCentroidHz, 60.0)
    }

    @Test
    fun bandEnergySplitsLowAndHighContent() {
        val low = Analyzer.analyze(TestSignals.sine(80.0, 0.5, frames = 16_384))
        assertTrue("low band should dominate at 80 Hz: ${low.lowBandPercent}", low.lowBandPercent > 80.0)
        val high = Analyzer.analyze(TestSignals.sine(9_000.0, 0.5, frames = 16_384))
        assertTrue("high band should dominate at 9 kHz: ${high.highBandPercent}", high.highBandPercent > 80.0)
    }

    @Test
    fun stereoCorrelationIsReportedForStereoAndAbsentForMono() {
        val mono = TestSignals.sine(440.0, 0.5, frames = 4_000)
        assertNull(Analyzer.analyze(mono).stereoCorrelation)

        val identical = Analyzer.analyze(TestSignals.sine(440.0, 0.5, frames = 4_000, channels = 2))
        assertEquals(1.0, identical.stereoCorrelation!!, 0.001)

        val inverted = TestSignals.sine(440.0, 0.5, frames = 4_000, channels = 2)
        for (i in 0 until inverted.frames) inverted.channelData[1][i] = -inverted.channelData[1][i]
        assertEquals(-1.0, Analyzer.analyze(inverted).stereoCorrelation!!, 0.001)
    }

    @Test
    fun analysisSurvivesJsonRoundTrip() {
        val analysis = Analyzer.analyze(TestSignals.sine(440.0, 0.5, frames = 8_000, channels = 2))
        val restored = Analysis.fromJson(Json.asObject(Json.parse(Json.encode(analysis.toJson()))))
        assertEquals(analysis.peakDb, restored.peakDb, 1e-9)
        assertEquals(analysis.integratedLoudnessLufs, restored.integratedLoudnessLufs, 1e-9)
        assertEquals(analysis.stereoCorrelation!!, restored.stereoCorrelation!!, 1e-9)
        assertEquals(analysis.channels, restored.channels)
    }

    @Test
    fun noiseFloorSeparatesNoiseFromSilence() {
        val silent = Analyzer.analyze(TestSignals.silence(frames = 44_100))
        val noisy = Analyzer.analyze(TestSignals.noise(0.1, frames = 44_100))
        assertTrue("noise floor must be higher for noise", noisy.noiseFloorDb > silent.noiseFloorDb + 30.0)
    }
}
