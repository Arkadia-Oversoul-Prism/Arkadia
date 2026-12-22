package com.arkadia.mie.core

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.math.tan

/**
 * Second-order IIR section (RBJ audio-EQ cookbook), evaluated in transposed direct form II.
 *
 * Coefficients are normalised on construction so the difference equation is
 * `y = b0*x + z1; z1 = b1*x - a1*y + z2; z2 = b2*x - a2*y`.
 * Filter state is per channel and per stage; nothing is shared between channels, so a
 * stereo signal keeps its inter-channel phase relationship.
 */
internal class Biquad(
    val b0: Double,
    val b1: Double,
    val b2: Double,
    val a1: Double,
    val a2: Double
) {
    class State {
        var z1 = 0.0
        var z2 = 0.0
        fun reset() { z1 = 0.0; z2 = 0.0 }
    }

    fun process(x: Double, state: State): Double {
        val y = b0 * x + state.z1
        state.z1 = b1 * x - a1 * y + state.z2
        state.z2 = b2 * x - a2 * y
        return y
    }

    /** Magnitude response in dB at [frequencyHz] for a filter running at [sampleRate]. */
    fun magnitudeDb(frequencyHz: Double, sampleRate: Int): Double {
        val w = 2.0 * PI * frequencyHz / sampleRate
        val cos1 = cos(w)
        val sin1 = sin(w)
        val cos2 = cos(2 * w)
        val sin2 = sin(2 * w)
        val numRe = b0 + b1 * cos1 + b2 * cos2
        val numIm = -(b1 * sin1 + b2 * sin2)
        val denRe = 1.0 + a1 * cos1 + a2 * cos2
        val denIm = -(a1 * sin1 + a2 * sin2)
        val num = sqrt(numRe * numRe + numIm * numIm)
        val den = sqrt(denRe * denRe + denIm * denIm)
        if (den == 0.0) return Db.FLOOR
        return Db.toDb(num / den)
    }

    companion object {
        private fun normalise(b0: Double, b1: Double, b2: Double, a0: Double, a1: Double, a2: Double) =
            Biquad(b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)

        fun highPass(sampleRate: Int, frequencyHz: Double, q: Double = 0.7071): Biquad {
            val f = clampFrequency(sampleRate, frequencyHz)
            val w0 = 2.0 * PI * f / sampleRate
            val alpha = sin(w0) / (2.0 * q)
            val cosw = cos(w0)
            return normalise(
                (1 + cosw) / 2, -(1 + cosw), (1 + cosw) / 2,
                1 + alpha, -2 * cosw, 1 - alpha
            )
        }

        fun lowPass(sampleRate: Int, frequencyHz: Double, q: Double = 0.7071): Biquad {
            val f = clampFrequency(sampleRate, frequencyHz)
            val w0 = 2.0 * PI * f / sampleRate
            val alpha = sin(w0) / (2.0 * q)
            val cosw = cos(w0)
            return normalise(
                (1 - cosw) / 2, 1 - cosw, (1 - cosw) / 2,
                1 + alpha, -2 * cosw, 1 - alpha
            )
        }

        fun peaking(sampleRate: Int, frequencyHz: Double, q: Double, gainDb: Double): Biquad {
            val f = clampFrequency(sampleRate, frequencyHz)
            val a = 10.0.pow(gainDb / 40.0)
            val w0 = 2.0 * PI * f / sampleRate
            val alpha = sin(w0) / (2.0 * q)
            val cosw = cos(w0)
            return normalise(
                1 + alpha * a, -2 * cosw, 1 - alpha * a,
                1 + alpha / a, -2 * cosw, 1 - alpha / a
            )
        }

        fun lowShelf(sampleRate: Int, frequencyHz: Double, q: Double, gainDb: Double): Biquad {
            val f = clampFrequency(sampleRate, frequencyHz)
            val a = 10.0.pow(gainDb / 40.0)
            val w0 = 2.0 * PI * f / sampleRate
            val cosw = cos(w0)
            val alpha = sin(w0) / (2.0 * q)
            val twoSqrtAAlpha = 2.0 * sqrt(a) * alpha
            return normalise(
                a * ((a + 1) - (a - 1) * cosw + twoSqrtAAlpha),
                2 * a * ((a - 1) - (a + 1) * cosw),
                a * ((a + 1) - (a - 1) * cosw - twoSqrtAAlpha),
                (a + 1) + (a - 1) * cosw + twoSqrtAAlpha,
                -2 * ((a - 1) + (a + 1) * cosw),
                (a + 1) + (a - 1) * cosw - twoSqrtAAlpha
            )
        }

        fun highShelf(sampleRate: Int, frequencyHz: Double, q: Double, gainDb: Double): Biquad {
            val f = clampFrequency(sampleRate, frequencyHz)
            val a = 10.0.pow(gainDb / 40.0)
            val w0 = 2.0 * PI * f / sampleRate
            val cosw = cos(w0)
            val alpha = sin(w0) / (2.0 * q)
            val twoSqrtAAlpha = 2.0 * sqrt(a) * alpha
            return normalise(
                a * ((a + 1) + (a - 1) * cosw + twoSqrtAAlpha),
                -2 * a * ((a - 1) + (a + 1) * cosw),
                a * ((a + 1) + (a - 1) * cosw - twoSqrtAAlpha),
                (a + 1) - (a - 1) * cosw + twoSqrtAAlpha,
                2 * ((a - 1) - (a + 1) * cosw),
                (a + 1) - (a - 1) * cosw - twoSqrtAAlpha
            )
        }

        /** Keeps a design request inside the range where a biquad stays meaningful. */
        private fun clampFrequency(sampleRate: Int, frequencyHz: Double): Double {
            val nyquist = sampleRate / 2.0
            return frequencyHz.coerceIn(1.0, nyquist * 0.98)
        }
    }
}

