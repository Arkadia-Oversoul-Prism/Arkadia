package com.arkadia.mie.core

/**
 * De-interleaved audio in the normalised float domain ([-1.0, 1.0] for full scale).
 *
 * Planar channel arrays are used so that per-channel DSP (filters, gain, limiting)
 * needs no stride arithmetic and no interleave/de-interleave copies per stage.
 */
internal class AudioBuffer(
    val sampleRate: Int,
    channelData: Array<FloatArray>
) {

    val channelData: Array<FloatArray> = channelData
    val channels: Int get() = channelData.size
    val frames: Int get() = if (channelData.isEmpty()) 0 else channelData[0].size

    init {
        require(sampleRate > 0) { "sampleRate must be positive" }
        require(channelData.isNotEmpty()) { "at least one channel is required" }
        val expected = channelData[0].size
        channelData.forEach { require(it.size == expected) { "channel lengths must match" } }
    }

    fun durationMs(): Double = frames * 1000.0 / sampleRate

    fun sample(channel: Int, frame: Int): Float = channelData[channel][frame]

    fun copy(): AudioBuffer = AudioBuffer(sampleRate, Array(channels) { channelData[it].copyOf() })

    /** Peak absolute sample across all channels, 0.0 for an empty buffer. */
    fun peak(): Float {
        var peak = 0f
        for (ch in channelData) for (s in ch) {
            val a = if (s < 0f) -s else s
            if (a > peak) peak = a
        }
        return peak
    }

    fun peak(channel: Int): Float {
        var peak = 0f
        for (s in channelData[channel]) {
            val a = if (s < 0f) -s else s
            if (a > peak) peak = a
        }
        return peak
    }

    fun hasNonFiniteSamples(): Boolean =
        channelData.any { ch -> ch.any { !it.isFinite() } }

    companion object {
        fun silence(sampleRate: Int, channels: Int, frames: Int): AudioBuffer {
            require(channels > 0 && frames >= 0) { "invalid silence dimensions" }
            return AudioBuffer(sampleRate, Array(channels) { FloatArray(frames) })
        }

        fun of(sampleRate: Int, vararg channelData: FloatArray): AudioBuffer =
            AudioBuffer(sampleRate, arrayOf(*channelData))

        /** Mono view: averages channels. Used for analysis where channel alignment is irrelevant. */
        fun mono(buffer: AudioBuffer): FloatArray {
            if (buffer.channels == 1) return buffer.channelData[0]
            val out = FloatArray(buffer.frames)
            for (f in 0 until buffer.frames) {
                var sum = 0f
                for (c in 0 until buffer.channels) sum += buffer.channelData[c][f]
                out[f] = sum / buffer.channels
            }
            return out
        }
    }
}

internal object Db {
    const val FLOOR: Double = -120.0

    fun toDb(linear: Double): Double =
        if (linear <= 0.0 || !linear.isFinite()) FLOOR else maxOf(FLOOR, 20.0 * kotlin.math.log10(linear))

    fun toLinear(db: Double): Double = if (!db.isFinite()) 0.0 else Math.pow(10.0, db / 20.0)

    fun format(db: Double): String = if (db <= FLOOR) "-inf dB" else String.format(java.util.Locale.US, "%.1f dB", db)
}
