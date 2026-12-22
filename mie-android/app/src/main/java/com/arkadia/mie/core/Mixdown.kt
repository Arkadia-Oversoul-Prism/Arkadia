package com.arkadia.mie.core

import kotlin.math.ceil
import kotlin.math.roundToInt

/**
 * One track's contribution to a mix, expressed in timeline terms rather than storage terms.
 * `trimStartMs`/`trimEndMs` select a window of the source; `offsetMs` places that window on
 * the project timeline. Nothing here writes to the source buffer.
 */
internal data class TrackRenderSpec(
    val id: String,
    val name: String,
    val buffer: AudioBuffer,
    val offsetMs: Double = 0.0,
    val trimStartMs: Double = 0.0,
    val trimEndMs: Double? = null,
    val gainDb: Double = 0.0,
    val muted: Boolean = false,
    val soloed: Boolean = false
) {
    val trimmedDurationMs: Double
        get() {
            val end = trimEndMs ?: buffer.durationMs()
            return (end - trimStartMs).coerceAtLeast(0.0)
        }
}

internal object Mixdown {

    /**
     * Sums every audible track into one buffer at [sampleRate].
     *
     * Solo wins over mute across the whole project (a soloed track silences every track that
     * is not soloed), matching how a mixer behaves. Sources whose rate differs from the
     * project rate are resampled with linear interpolation, which is adequate for monitoring
     * and is documented as a playback-quality limitation — the finishing chain always runs at
     * the source's own rate, so exports are never resampled.
     */
    fun render(specs: List<TrackRenderSpec>, sampleRate: Int): AudioBuffer {
        val anySolo = specs.any { it.soloed }
        val audible = specs.filter { spec ->
            when {
                anySolo -> spec.soloed && !spec.muted
                else -> !spec.muted
            }
        }.filter { it.trimmedDurationMs > 0.0 }
        if (audible.isEmpty()) return AudioBuffer.silence(sampleRate, 1, 0)

        val channels = audible.maxOf { it.buffer.channels }.coerceAtLeast(1)
        var totalFrames = 0
        val prepared = audible.map { spec ->
            val windowed = window(spec)
            val resampled = if (windowed.sampleRate == sampleRate) windowed else Resampler.linear(windowed, sampleRate)
            val offsetFrames = (spec.offsetMs * sampleRate / 1000.0).roundToInt().coerceAtLeast(0)
            totalFrames = maxOf(totalFrames, offsetFrames + resampled.frames)
            Triple(spec, resampled, offsetFrames)
        }
        if (totalFrames <= 0) return AudioBuffer.silence(sampleRate, channels, 0)

        val output = AudioBuffer.silence(sampleRate, channels, totalFrames)
        for ((spec, buffer, offsetFrames) in prepared) {
            val gain = Db.toLinear(spec.gainDb).toFloat()
            for (c in 0 until buffer.channels) {
                val target = output.channelData[minOf(c, channels - 1)]
                val source = buffer.channelData[c]
                for (i in 0 until buffer.frames) {
                    val outIndex = offsetFrames + i
                    if (outIndex >= totalFrames) break
                    target[outIndex] += source[i] * gain
                }
            }
        }
        return output
    }

    private fun window(spec: TrackRenderSpec): AudioBuffer {
        val source = spec.buffer
        val startFrame = (spec.trimStartMs * source.sampleRate / 1000.0).roundToInt()
            .coerceIn(0, source.frames)
        val endFrame = spec.trimEndMs?.let {
            (it * source.sampleRate / 1000.0).roundToInt().coerceIn(startFrame, source.frames)
        } ?: source.frames
        if (startFrame == 0 && endFrame == source.frames) return source
        val length = endFrame - startFrame
        return AudioBuffer(source.sampleRate, Array(source.channels) { c ->
            source.channelData[c].copyOfRange(startFrame, startFrame + length)
        })
    }
}

internal object Resampler {

    /** Linear-interpolation resampling. Documented limitation: no anti-alias filtering. */
    fun linear(buffer: AudioBuffer, targetRate: Int): AudioBuffer {
        require(targetRate > 0) { "invalid target rate" }
        if (buffer.sampleRate == targetRate || buffer.frames == 0) return buffer
        val ratio = targetRate.toDouble() / buffer.sampleRate
        val targetFrames = ceil(buffer.frames * ratio).toInt().coerceAtLeast(1)
        val channels = Array(buffer.channels) { FloatArray(targetFrames) }
        for (c in 0 until buffer.channels) {
            val source = buffer.channelData[c]
            for (i in 0 until targetFrames) {
                val position = i / ratio
                val index = position.toInt()
                val frac = position - index
                val a = source[minOf(index, source.size - 1)].toDouble()
                val b = source[minOf(index + 1, source.size - 1)].toDouble()
                channels[c][i] = (a + (b - a) * frac).toFloat()
            }
        }
        return AudioBuffer(targetRate, channels)
    }
}

internal class WaveformEnvelope(val min: FloatArray, val max: FloatArray) {
    val buckets: Int get() = min.size
}

internal object Waveform {

    /** Min/max envelope over [buckets] columns, the shape a waveform view draws. */
    fun envelope(buffer: AudioBuffer, buckets: Int): WaveformEnvelope {
        if (buckets <= 0 || buffer.frames == 0) return WaveformEnvelope(FloatArray(0), FloatArray(0))
        val mono = AudioBuffer.mono(buffer)
        return envelope(mono, buckets)
    }

    fun envelope(mono: FloatArray, buckets: Int): WaveformEnvelope {
        if (buckets <= 0 || mono.isEmpty()) return WaveformEnvelope(FloatArray(0), FloatArray(0))
        val mins = FloatArray(buckets)
        val maxs = FloatArray(buckets)
        val framesPerBucket = mono.size.toDouble() / buckets
        for (bucket in 0 until buckets) {
            val start = (bucket * framesPerBucket).toInt()
            val end = (((bucket + 1) * framesPerBucket).toInt()).coerceAtMost(mono.size)
            var min = 0f
            var max = 0f
            if (end > start) {
                min = mono[start]
                max = mono[start]
                for (i in start until end) {
                    val v = mono[i]
                    if (v < min) min = v
                    if (v > max) max = v
                }
            }
            mins[bucket] = min
            maxs[bucket] = max
        }
        return WaveformEnvelope(mins, maxs)
    }
}