/** One filter stage applied across every channel of a buffer, in place. */
internal class FilterStage(val label: String, val coefficients: Biquad) {
    fun applyTo(buffer: AudioBuffer) {
        for (c in 0 until buffer.channels) {
            val state = Biquad.State()
            val data = buffer.channelData[c]
            for (i in data.indices) data[i] = coefficients.process(data[i].toDouble(), state).toFloat()
        }
    }
}

internal object Dsp {
    /** Applies [gainDb] to every sample in place. */
    fun applyGain(buffer: AudioBuffer, gainDb: Double) {
        val factor = Db.toLinear(gainDb).toFloat()
        if (factor == 1f) return
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            for (i in data.indices) data[i] *= factor
        }
    }

    fun applyFadeIn(buffer: AudioBuffer, durationMs: Double) {
        val frames = fadeFrames(buffer.sampleRate, durationMs, buffer.frames)
        if (frames <= 1) return
        for (i in 0 until frames) {
            val g = i.toFloat() / (frames - 1).toFloat()
            for (c in 0 until buffer.channels) buffer.channelData[c][i] *= g
        }
    }

    fun applyFadeOut(buffer: AudioBuffer, durationMs: Double) {
        val frames = fadeFrames(buffer.sampleRate, durationMs, buffer.frames)
        if (frames <= 1) return
        val start = buffer.frames - frames
        for (i in 0 until frames) {
            val g = 1f - i.toFloat() / (frames - 1).toFloat()
            for (c in 0 until buffer.channels) buffer.channelData[c][start + i] *= g
        }
    }

    private fun fadeFrames(sampleRate: Int, durationMs: Double, total: Int): Int {
        if (durationMs <= 0.0) return 0
        val frames = (durationMs * sampleRate / 1000.0).toInt()
        return frames.coerceIn(0, total)
    }

    /** Removes a constant offset per channel (measured, not guessed). */
    fun removeDcOffset(buffer: AudioBuffer): DoubleArray {
        val offsets = DoubleArray(buffer.channels)
        for (c in 0 until buffer.channels) {
            val data = buffer.channelData[c]
            if (data.isEmpty()) continue
            var sum = 0.0
            for (s in data) sum += s
            val mean = sum / data.size
            offsets[c] = mean
            val m = mean.toFloat()
            for (i in data.indices) data[i] -= m
        }
        return offsets
    }
}
