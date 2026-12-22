package com.arkadia.mie.core

import kotlin.math.abs
import kotlin.math.exp

internal fun formatDecimals(value: Double, decimals: Int): String =
    String.format(java.util.Locale.US, "%.${decimals}f", value)

internal data class CompressorSettings(
    val thresholdDb: Double = -18.0,
    val ratio: Double = 2.5,
    val attackMs: Double = 12.0,
    val releaseMs: Double = 180.0,
    val kneeDb: Double = 6.0,
    val makeupDb: Double = 0.0
) {
    init {
        require(ratio >= 1.0) { "ratio must be >= 1" }
        require(attackMs >= 0.0 && releaseMs > 0.0) { "invalid time constants" }
        require(kneeDb >= 0.0) { "knee must be >= 0" }
    }

    fun describe(): String =
        "${formatDecimals(ratio, 1)}:1 above ${formatDecimals(thresholdDb, 1)} dB, " +
            "${formatDecimals(attackMs, 0)} ms attack, ${formatDecimals(releaseMs, 0)} ms release, " +
            "${formatDecimals(kneeDb, 0)} dB knee" +
            if (makeupDb != 0.0) ", ${formatDecimals(makeupDb, 1)} dB makeup" else ""

    fun toJson(): Map<String, Any?> = mapOf(
        "thresholdDb" to thresholdDb,
        "ratio" to ratio,
        "attackMs" to attackMs,
        "releaseMs" to releaseMs,
        "kneeDb" to kneeDb,
        "makeupDb" to makeupDb
    )

    companion object {
        fun fromJson(value: Any?): CompressorSettings? {
            val map = Json.objectOrNull(value) ?: return null
            return CompressorSettings(
                thresholdDb = Json.double(map, "thresholdDb", -18.0),
                ratio = Json.double(map, "ratio", 2.5),
                attackMs = Json.double(map, "attackMs", 12.0),
                releaseMs = Json.double(map, "releaseMs", 180.0),
                kneeDb = Json.double(map, "kneeDb", 6.0),
                makeupDb = Json.double(map, "makeupDb", 0.0)
            )
        }
    }
}

/**
 * Feed-forward peak compressor with a soft knee.
 *
 * Gain reduction is computed in dB from a peak detector linked across channels (so a
 * stereo image never collapses when one channel is louder), then smoothed with separate
 * attack/release time constants. Deterministic: no randomness, no wall-clock dependence.
 */
internal object Compressor {

    fun process(buffer: AudioBuffer, settings: CompressorSettings): Double {
        if (buffer.frames == 0) return 0.0
        val attack = timeCoefficient(settings.attackMs, buffer.sampleRate)
        val release = timeCoefficient(settings.releaseMs, buffer.sampleRate)
        val makeupLinear = Db.toLinear(settings.makeupDb)
        var smoothedReductionDb = 0.0
        var maxReductionDb = 0.0
        val channels = buffer.channels
        val frames = buffer.frames
        val data = buffer.channelData

        for (i in 0 until frames) {
            var peak = 0.0
            for (c in 0 until channels) {
                val a = abs(data[c][i].toDouble())
                if (a > peak) peak = a
            }
            val targetReduction = staticReductionDb(Db.toDb(peak), settings)
            val coefficient = if (targetReduction > smoothedReductionDb) attack else release
            smoothedReductionDb = coefficient * smoothedReductionDb + (1.0 - coefficient) * targetReduction
            if (smoothedReductionDb > maxReductionDb) maxReductionDb = smoothedReductionDb
            val gain = Db.toLinear(-smoothedReductionDb) * makeupLinear
            for (c in 0 until channels) data[c][i] = (data[c][i] * gain).toFloat()
        }
        return maxReductionDb
    }

    /** Gain reduction (positive dB) the static curve asks for at [levelDb]. */
    fun staticReductionDb(levelDb: Double, settings: CompressorSettings): Double {
        val over = levelDb - settings.thresholdDb
        if (over <= -settings.kneeDb / 2.0) return 0.0
        val slope = 1.0 - 1.0 / settings.ratio
        return if (over >= settings.kneeDb / 2.0) {
            over * slope
        } else {
            val x = over + settings.kneeDb / 2.0
            slope * x * x / (2.0 * settings.kneeDb)
        }
    }

    fun timeCoefficient(milliseconds: Double, sampleRate: Int): Double {
        if (milliseconds <= 0.0) return 0.0
        return exp(-1.0 / (milliseconds * sampleRate / 1000.0))
    }
}

internal data class LimiterSettings(
    val ceilingDb: Double = -1.0,
    val lookaheadMs: Double = 5.0,
    val releaseMs: Double = 80.0
)

internal class LimiterResult(val maxReductionDb: Double, val clampedSamples: Int)

/**
 * Offline lookahead brickwall peak limiter.
 *
 * The whole buffer is available, so the gain for sample n is derived from the peak of the
 * window [n, n + lookahead] instead of from a delayed copy of the signal. Gain therefore
 * falls *before* a peak arrives, which makes the ceiling a bound rather than a hope, and
 * no leading silence or time shift is introduced. Only the release is smoothed; attack is
 * instantaneous. A final safety clamp covers non-finite input and its count is returned so
 * it is reported instead of hidden.
 */
internal object Limiter {
    private const val CLAMP_TOLERANCE = 1e-4

    fun process(buffer: AudioBuffer, settings: LimiterSettings): LimiterResult {
        val frames = buffer.frames
        if (frames == 0) return LimiterResult(0.0, 0)
        val ceiling = Db.toLinear(settings.ceilingDb)
        val lookahead = (settings.lookaheadMs * buffer.sampleRate / 1000.0).toInt().coerceIn(0, 4096)
        val releaseCoefficient = Compressor.timeCoefficient(settings.releaseMs, buffer.sampleRate)
        val channels = buffer.channels
        val data = buffer.channelData
        val windowPeak = windowPeaks(data, channels, frames, lookahead)

        var gain = 1.0
        var maxReductionDb = 0.0
        var clamped = 0
        for (i in 0 until frames) {
            val peak = windowPeak[i]
            val requiredGain = if (peak > ceiling) ceiling / peak else 1.0
            gain = if (requiredGain < gain) {
                requiredGain
            } else {
                minOf(releaseCoefficient * gain + (1.0 - releaseCoefficient) * requiredGain, requiredGain)
            }
            val reductionDb = -Db.toDb(gain)
            if (reductionDb > maxReductionDb) maxReductionDb = reductionDb
            for (c in 0 until channels) {
                var out = data[c][i].toDouble() * gain
                if (!out.isFinite()) {
                    out = 0.0
                    clamped++
                } else if (out > ceiling) {
                    // Float rounding of an exact-ceiling product is not a clamp; report only
                    // a real overshoot, and still hold the bound.
                    if (out > ceiling + CLAMP_TOLERANCE) clamped++
                    out = ceiling
                } else if (out < -ceiling) {
                    if (out < -ceiling - CLAMP_TOLERANCE) clamped++
                    out = -ceiling
                }
                data[c][i] = out.toFloat()
            }
        }
        return LimiterResult(maxReductionDb, clamped)
    }

    /** Sliding maximum over [i, i + lookahead] using a monotonic deque: O(n) per file. */
    private fun windowPeaks(data: Array<FloatArray>, channels: Int, frames: Int, lookahead: Int): DoubleArray {
        val peaks = DoubleArray(frames)
        for (i in 0 until frames) {
            var peak = 0.0
            for (c in 0 until channels) {
                val a = abs(data[c][i].toDouble())
                if (a > peak) peak = a
            }
            peaks[i] = peak
        }
        if (lookahead == 0) return peaks
        val result = DoubleArray(frames)
        val deque = IntArray(frames)
        var head = 0
        var tail = 0
        var next = 0
        for (i in 0 until frames) {
            val last = minOf(frames - 1, i + lookahead)
            while (next <= last) {
                while (tail > head && peaks[deque[tail - 1]] <= peaks[next]) tail--
                deque[tail++] = next
                next++
            }
            while (deque[head] < i) head++
            result[i] = peaks[deque[head]]
        }
        return result
    }
}
